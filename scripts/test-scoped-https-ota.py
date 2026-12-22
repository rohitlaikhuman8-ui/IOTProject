"""Exercise one scoped HTTPS OTA case on one USB-verified commissioned node.

Requires an isolated OTA-bench build. Does not change saved configuration,
network profiles or fleet manifests. Never accepts missing rejection/boot proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request
import serial
from fleet_hardware import registered_node, read_installation_status, require_installation_ready
from node1_harness_support import json_frames
from scoped_ota_support import retry_ready, retryable_transport_failure

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--node', type=registered_node, required=True)
p.add_argument('--port', required=True)
p.add_argument('--version', required=True, help='Current confirmed firmware')
p.add_argument('--case', choices=['wrong-target', 'wrong-length', 'zero-size', 'interrupted', 'wrong-hash', 'success', 'rollback'], required=True)
p.add_argument('--target-version', required=True)
p.add_argument('--output', required=True)
p.add_argument('--seconds', type=int, default=850)
p.add_argument('--fixture-revision', help='Fixture branch commit for cache-busting/provenance; does not change saved settings')
p.add_argument('--require-production-proxy', action='store_true', help='Require the fixture binary URL to use the existing Vercel OTA route')
p.add_argument('--manifest-case', help='Explicit diagnostic manifest basename; case proof/gates remain unchanged')
p.add_argument('--fixture-set', default='v16', help='Isolated fixture directory, e.g. v17')
p.add_argument('--manifest-transport', choices=['github', 'vercel'], default='github', help='Vercel uses the temporary pinned, read-only acceptance channel')
a = p.parse_args()
assert 30 <= a.seconds <= 1200
assert a.version != a.target_version, 'Use a different scoped target version to exercise the update path'
assert a.fixture_revision is None or re.fullmatch(r'[0-9a-f]{40}', a.fixture_revision)
assert a.manifest_case is None or re.fullmatch(r'[a-z0-9-]{1,32}', a.manifest_case)
assert re.fullmatch(r'v[0-9]+', a.fixture_set)
if a.manifest_transport == 'vercel' and a.case not in ('success', 'rollback'):
    p.error('The Vercel acceptance channel permits success/rollback cases only')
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
    for key in ('stackFreeBytes', 'uploadStackFreeBytes', 'heartbeatStackFreeBytes'):
        assert state[key] >= 2048, 'Stack margin failed: ' + key + '=' + str(state[key]) + ' bytes'
try:
    initial = read_installation_status(a.port, a.node)
    require_installation_ready(initial, a.node)
    assert initial['version'] == a.version, 'Current firmware mismatch; fixture not scheduled'
    e['initialStatus'] = initial
    healthy(initial)
    s.open()
    s.reset_input_buffer()
    fixture = ('https://raw.githubusercontent.com/rohitlaikhuman8-ui/IOTProject/'
               'codex/ota-acceptance-assets/docs/ota/' + a.fixture_set + '/' + a.node + '/' + (a.manifest_case or a.case) + '.json')
    if a.manifest_transport == 'vercel':
        fixture = ('https://esp32-fleet-iot-project3.vercel.app/v1/firmware?' +
                   'fixtureNode=' + a.node + '&fixtureCase=' + a.case + '&fixtureSet=' + a.fixture_set)
    elif a.fixture_revision:
        fixture += '?fixture_revision=' + a.fixture_revision
    with urllib.request.urlopen(fixture, timeout=30) as response:
        manifest_body = response.read(2048)
        served_ref = response.headers.get('X-OTA-Acceptance-Ref')
    if a.manifest_transport == 'vercel':
        assert a.fixture_revision and served_ref == a.fixture_revision, 'Pinned fixture source mismatch'
    assert len(manifest_body) < 2048
    manifest = json.loads(manifest_body)
    assert manifest['board'] == 'esp32dev' and manifest['benchFixture'] is True
    assert manifest['version'] == a.target_version
    assert a.case == 'wrong-target' or manifest['targetNodeId'] == a.node
    if a.require_production_proxy:
        assert manifest['url'].startswith('https://esp32-fleet-iot-project3.vercel.app/v1/firmware?'), 'Production proxy URL required'
    e['productionProxyRequired'] = a.require_production_proxy
    e['fixtureManifest'] = manifest
    e['fixtureManifestSha256'] = hashlib.sha256(manifest_body).hexdigest()
    e['fixtureRevision'] = a.fixture_revision
    e['manifestTransport'] = a.manifest_transport
    s.write(('\nota-bench ' + fixture + '\n').encode())
    e['fixtureUrl'] = fixture
    e['scheduledAfterLiveIdentityCheck'] = True
    e['fixtureAttempts'] = [{'scheduledEpoch': time.time()}]
    transport_failure = None
    activated = False
    next_checkpoint = 0
    deadline, next_status = time.monotonic() + a.seconds, 0
    buffer = bytearray()
    proof_at = None
    journal_started = None
    journal_finished = None
    while time.monotonic() < deadline:
        if (out / 'cancel-test').exists():
            raise RuntimeError('Host observation cancelled; device power/firmware left unchanged by cancellation')
        if time.monotonic() >= next_checkpoint:
            (out / 'progress.json').write_text(json.dumps({
                'nodeId': a.node, 'case': a.case, 'result': 'IN PROGRESS: not an acceptance result',
                'fixtureManifest': e['fixtureManifest'], 'attempts': e['fixtureAttempts'],
                'states': e['states'][-4:], 'messages': e['messages'][-10:]
            }, indent=2), encoding='utf-8')
            next_checkpoint = time.monotonic() + 5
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
                if retryable_transport_failure(line, a.case, activated):
                    transport_failure = (time.time(), line)
                elif 'OTA bench fixture refused:' in line:
                    raise RuntimeError('Fixture was refused; no case proof can be claimed')
                if a.case in ('success', 'rollback') and 'OTA validation failed: remaining=0 ' in line:
                    raise RuntimeError('Complete image failed validation; not a transient transport retry')
                if 'OTA transfer stopped:' in line or 'OTA rejected download URL' in line:
                    raise RuntimeError('Flash/URL rejection requires investigation')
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
                e['states'].append({'hostEpoch': time.time(), 'status': state})
                healthy(state)
                if state['version'] == a.target_version:
                    activated = True
                allowed = {a.version, a.target_version} if a.case in ('success', 'rollback') else {a.version}
                assert state['version'] in allowed, 'Unexpected running firmware'
                print(json.dumps({k: state.get(k) for k in ('version', 'pendingVerification', 'pendingRecords', 'lastCloudAgeMs')}), flush=True)
        messages = [row['text'] for row in e['messages']]
        if transport_failure and not activated and e['states']:
            last = e['states'][-1]
            if retry_ready(last['status'], last['hostEpoch'], transport_failure[0], a.version, time.time()):
                assert len(e['fixtureAttempts']) < 3, 'Three explicit fixture transport attempts failed'
                s.write(('\nota-bench ' + fixture + '\n').encode())
                e['fixtureAttempts'].append({'scheduledEpoch': time.time(), 'reason': transport_failure[1]})
                print('Retrying scoped fixture after verified unchanged firmware/cloud recovery', flush=True)
                transport_failure = None
        if a.case == 'wrong-target':
            proven = any('OTA bench rejected: fixture target mismatch' in line for line in messages)
        elif a.case in ('wrong-length', 'zero-size'):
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
            if final['wifiConnected'] and 0 < final['lastCloudAgeMs'] < 15000 and final['pendingRecords'] <= 2:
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
