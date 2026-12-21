"""Registered-node acceptance: portal streaming, cloud TLS and OTA manifest reuse.

Windows only. Requires an already-open startup AP and private AP credentials JSON.
Never submits settings, reboots, stages OTA images, or changes the fleet manifest.
Temporary laptop Wi-Fi profile is removed and original network restored finally.
Run on one explicitly selected commissioned candidate at a time.
"""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re
import subprocess
import threading
import traceback
import uuid
from node1_harness_support import wifi_fields, json_frames, restore_wifi, ensure_ipv4, manual_browser_isolation
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

import serial
from fleet_hardware import registered_node

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--port', default='COM5')
p.add_argument('--node', type=registered_node, default='esp32-d01de2f4e9d4')
p.add_argument('--credentials', required=True)
p.add_argument('--version', required=True)
p.add_argument('--baseline', required=True, help='Pre-install capture directory')
p.add_argument('--output', required=True)
p.add_argument('--fresh-baseline', action='store_true', help='Capture new acknowledged IDs; retain provided calibration reference')
p.add_argument('--cycles', type=int, default=10, help='Use 10-cycle batches within the 15-minute setup window')
p.add_argument('--wait-for-isolation', action='store_true', help='After AP join, wait up to 120s for browser-isolated.json in the new output directory')
p.add_argument('--manual-isolation', action='store_true', help='Show a local operator prompt after AP join; works while chat has no Internet')
p.add_argument('--concurrent-clients', type=int, choices=[0, 3], default=0,
               help='Add three independent visible-page clients during streaming and journal scans')
p.add_argument('--renew-portal-window', action='store_true',
               help='After USB identity checks, close/reopen only the test AP to get a fresh 15-minute window')
p.add_argument('--require-log-cache', action='store_true', help='Verify cached reads and invalidation after one real committed sample')
a = p.parse_args()
if not 4 <= a.cycles <= 60:
    p.error('Use 4ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“60 cycles')
node = a.node
key = json.loads(Path(a.credentials).read_text(encoding='utf-8'))
assert key['ssid'] == 'ESP32-Setup-' + node[6:]
baseline = json.loads((Path(a.baseline) / 'metadata.json').read_text(encoding='utf-8'))
assert baseline['nodeId'] == node and baseline['portalStatusBeforeExport']['pending'] == 0
original_body = (Path(a.baseline) / 'log.ndjson').read_bytes()
assert hashlib.sha256(original_body).hexdigest() == baseline['exportSha256']
out = Path(a.output)
out.mkdir(parents=True, exist_ok=False)
e = {'nodeId': node, 'version': a.version, 'startedEpoch': time.time(),
     'states': [], 'messages': [], 'diagnostics': [], 'requests': [], 'exports': []}
e['concurrentClients'] = a.concurrent_clients
clients_stop = threading.Event()
clients = []
client_results = []
stop = threading.Event()
diagnostic_pending = threading.Event()
errors = []
write_lock = threading.Lock()
port = serial.Serial(port=None, baudrate=115200, timeout=.1)
port.port, port.dtr, port.rts = a.port, False, False
profile_name = 'CodexNode1TlsAcceptance-' + uuid.uuid4().hex[:8]
profile_file = out / 'private-profile.xml'
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def net(*args):
    reply = subprocess.run(['netsh', 'wlan', *args], capture_output=True, text=True, timeout=20)
    if args[0] != 'show':
        e.setdefault('networkCommands', []).append({'operation': args[0], 'returncode': reply.returncode,
                                                   'message': reply.stdout.strip()})
    return reply


def wifi():
    fields = wifi_fields(net('show', 'interfaces').stdout)
    return fields['ssid'], fields['profile']


original_network = wifi_fields(net('show', 'interfaces').stdout)
original_ssid, original_profile = original_network['ssid'], original_network['profile']
assert original_ssid and original_profile
e['originalWifiSSID'] = original_ssid
e['originalWifiProfile'] = original_profile
e['temporaryProfileName'] = profile_name
original_ipv4 = subprocess.run(['netsh','interface','ipv4','show','addresses','name=' + original_network['interface']],capture_output=True,text=True,timeout=10).stdout
original_prefix = re.search(r'Subnet Prefix:\s*([0-9./]+)', original_ipv4)
assert original_prefix, 'Original network needs an IPv4 route before testing'
original_prefix = original_prefix[1]
e['originalIpv4Prefix'] = original_prefix
(out / 'run-context.json').write_text(json.dumps({
    'nodeId': node, 'startedEpoch': e['startedEpoch'], 'originalNetwork': original_network,
    'originalIpv4Prefix': original_prefix, 'temporaryProfileName': profile_name,
    'note': 'Recovery context only; no test pass implied'
}, indent=2), encoding='utf-8')

def run_network(args, timeout):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

def ap_route_ready():
    current = wifi_fields(net('show', 'interfaces').stdout)
    if current['ssid'] != key['ssid']:
        net('connect', 'name=' + profile_name, 'ssid=' + key['ssid'])
        deadline = time.monotonic() + 25
        while wifi()[0] != key['ssid'] and time.monotonic() < deadline:
            time.sleep(1)
    assert wifi()[0] == key['ssid'], 'PRECONDITION FAILED: laptop left the setup Wi-Fi'
    ready, evidence = ensure_ipv4(run_network, original_network['interface'], '192.168.4.0/24')
    e.setdefault('apIpv4Readiness', []).append(evidence)
    assert ready and wifi()[0] == key['ssid'], 'PRECONDITION FAILED: setup association has no valid 192.168.4.x DHCP route'



def command(value):
    assert value in ('status', 'ota-check', 'storage-check', 'portal', 'portal-close', 'sample')
    with write_lock:
        port.write(('\n' + value + '\n').encode())


def collect():
    buf = bytearray()
    next_status = 0
    try:
        while not stop.is_set():
            if not diagnostic_pending.is_set() and time.monotonic() >= next_status:
                command('status')
                next_status = time.monotonic() + 5
            buf.extend(port.read(min(port.in_waiting or 1, 16384)))
            if len(buf) > 65536:
                raise RuntimeError('Unterminated UART data exceeds bound')
            while b'\n' in buf:
                raw, _, rest = buf.partition(b'\n')
                buf[:] = rest
                line = raw.decode(errors='replace').strip()
                if ' password ' in line:
                    continue
                objects = list(json_frames(line))
                if not objects:
                    if any(x in line for x in ('OTA ', 'Cloud transport error:', 'esp-tls', 'HTTP ', 'HTTP_CLIENT', 'Node esp32-', 'storage-check')):
                        if len(line) < 700:
                            e['messages'].append({'hostEpoch': time.time(), 'text': line})
                    if line.startswith('Node esp32-'):
                        raise RuntimeError('Unexpected reboot during acceptance')
                    continue
                for obj in objects:
                    assert obj['nodeId'] == node, 'Wrong USB node'
                    if obj.get('diagnostic') == 'storage-check':
                        e['diagnostics'].append(dict(obj, hostEpoch=time.time()))
                    elif 'version' in obj:
                        e['states'].append({'hostEpoch': time.time(), 'status': obj})
                        assert obj['version'] == a.version, 'Wrong canary version'
                        assert obj['sensorAddress'] in (0x1d, 0x53) and obj['storageReady'], 'Sensor/storage readiness required'
                        assert obj['calibration'] == baseline['serialBefore']['calibration']
                        assert obj['allocationFailures'] == 0, 'Allocation failure observed'
                        assert obj.get('tlsRecordMisses', 0) == 0, 'TLS record reserve exhausted'
                        assert obj.get('tlsRecordsInUse', 0) <= 2, 'TLS record accounting invalid'
                        if a.version == 'node1-harness-canary-v11':
                            assert obj['wifiRxLimit'] == obj['wifiTxLimit'] == 4 and not obj['wifiAggregation'], 'Low-throughput radio budget required'
                        if a.version in ('node1-harness-canary-v9', 'node1-harness-canary-v10', 'node1-harness-canary-v11'):
                            assert obj['wifiInitBounded'] and obj['wifiPowerSave'] == 0 and obj['portalBacklog'] == 1, 'Bounded radio/server configuration required'
                        if a.version == 'node1-harness-canary-v8':
                            assert obj['wifiInitBounded'] and obj['wifiPowerSave'] == 0, 'Bounded awake radio configuration required'
                        if a.version == 'node1-harness-canary-v6':
                            assert obj['apProtocol'] == 3, 'Setup AP must use the tested b/g protocol mask'
                        if a.version == 'node1-harness-canary-v7':
                            assert obj['wifiPowerSave'] == 0, 'Continuous radio must remain awake'
                        for metric in ('stackFreeBytes', 'uploadStackFreeBytes', 'heartbeatStackFreeBytes'):
                            if metric in obj:
                                assert obj[metric] >= 2048, 'Insufficient stack margin: ' + metric
    except BaseException as error:
        errors.append(str(error))
        stop.set()


def healthy_reader():
    if errors:
        raise RuntimeError(errors[0])


def get(path, allow_retry=True):
    for attempt in range(8 if allow_retry else 1):
        healthy_reader()
        started = time.time()
        try:
            with opener.open('http://192.168.4.1' + path, timeout=45) as r:
                body = r.read()
                declared = r.headers.get('Content-Length')
                assert declared is not None and len(body) == int(declared), 'Incomplete HTTP body'
                e['requests'].append({'path': path, 'hostEpoch': started, 'ms': round((time.time() - started) * 1000), 'bytes': len(body), 'status': r.status})
                return body
        except urllib.error.HTTPError as error:
            e['requests'].append({'path': path, 'hostEpoch': started, 'status': error.code})
            if not allow_retry or error.code != 503 or attempt == 7:
                raise
            time.sleep(3)  # OTA/transport mutex exclusion is an expected 503.
        except (urllib.error.URLError, ConnectionResetError, http.client.IncompleteRead, TimeoutError) as error:
            observed_wifi = wifi_fields(net('show', 'interfaces').stdout)
            e['requests'].append({'path': path, 'hostEpoch': started, 'transportError': str(error),
                                  'wifi': observed_wifi})
            if not allow_retry or attempt == 7:
                raise
            if observed_wifi['ssid'] != key['ssid'] or observed_wifi['state'].lower() != 'connected':
                assert e['states'][-1]['status']['portalActive'], 'Setup window closed; restart acceptance with a fresh window'
                reply = net('connect', 'name=' + profile_name, 'ssid=' + key['ssid'])
                e.setdefault('apReconnects', []).append({'hostEpoch': time.time(), 'returncode': reply.returncode})
                until = time.monotonic() + 25
                while wifi()[0] != key['ssid'] and time.monotonic() < until:
                    healthy_reader()
                    time.sleep(1)
            ap_route_ready()
            time.sleep(2)  # Association can precede Windows DHCP/route readiness.
    raise RuntimeError('HTTP retries exhausted')


def export(label):
    body = get('/log')
    records, hashes = {}, {}
    for line in body.splitlines():
        if not line:
            continue
        r = json.loads(line)
        assert r['nodeId'] == node and r['eventId'] not in records
        records[r['eventId']] = r
        hashes[r['eventId']] = hashlib.sha256(line).hexdigest()
    assert len(records) == 256
    tracked = baseline['recentIdsNewestFirst']
    assert len(tracked) == len(set(tracked)) == 30
    common = set(hashes) & set(baseline['recordHashes'])
    assert all(hashes[x] == baseline['recordHashes'][x] for x in common)
    assert all(x in hashes and hashes[x] == baseline['recordHashes'][x] for x in tracked)
    (out / (label + '.ndjson')).write_bytes(body)
    e['exports'].append({'label': label, 'sha256': hashlib.sha256(body).hexdigest(), 'records': len(records), 'commonCount': len(common), 'trackedThirtyPresentAndByteIdentical': True})


def page_client(index):
    """Separate connections, bounded retries; no browser or Wi-Fi automation here."""
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    result = {'client': index, 'successes': 0, 'busyResponses': 0, 'errors': [],
              'transportRetries': [], 'consecutiveTransportFailures': 0}
    client_results.append(result)
    clients_stop.wait(index * .7)
    while not clients_stop.is_set():
        try:
            for path in ('/status', '/logs?limit=10'):
                with client.open('http://192.168.4.1' + path, timeout=60) as response:
                    raw = response.read()
                    assert len(raw) == int(response.headers['Content-Length']), 'Concurrent body truncated'
                    value = json.loads(raw)
                    if path == '/status':
                        assert value['nodeId'] == node
                    else:
                        assert len(value) == 10 and all(row['nodeId'] == node for row in value)
                        result['successes'] += 1
                        result['consecutiveTransportFailures'] = 0
            clients_stop.wait(5)
        except urllib.error.HTTPError as error:
            if error.code != 503:
                result['errors'].append(str(error))
                return
            result['busyResponses'] += 1
            # Match createPortalPoller's minimum five-second busy backoff.
            # A small per-client offset prevents deterministic lock-step retries.
            try:
                delay = max(5, min(60, float(error.headers.get('Retry-After', '0'))))
            except ValueError:
                delay = 5
            clients_stop.wait(delay + index * .3)
        except (urllib.error.URLError, ConnectionResetError, http.client.IncompleteRead, TimeoutError) as error:
            result['transportRetries'].append({'hostEpoch': time.time(), 'path': path,
                                               'error': type(error).__name__ + ': ' + str(error)})
            result['consecutiveTransportFailures'] += 1
            if result['consecutiveTransportFailures'] >= 3:
                result['errors'].append('Three consecutive transport failures without a complete log response')
                return
            clients_stop.wait(5 + index * .3)
        except BaseException as error:
            result['errors'].append(type(error).__name__ + ': ' + str(error))
            return


reader = None
failure = None
try:
    port.open()
    port.reset_input_buffer()
    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    end = time.monotonic() + 15
    while not e['states'] and time.monotonic() < end:
        healthy_reader()
        time.sleep(.1)
    assert e['states'], 'No complete identity status'
    first = e['states'][-1]['status']
    assert not first['pendingVerification'] and first['wifiConnected']
    if a.renew_portal_window:
        for operation, expected in (('portal-close', False), ('portal', True)):
            issued = time.time()
            command(operation)
            deadline = time.monotonic() + 30
            while not any(row['hostEpoch'] >= issued and row['status']['portalActive'] == expected for row in e['states']):
                healthy_reader()
                assert time.monotonic() < deadline, 'Portal window renewal not verified'
                time.sleep(.1)
        e['portalWindowRenewedAfterIdentityCheck'] = True
    assert e['states'][-1]['status']['portalActive']
    name, password = escape(key['ssid']), escape(key['password'])
    profile_file.write_text('<?xml version="1.0"?><WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1"><name>' + profile_name + '</name><SSIDConfig><SSID><name>' + name + '</name></SSID></SSIDConfig><connectionType>ESS</connectionType><connectionMode>auto</connectionMode><autoSwitch>false</autoSwitch><MSM><security><authEncryption><authentication>WPA2PSK</authentication><encryption>AES</encryption><useOneX>false</useOneX></authEncryption><sharedKey><keyType>passPhrase</keyType><protected>false</protected><keyMaterial>' + password + '</keyMaterial></sharedKey></security></MSM></WLANProfile>', encoding='utf-8')
    assert net('add', 'profile', 'filename=' + str(profile_file.resolve()), 'user=current').returncode == 0
    assert net('set', 'profileorder', 'name=' + profile_name, 'interface=' + original_network['interface'], 'priority=1').returncode == 0
    net('connect', 'name=' + profile_name, 'ssid=' + key['ssid'])
    end = time.monotonic() + 25
    next_connect = time.monotonic() + 8
    while wifi()[0] != key['ssid'] and time.monotonic() < end:
        healthy_reader()
        if time.monotonic() >= next_connect:
            net('connect', 'name=' + profile_name, 'ssid=' + key['ssid'])
            next_connect = time.monotonic() + 8
        time.sleep(1)
    assert wifi()[0] == key['ssid'], 'Setup AP join failed'
    ap_route_ready()
    if a.wait_for_isolation or a.manual_isolation:
        (out/'network-ready.json').write_text(json.dumps({'nodeId':node,'readyEpoch':time.time()}),encoding='utf-8')
        print('WAITING FOR PORTAL TAB ISOLATION: '+str(out/'browser-isolated.json'),flush=True)
        deadline=time.monotonic()+120
        if a.manual_isolation:
            confirmation=manual_browser_isolation(node,health=healthy_reader)
            (out/'browser-isolated.json').write_text(json.dumps(confirmation),encoding='utf-8')
        while not (out/'browser-isolated.json').exists() and time.monotonic()<deadline:
            healthy_reader()
            time.sleep(.25)
        assert (out/'browser-isolated.json').exists(), 'Portal-tab isolation was not verified before timeout'
        isolated=json.loads((out/'browser-isolated.json').read_text(encoding='utf-8'))
        assert isolated['nodeId']==node and isolated['remainingSetupTabs']==0
        assert e['startedEpoch']<=isolated['confirmedEpoch']<=time.time() and time.time()-isolated['confirmedEpoch']<30
        e['browserIsolation']=isolated
        healthy_reader()
    assert b'Wi-Fi' in get('/')
    settings = json.loads(get('/settings'))
    settings.pop('token', None)
    e['settings'] = settings
    assert settings['node'] == node and settings['version'] == a.version
    if a.require_log_cache:
        assert 'portalCacheHits' in first and 'portalCacheBuilds' in first, 'Cache diagnostics unavailable'
        old_rows = json.loads(get('/logs?limit=10'))
        assert len(old_rows) == 10
        # Periodic acquisition remains active; it may legitimately refresh the
        # cache between requests. Never mistake a newly committed row for stale data.
        old_rows = json.loads(get('/logs?limit=10'))
        assert len(old_rows) == 10
        command('sample')
        deadline = time.monotonic() + 20
        while True:
            new_rows = json.loads(get('/logs?limit=10'))
            if new_rows[0]['eventId'] != old_rows[0]['eventId']:
                break
            assert time.monotonic() < deadline, 'Cache did not invalidate after committing a sample'
            time.sleep(.5)
        e['cacheInvalidationProbe'] = {'previousNewestId': old_rows[0]['eventId'], 'newestId': new_rows[0]['eventId']}
    if a.concurrent_clients:
        for invalid in ('0', '31', '-1', 'abc', '100', ''):
            try:
                get('/logs?limit=' + invalid, allow_retry=False)
            except urllib.error.HTTPError as error:
                assert error.code == 400, 'Invalid log limit must return 400'
            else:
                raise AssertionError('Invalid log limit accepted')
        for limit in (1, 10, 30):
            rows = json.loads(get('/logs?limit=' + str(limit)))
            assert len(rows) == limit and all(row['nodeId'] == node for row in rows)
        e['boundedLogLimitsPassed'] = True
    if a.fresh_baseline:
        deadline = time.monotonic() + 90
        while json.loads(get('/status'))['pending'] != 0:
            assert time.monotonic() < deadline, 'Fresh baseline requires zero pending'
            time.sleep(2)
        recent = json.loads(get('/logs'))
        raw_baseline = get('/log')
        hashes = {}
        for line in raw_baseline.splitlines():
            row = json.loads(line)
            assert row['nodeId'] == node and row['eventId'] not in hashes
            hashes[row['eventId']] = hashlib.sha256(line).hexdigest()
        tracked = [row['eventId'] for row in recent]
        assert len(hashes) == 256 and len(tracked) == len(set(tracked)) == 30
        assert all(key in hashes for key in tracked)
        baseline = dict(baseline, recordHashes=hashes, recentIdsNewestFirst=tracked,
                        exportSha256=hashlib.sha256(raw_baseline).hexdigest(),
                        exportBytes=len(raw_baseline), exportEpoch=time.time(), recordCount=len(hashes),
                        result='BASELINE CAPTURED: final cleanup recorded in evidence.json',
                        captureStartedEpoch=time.time(), baselineKind='fresh capture')
        baseline.pop('originalNetworkRestored', None)
        (out / 'baseline.ndjson').write_bytes(raw_baseline)
        (out / 'baseline.json').write_text(json.dumps(baseline, indent=2), encoding='utf-8')
        e['freshBaselineCaptured'] = True
    export('before-stress')
    for index in range(a.concurrent_clients):
        client = threading.Thread(target=page_client, args=(index,), daemon=True)
        clients.append(client)
        client.start()
    for i in range(a.cycles):
        if i in (0, a.cycles // 2):
            command('ota-check')
        rows = json.loads(get('/logs'))
        assert len(rows) == 30 and len({x['eventId'] for x in rows}) == 30
        assert all(x['nodeId'] == node for x in rows)
        state = json.loads(get('/status'))
        assert state['nodeId'] == node
        print(json.dumps({'cycle': i + 1, 'recent': len(rows), 'pending': state['pending']}), flush=True)
        time.sleep(3)
    # A client abort must not break subsequent requests or committed storage.
    for attempt in range(8):
        healthy_reader()
        try:
            with opener.open('http://192.168.4.1/logs', timeout=45) as response:
                assert int(response.headers['Content-Length']) > 128
                assert len(response.read(128)) == 128
            e['clientAbortExercised'] = True
            break
        except (urllib.error.URLError, ConnectionResetError, http.client.IncompleteRead, TimeoutError) as error:
            e.setdefault('abortSetupRetries', []).append({'hostEpoch': time.time(), 'error': str(error)})
            if attempt == 7:
                raise
            get('/status')  # Recover/verify the AP route before retrying setup.
            time.sleep(2)
        except urllib.error.HTTPError as error:
            if error.code != 503 or attempt == 7:
                raise
            time.sleep(3)
    assert len(json.loads(get('/logs'))) == 30
    export('after-stress')
    diagnostic_pending.set()
    time.sleep(5)  # Let any already-issued status reply finish first.
    diagnostic_start = time.time()
    command('storage-check')
    end = time.monotonic() + 90
    while not any(x['hostEpoch'] >= diagnostic_start for x in e['diagnostics']) and time.monotonic() < end:
        healthy_reader()
        time.sleep(.25)
    diagnostic_pending.clear()
    assert e['diagnostics'] and e['diagnostics'][-1]['records'] == e['diagnostics'][-1]['valid'] == 256
    assert e['diagnostics'][-1]['invalid'] == 0
    checked_at = e['diagnostics'][-1]['hostEpoch']
    command('status')
    deadline = time.monotonic() + 20
    while not any(row['hostEpoch'] > checked_at for row in e['states']):
        healthy_reader()
        assert time.monotonic() < deadline, 'No fresh status after journal scan'
        time.sleep(.1)
    final_status = e['states'][-1]['status']
    assert final_status['allocationFailures'] == final_status['tlsRecordMisses'] == 0, 'Post-journal memory gate failed'
    recovery_deadline = time.monotonic() + 60
    while any(row['successes'] < 2 or row['consecutiveTransportFailures'] for row in client_results):
        healthy_reader()
        assert not any(row['errors'] for row in client_results), 'Concurrent client exhausted recovery'
        assert time.monotonic() < recovery_deadline, 'Concurrent client did not recover before deadline'
        time.sleep(.25)
    clients_stop.set()
    for client in clients:
        client.join(65)
    e['concurrentClientResults'] = client_results
    assert all(not client.is_alive() for client in clients), 'Concurrent client did not stop'
    assert all(row['successes'] >= 2 and not row['errors'] for row in client_results), 'Concurrent client fairness/integrity failed'
    healthy_reader()
    assert any('OTA canary: stable fleet version inspected' in x['text'] for x in e['messages']), 'Successful OTA manifest TLS probe required'
    assert any('Telemetry HTTP 200' in x['text'] for x in e['messages']), 'Successful telemetry during test required'
    assert not any('0x7F00' in x['text'] for x in e['messages'])
    if a.require_log_cache:
        assert max(row['status']['portalCacheHits'] for row in e['states']) > first['portalCacheHits'], 'No observed cache hits'
    e['result'] = 'PASS: streaming portal/OTA manifest TLS/client abort, exact tracked records and valid journal; zero observed allocation failures'
except BaseException as error:
    e['result'] = 'INCOMPLETE OR FAIL: ' + type(error).__name__ + ': ' + str(error)
    e['failureLine'] = traceback.extract_tb(error.__traceback__)[-1].lineno
    failure = error
finally:
    clients_stop.set()
    for client in clients:
        client.join(65)
    e['concurrentClientResults'] = client_results
    stop.set()
    if reader:
        reader.join(3)
    e['serialReaderStopped'] = reader is None or not reader.is_alive()
    if port.is_open:
        port.close()
    try:
        restored, attempts = restore_wifi(net, original_network)
        e['originalNetworkRestored'], e['restoreAttempts'] = restored, attempts
        deleted = net('delete', 'profile', 'name=' + profile_name)
        e['temporaryProfileRemoved'] = (deleted.returncode == 0 and
                                        profile_name not in net('show', 'profiles').stdout)
    except Exception as cleanup_error:
        e['cleanupError'] = str(cleanup_error)
        e['originalNetworkRestored'] = False
    profile_file.unlink(missing_ok=True)
    if e.get('originalNetworkRestored'):
        try:
            ready, evidence = ensure_ipv4(run_network, original_network['interface'], original_prefix)
            e['originalIpv4Readiness'] = evidence
            e['originalNetworkRestored'] = ready
        except Exception as route_error:
            e['originalNetworkRestored'] = False
            e['cleanupError'] = str(route_error)
    if (not e.get('originalNetworkRestored') or not e.get('temporaryProfileRemoved') or
            not e['serialReaderStopped'] or errors):
        e['readerErrors'] = errors
        e['result'] = 'INCOMPLETE OR FAIL: cleanup/serial gate did not pass; checks=' + e['result']
    e['completedEpoch'] = time.time()
    (out / 'evidence.json').write_text(json.dumps(e, indent=2), encoding='utf-8')
    print(e['result'] + '; original Wi-Fi restored=' + str(e['originalNetworkRestored']), flush=True)

if failure is not None or not e['result'].startswith('PASS:'):
    raise SystemExit(1)
