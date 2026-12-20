"""Build the TLS memory fix as an isolated Node 1 candidate, never a fleet release.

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

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--version', default='node1-harness-canary-v12')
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
guard = '  if (version == "' + stable + '") { Serial.println("OTA canary: stable fleet version inspected; candidate retained on Node 1"); return true; }\n'
generated = source.replace(anchor, guard + anchor)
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
metadata = {'nodeId': 'esp32-d01de2f4e9d4', 'version': a.version,
            'productionSourceSha256': hashlib.sha256(source.encode()).hexdigest(),
            'candidateSourceSha256': hashlib.sha256(generated.encode()).hexdigest(),
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'scope': 'Node 1 USB only; prior stable manifest inspected but not installed; fleet manifest unchanged'}
(out / 'canary.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
print(json.dumps(metadata), flush=True)
