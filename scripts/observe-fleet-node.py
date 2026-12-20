"""Bounded USB observation of one registered node; private output stays in work/."""
import argparse
import json
from pathlib import Path
import re
import time
import serial
from fleet_hardware import NODES, registered_node
from node1_harness_support import json_frames

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--node', type=registered_node, required=True)
p.add_argument('--port', default='COM5')
p.add_argument('--output', required=True)
p.add_argument('--seconds', type=int, default=45)
p.add_argument('--version')
p.add_argument('--reset', action='store_true')
p.add_argument('--drain', action='store_true', help='Require a zero checkpoint and 60 seconds of fresh cloud/queue <=2')
p.add_argument('--command', choices=['portal', 'portal-close', 'storage-check', 'ota-check'])
a = p.parse_args()
root = Path(__file__).resolve().parent.parent
out = Path(a.output).resolve()
assert out.is_relative_to(root / 'work'), 'Private observations must remain under work/'
out.mkdir(parents=True, exist_ok=False)
e = {'nodeId': a.node, 'startedEpoch': time.time(), 'states': [], 'messages': [], 'diagnostics': []}
private = {}
buf = bytearray()
s = serial.Serial(port=None, baudrate=115200, timeout=.1)
s.port, s.dtr, s.rts = a.port, False, False
issued = reset_done = zero_seen = False
stable_since = None
try:
    s.open()
    s.reset_input_buffer()
    end, next_status = time.monotonic() + a.seconds, 0
    while time.monotonic() < end:
        if time.monotonic() >= next_status:
            s.write(b'\nstatus\n')
            next_status = time.monotonic() + 7
        buf.extend(s.read(min(s.in_waiting or 1, 16384)))
        assert len(buf) < 65536, 'Unterminated serial data'
        while b'\n' in buf:
            raw, _, tail = buf.partition(b'\n')
            buf[:] = tail
            line = raw.decode(errors='replace').strip()
            match = re.search(r'Setup Wi-Fi (\S+) password (\S+), open ', line)
            if match:
                assert match[1] == 'ESP32-Setup-' + a.node[6:]
                private = {'ssid': match[1], 'password': match[2]}
                continue
            objects = list(json_frames(line))
            if not objects:
                if len(line) < 700 and any(x in line for x in ('OTA ', 'HTTP ', 'Setup AP', 'Startup setup', 'Node esp32-', 'Cloud transport error:', 'esp-tls')):
                    e['messages'].append({'hostEpoch': time.time(), 'text': line})
                continue
            for obj in objects:
                assert obj['nodeId'] == a.node, 'USB identity mismatch; no maintenance command issued'
                if 'diagnostic' in obj:
                    e['diagnostics'].append(dict(obj, hostEpoch=time.time()))
                    continue
                assert obj['calibration']['revision'] == NODES[a.node][2], 'Saved calibration mismatch'
                e['states'].append({'hostEpoch': time.time(), 'status': obj})
                if a.version:
                    assert obj['version'] == a.version, 'Unexpected firmware version'
                    assert obj['allocationFailures'] == obj['tlsRecordMisses'] == 0, 'Memory acceptance gate failed'
                    assert all(obj[key] >= 2048 for key in ('stackFreeBytes', 'uploadStackFreeBytes', 'heartbeatStackFreeBytes')), 'Insufficient stack margin'
                print(json.dumps({k: obj.get(k) for k in ('nodeId', 'version', 'sensorAddress', 'wifiConnected', 'portalActive', 'pendingVerification', 'pendingRecords', 'lastCloudAgeMs')}), flush=True)
                if a.reset and not reset_done:
                    s.rts = True
                    time.sleep(.1)
                    s.rts = False
                    reset_done = True
                    e['resetIssuedAfterIdentityCheck'] = True
                    continue
                if a.command and not issued:
                    s.write((a.command + '\n').encode())
                    issued = True
                    e['commandIssuedAfterIdentityCheck'] = a.command
                if obj.get('pendingRecords') == 0:
                    zero_seen = True
                healthy = (obj.get('sensorAddress') in (0x1d, 0x53) and obj.get('storageReady') and
                           obj.get('wifiConnected') and not obj.get('pendingVerification') and
                           0 < obj.get('lastCloudAgeMs', 999999) < 15000 and obj.get('pendingRecords', 999) <= 2)
                if a.drain and zero_seen and healthy:
                    if stable_since is None:
                        stable_since = time.monotonic()
                    if time.monotonic() - stable_since >= 60:
                        e['result'] = 'PASS: zero queue observed, then 60 seconds of fresh cloud status and at most two pending records'
                        end = 0
                else:
                    stable_since = None
    assert e['states'], 'No complete node status observed'
    if a.drain:
        assert e.get('result', '').startswith('PASS:'), 'Sustained queue-clear gate not established'
    e.setdefault('result', 'OBSERVATION COMPLETE: inspect recorded states; not an integrated acceptance result')
except BaseException as error:
    e['result'] = 'INCOMPLETE OR FAIL: ' + str(error)
    raise
finally:
    if s.is_open:
        s.close()
    e['completedEpoch'] = time.time()
    (out / 'evidence.json').write_text(json.dumps(e, indent=2), encoding='utf-8')
    if private:
        (out / 'private-ap.json').write_text(json.dumps(private), encoding='utf-8')
