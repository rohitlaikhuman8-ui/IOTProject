"""Exercise one scoped HTTPS OTA case on one USB-verified commissioned node.

Requires an isolated OTA-bench build. Does not change saved configuration,
network profiles or fleet manifests. Never accepts missing rejection/boot proof.
"""
import argparse
import json
from pathlib import Path
import re
import time
import serial
from fleet_hardware import registered_node, read_installation_status, require_installation_ready
from node1_harness_support import json_frames

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--node', type=registered_node, required=True)
p.add_argument('--port', required=True)
p.add_argument('--version', required=True, help='Current confirmed firmware')
p.add_argument('--case', choices=['wrong-target', 'wrong-length', 'interrupted', 'wrong-hash', 'success', 'rollback'], required=True)
p.add_argument('--target-version', required=True)
p.add_argument('--output', required=True)
p.add_argument('--seconds', type=int, default=850)
a = p.parse_args()
assert 30 <= a.seconds <= 1200
assert a.version != a.target_version, 'Use a different scoped target version to exercise the update path'
root = Path(__file__).resolve().parent.parent
out = Path(a.output).resolve()
assert out.is_relative_to(root / 'work'), 'Private evidence belongs in work/'
out.mkdir(parents=True, exist_ok=False)
e = {'nodeId': a.node, 'case': a.case, 'runningVersion': a.version, 'targetVersion': a.target_version,
     'startedEpoch': time.time(), 'states': [], 'messages': [], 'diagnostics': []}
s = serial.Serial(port=None, baudrate=115200, timeout=.1)
s.port, s.dtr, s.rts = a.port, False, False
initial = None
def healthy(state):
    assert state['nodeId'] == a.node and state['calibration'] == initial['calibration'], 'Identity/calibration changed'
    assert state['sensorAddress'] in (0x1d, 0x53) and state['storageReady'], 'Sensor/storage unavailable'
    assert state['allocationFailures'] == state['tlsRecordMisses'] == 0, 'Memory gate failed'
    assert all(state[k] >= 2048 for k in ('stackFreeBytes', 'uploadStackFreeBytes', 'heartbeatStackFreeBytes')), 'Stack margin failed'
try:
    initial = read_installation_status(a.port, a.node)
    require_installation_ready(initial, a.node)
    assert initial['version'] == a.version, 'Current firmware mismatch; fixture not scheduled'
    healthy(initial)
    e['initialStatus'] = initial
    s.open()
    s.reset_input_buffer()
    fixture = ('https://raw.githubusercontent.com/rohitlaikhuman8-ui/IOTProject/'
               'codex/ota-acceptance-assets/docs/ota/v16/' + a.node + '/' + a.case + '.json')
    s.write(('\nota-bench ' + fixture + '\n').encode())
    e['fixtureUrl'] = fixture
    e['scheduledAfterLiveIdentityCheck'] = True
    deadline, next_status = time.monotonic() + a.seconds, 0
    buffer = bytearray()
    proof_at = None
    journal_started = None
    journal_finished = None
    while time.monotonic() < deadline:
        if (journal_started is None or journal_finished is not None) and time.monotonic() >= next_status:
            s.write(b'\nstatus\n')
            next_status = time.monotonic() + 5
        buffer.extend(s.read(min(s.in_waiting or 1, 16384)))
        assert len(buffer) < 65536, 'Unterminated UART data'
        while b'\n' in buffer:
            raw, _, tail = buffer.partition(b'\n'); buffer[:] = tail
            line = raw.decode(errors='replace').strip()
            if ' password ' in line:
                continue
            objects = list(json_frames(line))
            if not objects:
                if any(token in line for token in ('OTA ', 'Node esp32-', 'HTTP ', 'esp-tls', 'Cloud transport error:')):
                    e['messages'].append({'hostEpoch': time.time(), 'text': line[:700]})
                    print(line[:400], flush=True)
                if 'OTA bench fixture refused:' in line:
                    raise RuntimeError('Fixture was refused; no case proof can be claimed')
                if 'Node esp32-' in line:
                    assert a.case in ('success', 'rollback'), 'Unexpected reboot during rejection case'
                continue
            for state in objects:
                assert state['nodeId'] == a.node
                if state.get('diagnostic') == 'storage-check':
                    e['diagnostics'].append(state)
                    continue
                if 'version' not in state:
                    continue
                healthy(state)
                e['states'].append({'hostEpoch': time.time(), 'status': state})
                allowed = {a.version, a.target_version} if a.case in ('success', 'rollback') else {a.version}
                assert state['version'] in allowed, 'Unexpected running firmware'
                print(json.dumps({k: state.get(k) for k in ('version', 'pendingVerification', 'pendingRecords', 'lastCloudAgeMs')}), flush=True)
        messages = [row['text'] for row in e['messages']]
        if a.case == 'wrong-target':
            proven = any('OTA bench rejected: fixture target mismatch' in line for line in messages)
        elif a.case == 'wrong-length':
            proven = any('OTA rejected: binary length differs from manifest' in line for line in messages)
        elif a.case == 'wrong-hash':
            proven = any(re.search(r'OTA validation failed: remaining=0 hashMatch=0', line) for line in messages)
        elif a.case == 'interrupted':
            proven = (any('OTA bench closing TLS after ' in line for line in messages) and
                      any(re.search(r'OTA validation failed: remaining=[1-9][0-9]* ', line) for line in messages))
        else:
            verified = any('OTA verified version=' + a.target_version in line for line in messages)
            entered = any(row['status']['version'] == a.target_version and row['status']['pendingVerification'] for row in e['states'])
            proven = verified and entered
        if proven and proof_at is None:
            proof_at = time.time()
            e['caseProofEpoch'] = proof_at
        if proof_at and e['states'] and journal_started is None:
            last = e['states'][-1]
            expected = a.target_version if a.case == 'success' else a.version
            state = last['status']
            ready = (last['hostEpoch'] > proof_at and state['version'] == expected and
                     not state['pendingVerification'] and state['wifiConnected'] and
                     0 < state['lastCloudAgeMs'] < 15000 and state['pendingRecords'] <= 2)
            if ready:
                s.write(b'\nstorage-check\n')
                journal_started = time.time()
        if journal_started and e['diagnostics'] and journal_finished is None:
            diagnostic = e['diagnostics'][-1]
            assert diagnostic.get('records') == diagnostic.get('valid') == 256 and diagnostic.get('invalid') == 0, 'Journal did not pass'
            journal_finished = time.time()
            next_status = 0
        if journal_finished and e['states'] and e['states'][-1]['hostEpoch'] > journal_finished:
            final = e['states'][-1]['status']
            expected = a.target_version if a.case == 'success' else a.version
            assert final['version'] == expected and not final['pendingVerification'], 'Post-journal firmware changed'
            e['result'] = 'PASS: scoped HTTPS ' + a.case + ' proof, expected confirmed firmware, retained calibration, fresh cloud and valid journal'
            break
    assert e.get('result', '').startswith('PASS:'), 'Case proof/recovery/journal deadline not reached'
except BaseException as error:
    e['result'] = 'INCOMPLETE OR FAIL: ' + type(error).__name__ + ': ' + str(error)
    raise
finally:
    if s.is_open:
        s.close()
    e['completedEpoch'] = time.time()
    (out / 'evidence.json').write_text(json.dumps(e, indent=2), encoding='utf-8')
    print(e.get('result', 'Incomplete before test startup'), flush=True)
