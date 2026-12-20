"""Build the TLS memory fix as an isolated registered-node candidate.

Use the TLS-fix source branch. The generated project adds one canary-only guard:
the prior production manifest is inspected with normal TLS, but cannot replace
the candidate with the old image while testing. No credentials are embedded.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from fleet_hardware import registered_node

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--version', default='fleet-harness-canary-v12')
p.add_argument('--node', type=registered_node, default='esp32-d01de2f4e9d4')
p.add_argument('--storage-diagnostics', action='store_true', help='Canary-only failed journal read/parse details; production source remains unchanged')
p.add_argument('--output', required=True, help='NEW generated project under .build/')
a = p.parse_args()
if not re.fullmatch(r"[a-z0-9-]{1,48}", a.version):
    p.error("Use a short lowercase candidate version")
workspace = Path(__file__).resolve().parent.parent
out = Path(a.output).resolve()
if not out.is_relative_to(workspace / '.build'):
    p.error('Generated project must be under .build/')
source = (workspace / 'firmware/src/main.cpp').read_text(encoding='utf-8')
assert all(x in source for x in ('tlsRecordBuffers', 'tlsRecordMisses', 'void sendRecentLogs()', 'TransportBudget budget(false);'))
anchor = '  if (version == FLEET_VERSION) return true;'
assert source.count(anchor) == 1
stable = '1b42219bcad75930aef5550f9c83df82add388cf'
guard = '  if (version == "' + stable + '") { Serial.println("OTA canary: stable fleet version inspected; candidate retained during staged acceptance"); return true; }\n'
generated = source.replace(anchor, guard + anchor)
if a.storage_diagnostics:
    original = '''    size_t valid = 0, invalid = 0;
    for (size_t i = 0; i < count; ++i) {
      String line;
      uint32_t readStarted = millis();
      {
        FilesystemLock lock;
        File file = LittleFS.open(logPaths[i]);
        line = readCommittedRecord(file);
      }
      maximumRead = max(maximumRead, static_cast<uint32_t>(millis() - readStarted));
      JsonDocument record;
      if (line.length() && !deserializeJson(record, line)) ++valid;
      else ++invalid;'''
    diagnostic = '''    size_t valid = 0, invalid = 0;
    for (size_t i = 0; i < count; ++i) {
      String line;
      char path[48] = {};
      size_t expected = 0, fileBytes = 0, bytesRead = 0;
      const char *readError = nullptr;
      uint32_t readStarted = millis();
      {
        FilesystemLock lock;
        strlcpy(path, logPaths[i].c_str(), sizeof(path));
        expected = logSizes[i];
        File file = LittleFS.open(path);
        if (!file) readError = "open failed";
        else if (!file.setBufferSize(128)) readError = "stdio buffer configuration failed";
        else {
          fileBytes = file.size();
          if (!fileBytes || fileBytes > 1024) readError = "invalid file length";
          else {
            char bytes[1025];
            bytesRead = file.read(reinterpret_cast<uint8_t *>(bytes), fileBytes);
            if (bytesRead != fileBytes) readError = "short read";
            else { bytes[fileBytes] = 0; line = String(bytes); }
          }
        }
      }
      maximumRead = max(maximumRead, static_cast<uint32_t>(millis() - readStarted));
      JsonDocument record;
      DeserializationError parseError = deserializeJson(record, line);
      if (!readError && line.length() && !parseError) ++valid;
      else {
        ++invalid;
        if (invalid <= 4) {
          JsonObject failure = result["failures"].add<JsonObject>();
          failure["path"] = path;
          failure["index"] = i;
          failure["expectedBytes"] = expected;
          failure["fileBytes"] = fileBytes;
          failure["bytesRead"] = bytesRead;
          failure["lineBytes"] = line.length();
          failure["reason"] = readError ? readError : parseError.c_str();
        }
      }'''
    assert generated.count(original) == 1, 'Review diagnostic injection against current source'
    generated = generated.replace(original, diagnostic)
out.mkdir(parents=True, exist_ok=False)
(out / 'src').mkdir()
(out / 'src/main.cpp').write_text(generated, encoding='utf-8', newline='\n')
(out / 'src/release-version.h').write_text('#define FLEET_VERSION ' + json.dumps(a.version) + '\n', encoding='utf-8', newline='\n')
(out / 'platformio.ini').write_text((workspace / 'firmware/platformio.ini').read_text(encoding='utf-8'), encoding='utf-8', newline='\n')
env = os.environ.copy()
env['PLATFORMIO_CORE_DIR'] = str(workspace / '.build/pio')
subprocess.run([sys.executable, '-m', 'platformio', 'run', '-d', str(out)], cwd=workspace, env=env, check=True)
data = (out / '.pio/build/esp32dev/firmware.bin').read_bytes()
assert 0 < len(data) <= 0x140000 and a.version.encode() in data
metadata = {'nodeId': a.node, 'version': a.version,
            'canaryStorageDiagnostics': a.storage_diagnostics,
            'productionSourceSha256': hashlib.sha256(source.encode()).hexdigest(),
            'candidateSourceSha256': hashlib.sha256(generated.encode()).hexdigest(),
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'scope': 'Explicit registered-node USB staging; prior stable manifest inspected but not installed; fleet manifest unchanged'}
(out / 'canary.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
print(json.dumps(metadata), flush=True)
