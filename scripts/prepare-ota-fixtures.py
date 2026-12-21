"""Prepare node-scoped HTTPS OTA test assets in a separate fixture worktree.

Does not publish, change a fleet manifest, or contact a device. No credentials.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
from fleet_hardware import NODES

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--healthy-build', required=True)
p.add_argument('--rollback-build', required=True)
p.add_argument('--output', required=True, help='New docs/ota/v16 directory in the separate fixture worktree')
a = p.parse_args()
out = Path(a.output).resolve()
assert out.parts[-3:] == ('docs', 'ota', 'v16'), 'Use a separate worktree docs/ota/v16 directory'
base = 'https://raw.githubusercontent.com/rohitlaikhuman8-ui/IOTProject/codex/ota-acceptance-assets/docs/ota/v16/'
images = {}
for label, folder in [('healthy', a.healthy_build), ('rollback', a.rollback_build)]:
    root = Path(folder)
    metadata = json.loads((root / 'canary.json').read_text(encoding='utf-8'))
    image = root / '.pio/build/esp32dev/firmware.bin'
    data = image.read_bytes()
    assert metadata['otaBench'] and metadata['rejectBootHealth'] == (label == 'rollback')
    assert re.fullmatch(r'[0-9a-f]{40}', metadata['version'])
    assert hashlib.sha256(data).hexdigest() == metadata['sha256'] and len(data) == metadata['bytes']
    assert metadata['version'].encode() in data
    images[label] = (image, metadata)
assert images['healthy'][1]['productionSourceSha256'] == images['rollback'][1]['productionSourceSha256']
out.mkdir(parents=True, exist_ok=False)
for label, (image, metadata) in images.items():
    shutil.copyfile(image, out / (label + '.bin'))
    (out / (label + '-build.json')).write_text(json.dumps(metadata, indent=2), encoding='utf-8')
for node in NODES:
    folder = out / node
    folder.mkdir()
    def manifest(label='healthy'):
        metadata = images[label][1]
        return {'benchFixture': True, 'targetNodeId': node, 'board': 'esp32dev', 'storageSchema': 2,
                'version': metadata['version'], 'sha256': metadata['sha256'], 'size': metadata['bytes'],
                'url': base + label + '.bin'}
    cases = {'success': manifest(), 'rollback': manifest('rollback'),
             'wrong-hash': dict(manifest(), sha256='0' * 64),
             'wrong-length': dict(manifest(), size=images['healthy'][1]['bytes'] + 1),
             'interrupted': dict(manifest(), benchInterruptAfter=65536),
             'wrong-target': dict(manifest(), targetNodeId='esp32-000000000000')}
    for case, value in cases.items():
        (folder / (case + '.json')).write_text(json.dumps(value, separators=(',', ':')), encoding='utf-8')
(out / 'README.md').write_text('''# Isolated OTA fixtures

These test images are not a fleet release. Never use this branch as the shared
manifest. Only an explicitly selected USB-connected acceptance image can consume
a one-shot fixture; each manifest names its intended Node ID.

The rollback image deliberately withholds boot confirmation and must return to
the previous confirmed image through the existing three-minute timeout. The
interrupted case closes TLS after 64 KiB of real inactive-slot writes; it is a
software network interruption, not a power-cut or brownout test. Wrong hash and
length cases test ordinary rejection. Build metadata records exact hashes and
source snapshots; forty-character test versions are not Git commit identifiers.
''', encoding='utf-8')
print('Prepared two verified images and six scoped cases for each of four nodes; nothing published')
