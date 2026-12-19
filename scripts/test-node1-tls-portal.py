"""Node 1 hardware acceptance: portal streaming, cloud TLS and OTA manifest reuse.

Windows only. Requires an already-open startup AP and private AP credentials JSON.
Never submits settings, reboots, stages OTA images, or changes the fleet manifest.
Temporary laptop Wi-Fi profile is removed and original network restored finally.
Run only on the isolated Node 1 canary, with the other nodes left unchanged.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

import serial

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--port', default='COM5')
p.add_argument('--credentials', required=True)
p.add_argument('--version', required=True)
p.add_argument('--baseline', required=True, help='Pre-install capture directory')
p.add_argument('--output', required=True)
p.add_argument('--cycles', type=int, default=20)
a = p.parse_args()
if not 4 <= a.cycles <= 60:
    p.error('Use 4–60 cycles')
node = 'esp32-d01de2f4e9d4'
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
stop = threading.Event()
errors = []
write_lock = threading.Lock()
port = serial.Serial(port=None, baudrate=115200, timeout=.1)
port.port, port.dtr, port.rts = a.port, False, False
profile_name = 'CodexNode1TlsAcceptance'
profile_file = out / 'private-profile.xml'
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def net(*args):
    return subprocess.run(['netsh', 'wlan', *args], capture_output=True, text=True, timeout=20)


def wifi():
    body = net('show', 'interfaces').stdout
    def value(name):
        m = re.search(r'^\s*' + name + r'\s*:\s*(.+)$', body, re.M)
        return m[1].strip() if m else ''
    return value('SSID'), value('Profile')


original_ssid, original_profile = wifi()
assert original_ssid and original_profile
e['originalWifiSSID'] = original_ssid


def command(value):
    assert value in ('status', 'ota-check', 'storage-check')
    with write_lock:
        port.write(('\n' + value + '\n').encode())


def collect():
    buf = bytearray()
    next_status = 0
    try:
        while not stop.is_set():
            if time.monotonic() >= next_status:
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
                try:
                    obj = json.loads(line)
                except ValueError:
                    if any(x in line for x in ('OTA ', 'Cloud transport error:', 'esp-tls', 'HTTP ', 'HTTP_CLIENT', 'Node esp32-')):
                        if len(line) < 700:
                            e['messages'].append({'hostEpoch': time.time(), 'text': line})
                    if line.startswith('Node esp32-'):
                        raise RuntimeError('Unexpected reboot during acceptance')
                    continue
                if isinstance(obj, dict) and 'nodeId' in obj:
                    assert obj['nodeId'] == node, 'Wrong USB node'
                    if obj.get('diagnostic') == 'storage-check':
                        e['diagnostics'].append(obj)
                    elif 'version' in obj:
                        e['states'].append({'hostEpoch': time.time(), 'status': obj})
                        assert obj['version'] == a.version, 'Wrong canary version'
                        assert obj['calibration'] == baseline['serialBefore']['calibration']
                        assert obj['allocationFailures'] == 0, 'Allocation failure observed'
                        assert obj.get('tlsRecordMisses', 0) == 0, 'TLS record reserve exhausted'
                        assert obj.get('tlsRecordsInUse', 0) <= 2, 'TLS record accounting invalid'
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
        except (urllib.error.URLError, ConnectionResetError) as error:
            e['requests'].append({'path': path, 'hostEpoch': started, 'transportError': str(error)})
            if not allow_retry or attempt == 7:
                raise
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


reader = None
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
    assert first['portalActive'] and not first['pendingVerification'] and first['wifiConnected']
    name, password = escape(key['ssid']), escape(key['password'])
    profile_file.write_text('<?xml version="1.0"?><WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1"><name>' + profile_name + '</name><SSIDConfig><SSID><name>' + name + '</name></SSID></SSIDConfig><connectionType>ESS</connectionType><connectionMode>manual</connectionMode><MSM><security><authEncryption><authentication>WPA2PSK</authentication><encryption>AES</encryption><useOneX>false</useOneX></authEncryption><sharedKey><keyType>passPhrase</keyType><protected>false</protected><keyMaterial>' + password + '</keyMaterial></sharedKey></security></MSM></WLANProfile>', encoding='utf-8')
    assert net('add', 'profile', 'filename=' + str(profile_file.resolve()), 'user=current').returncode == 0
    assert net('connect', 'name=' + profile_name, 'ssid=' + key['ssid']).returncode == 0
    end = time.monotonic() + 25
    while wifi()[0] != key['ssid'] and time.monotonic() < end:
        healthy_reader()
        time.sleep(1)
    assert wifi()[0] == key['ssid'], 'Setup AP join failed'
    assert b'Wi-Fi' in get('/')
    settings = json.loads(get('/settings'))
    settings.pop('token', None)
    e['settings'] = settings
    assert settings['node'] == node and settings['version'] == a.version
    export('before-stress')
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
    with opener.open('http://192.168.4.1/logs', timeout=45) as response:
        response.read(128)
    e['clientAbortExercised'] = True
    assert len(json.loads(get('/logs'))) == 30
    export('after-stress')
    command('storage-check')
    end = time.monotonic() + 55
    while not e['diagnostics'] and time.monotonic() < end:
        healthy_reader()
        time.sleep(.25)
    assert e['diagnostics'] and e['diagnostics'][-1]['records'] == e['diagnostics'][-1]['valid'] == 256
    assert e['diagnostics'][-1]['invalid'] == 0
    healthy_reader()
    assert any('OTA canary: stable fleet version inspected' in x['text'] for x in e['messages']), 'Successful OTA manifest TLS probe required'
    assert any('Telemetry HTTP 200' in x['text'] for x in e['messages']), 'Successful telemetry during test required'
    assert not any('0x7F00' in x['text'] for x in e['messages'])
    e['result'] = 'PASS: streaming portal/OTA manifest TLS/client abort, exact tracked records and valid journal; zero observed allocation failures'
except BaseException as error:
    e['result'] = 'INCOMPLETE OR FAIL: ' + str(error)
    raise
finally:
    stop.set()
    if reader:
        reader.join(3)
    if port.is_open:
        port.close()
    net('connect', 'name=' + original_profile, 'ssid=' + original_ssid)
    end = time.monotonic() + 30
    while wifi()[0] != original_ssid and time.monotonic() < end:
        time.sleep(1)
    e['originalNetworkRestored'] = wifi()[0] == original_ssid
    net('delete', 'profile', 'name=' + profile_name)
    profile_file.unlink(missing_ok=True)
    e['completedEpoch'] = time.time()
    (out / 'evidence.json').write_text(json.dumps(e, indent=2), encoding='utf-8')
    print(e['result'] + '; original Wi-Fi restored=' + str(e['originalNetworkRestored']), flush=True)
