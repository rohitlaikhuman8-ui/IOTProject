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
import shutil
from pathlib import Path
import subprocess
import sys
from fleet_hardware import registered_node

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--version', default='fleet-harness-canary-v12')
p.add_argument('--node', type=registered_node, default='esp32-d01de2f4e9d4')
p.add_argument('--storage-diagnostics', action='store_true', help='Require detailed journal read/parse diagnostics in the base source')
p.add_argument('--ota-bench', action='store_true', help='Add a RAM-only, node-scoped serial fixture selector; never changes saved OTA settings')
p.add_argument('--reject-boot-health', action='store_true', help='Isolated OTA-bench image only: refuse confirmation to test the normal timeout rollback')
p.add_argument('--output', required=True, help='NEW generated project under .build/')
p.add_argument('--reuse-libraries-from', help='Existing local build with identical platformio.ini; copy its library cache before building')
a = p.parse_args()
if a.reject_boot_health and not a.ota_bench:
    p.error('--reject-boot-health requires --ota-bench')
if not re.fullmatch(r"[a-z0-9-]{1,48}", a.version):
    p.error("Use a short lowercase candidate version")
workspace = Path(__file__).resolve().parent.parent
out = Path(a.output).resolve()
if not out.is_relative_to(workspace / '.build'):
    p.error('Generated project must be under .build/')
source = (workspace / 'firmware/src/main.cpp').read_text(encoding='utf-8')
assert all(x in source for x in ('tlsRecordBuffers', 'tlsRecordMisses', 'void sendRecentLogs(size_t maximum = 30)', 'PortalReadWindow window;'))
anchor = '  if (version == FLEET_VERSION) return true;'
assert source.count(anchor) == 1
stable = '1b42219bcad75930aef5550f9c83df82add388cf'
guard = '  if (version == "' + stable + '") { Serial.println("OTA canary: stable fleet version inspected; candidate retained during staged acceptance"); return true; }\n'
generated = source.replace(anchor, guard + anchor)
if a.ota_bench:
    prefix = 'https://raw.githubusercontent.com/rohitlaikhuman8-ui/IOTProject/codex/ota-acceptance-assets/docs/ota/'
    declaration = '''// Isolated acceptance build only. One-shot public fixture URL, never NVS.
portMUX_TYPE benchManifestMux = portMUX_INITIALIZER_UNLOCKED;
char benchManifest[384] = {};
'''
    generated = generated.replace('void serviceSerial() {', declaration + '\nvoid serviceSerial() {')
    assert declaration in generated
    serial_anchor = '    } else if (serialCommand == "ota-check") {'
    command = '''    } else if (serialCommand.startsWith("ota-bench ")) {
      String url = serialCommand.substring(10);
      if (pendingVerification.load() || otaActive.load() || url.length() >= sizeof(benchManifest) ||
          !(url.startsWith("PREFIX") || url.startsWith("https://esp32-fleet-iot-project3.vercel.app/v1/firmware?fixtureNode="))) {
        Serial.println("OTA bench fixture refused: busy or invalid fixture URL");
      } else {
        portENTER_CRITICAL(&benchManifestMux);
        url.toCharArray(benchManifest, sizeof(benchManifest));
        portEXIT_CRITICAL(&benchManifestMux);
        nextOta = millis();
        Serial.println("OTA bench one-shot fixture scheduled; saved settings unchanged");
      }
'''.replace('PREFIX', prefix)
    assert generated.count(serial_anchor) == 1
    generated = generated.replace(serial_anchor, command + serial_anchor)
    manifest_anchor = '  String manifest = config["ota"].as<String>();'
    manifest = '''  char fixture[384];
  portENTER_CRITICAL(&benchManifestMux);
  memcpy(fixture, benchManifest, sizeof(fixture));
  benchManifest[0] = 0;
  portEXIT_CRITICAL(&benchManifestMux);
  bool benchFixture = fixture[0] != 0;
  String manifest = benchFixture ? String(fixture) : config["ota"].as<String>();'''
    assert generated.count(manifest_anchor) == 1
    generated = generated.replace(manifest_anchor, manifest)
    validation_anchor = '  if (error || data["board"].as<String>() != "esp32dev") return false;'
    validation = '''
  if (benchFixture && (!(data["benchFixture"] | false) || data["targetNodeId"].as<String>() != nodeId)) {
    Serial.println("OTA bench rejected: fixture target mismatch");
    return false;
  }'''
    assert generated.count(validation_anchor) == 1
    generated = generated.replace(validation_anchor, validation_anchor + validation)
    progress_anchor = '  int nextProgress = 128 * 1024;'
    assert generated.count(progress_anchor) == 1
    generated = generated.replace(progress_anchor, progress_anchor + '''
  // Controlled network interruption after real inactive-slot writes; not a
  // physical power-cut/write-interruption or brownout simulation.
  int benchInterruptAfter = benchFixture ? (data["benchInterruptAfter"] | 0) : 0;''')
    byte_anchor = '    remaining -= received;'
    assert generated.count(byte_anchor) == 1
    generated = generated.replace(byte_anchor, byte_anchor + '''
    if (benchInterruptAfter > 0 && size - remaining >= benchInterruptAfter) {
      Serial.printf("OTA bench closing TLS after %d real download bytes\\n", size - remaining);
      tls.stop();
      benchInterruptAfter = 0;
    }''')
    if a.reject_boot_health:
        health_anchor = '    if (storageReady && sensorAddress && cloudHealthy && stationReady() &&'
        assert generated.count(health_anchor) == 1
        generated = generated.replace(health_anchor, '    if (false /* isolated test: withhold confirmation, preserve timeout */ && storageReady && sensorAddress && cloudHealthy && stationReady() &&')
if a.storage_diagnostics:
    assert 'failure["reason"]' in generated, 'Detailed journal diagnostics are required in the base source'
out.mkdir(parents=True, exist_ok=False)
(out / 'src').mkdir()
(out / 'src/main.cpp').write_text(generated, encoding='utf-8', newline='\n')
(out / 'src/release-version.h').write_text('#define FLEET_VERSION ' + json.dumps(a.version) + '\n', encoding='utf-8', newline='\n')
(out / 'platformio.ini').write_text((workspace / 'firmware/platformio.ini').read_text(encoding='utf-8'), encoding='utf-8', newline='\n')
if a.reuse_libraries_from:
    cached = Path(a.reuse_libraries_from).resolve()
    assert cached.is_relative_to(workspace / '.build') and cached != out
    assert (cached / 'platformio.ini').read_text() == (out / 'platformio.ini').read_text()
    shutil.copytree(cached / '.pio/libdeps', out / '.pio/libdeps')
env = os.environ.copy()
env['PLATFORMIO_CORE_DIR'] = str(workspace / '.build/pio')
subprocess.run([sys.executable, '-m', 'platformio', 'run', '-d', str(out)], cwd=workspace, env=env, check=True)
data = (out / '.pio/build/esp32dev/firmware.bin').read_bytes()
assert 0 < len(data) <= 0x140000 and a.version.encode() in data
metadata = {'nodeId': a.node, 'version': a.version,
            'otaBench': a.ota_bench, 'rejectBootHealth': a.reject_boot_health,
            'canaryStorageDiagnostics': a.storage_diagnostics,
            'productionSourceSha256': hashlib.sha256(source.encode()).hexdigest(),
            'candidateSourceSha256': hashlib.sha256(generated.encode()).hexdigest(),
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'scope': 'Explicit registered-node USB staging; prior stable manifest inspected but not installed; fleet manifest unchanged'}
(out / 'canary.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
print(json.dumps(metadata), flush=True)
