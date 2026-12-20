"""Windows hardware integration capture. Temporarily joins one ESP32 setup AP.

Reads only status/log routes; does not change saved settings. Restores the original
Wi-Fi profile and closes the manually opened portal. Never prints AP credentials.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.request
import urllib.error
import http.client
from xml.sax.saxutils import escape
import serial
import uuid
from node1_harness_support import wifi_fields, restore_wifi, ensure_ipv4, manual_browser_isolation

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--port', required=True)
parser.add_argument('--node', required=True)
parser.add_argument('--output', required=True, help='New evidence directory')
parser.add_argument('--post-cycle-baseline', help='Existing acknowledged baseline metadata; permits queued records in post-cycle export')
parser.add_argument('--keep-portal-open', action='store_true', help='Keep this capture session open for a separately controlled follow-up test; default closes it')
parser.add_argument('--full-export-only', action='store_true', help='Legacy recent-log endpoint unavailable: protect 30 timestamped records from the complete export; does not claim /logs passed')
parser.add_argument('--manual-isolation', action='store_true', help='Ask the operator locally to close setup tabs before capture')
args = parser.parse_args()
if not re.fullmatch(r'esp32-[a-f0-9]{12}', args.node):
    parser.error('Invalid Node ID')
out = Path(args.output)
out.mkdir(parents=True, exist_ok=False)
profile_name = 'CodexLocalLogCapture-' + uuid.uuid4().hex[:8]
profile_file = out / 'private-profile.xml'
metadata = {'nodeId': args.node, 'captureStartedEpoch': time.time()}
if args.post_cycle_baseline:
    baseline = json.loads(Path(args.post_cycle_baseline).read_text(encoding='utf-8'))
    if (baseline.get('nodeId') != args.node or
            not baseline.get('result', '').startswith('CAPTURE COMPLETE:') or
            baseline.get('portalStatusBeforeExport', {}).get('pending') != 0):
        raise RuntimeError('Post-cycle capture requires an existing same-node acknowledged baseline')
    metadata['postCycleBaseline'] = str(Path(args.post_cycle_baseline))
credentials = {}
serial_buffer = bytearray()
port = serial.Serial(port=None, baudrate=115200, timeout=.2)
port.port = args.port
port.dtr = False
port.rts = False

def netsh(*command):
    return subprocess.run(['netsh', 'wlan', *command], capture_output=True,
                          text=True, timeout=20)

def wifi():
    text = netsh('show', 'interfaces').stdout
    def field(name):
        match = re.search(r'^\s*' + name + r'\s*:\s*(.+)$', text, re.M)
        return match.group(1).strip() if match else ''
    return field('SSID'), field('Profile')

def drain(seconds):
    deadline = time.monotonic() + seconds
    states = []
    while time.monotonic() < deadline:
        if b'\n' not in serial_buffer:
            serial_buffer.extend(port.read(port.in_waiting or 1))
        if b'\n' not in serial_buffer:
            if len(serial_buffer) > 8192:
                raise RuntimeError('Unterminated USB diagnostic exceeds buffer bound')
            continue
        raw, _, remainder = serial_buffer.partition(b'\n')
        serial_buffer[:] = remainder
        line = raw.decode(errors='replace').strip()
        match = re.match(r'Setup Wi-Fi (\S+) password (\S+), open ', line)
        if match:
            credentials.update(ssid=match.group(1), password=match.group(2))
        try:
            state = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(state, dict) and 'nodeId' in state:
            if state['nodeId'] != args.node:
                raise RuntimeError('USB hardware identity mismatch; stopped')
            states.append(state)
    return states

def status():
    for _ in range(3):
        port.write(b'\nstatus\n')
        states = drain(4)
        if states:
            return states[-1]
    raise RuntimeError('No complete USB status after bounded retries')

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    for attempt in range(8):
        try:
            with opener.open('http://192.168.4.1' + path, timeout=30) as response:
                body = response.read()
                length = response.headers.get('Content-Length')
                if length is None or len(body) != int(length):
                    raise RuntimeError('Incomplete HTTP transfer')
                return body
        except urllib.error.HTTPError as error:
            reason = error.read(512).decode(errors='replace')
            metadata.setdefault('httpRetries', []).append({'path':path,'status':error.code,'reason':reason})
            if error.code != 503 or attempt == 7:
                raise
            time.sleep(3)
        except (OSError, RuntimeError, http.client.IncompleteRead) as error:
            metadata.setdefault('httpRetries', []).append({'path':path,'error':str(error),'wifi':wifi_fields(netsh('show','interfaces').stdout)})
            if attempt == 7:
                raise
            if wifi()[0] != credentials['ssid']:
                netsh('connect','name='+profile_name,'ssid='+credentials['ssid'])
                deadline = time.monotonic()+25
                while wifi()[0] != credentials['ssid'] and time.monotonic()<deadline:
                    drain(1)
            ready, observations = ensure_ipv4(run_network, original_network['interface'], '192.168.4.0/24')
            metadata.setdefault('retryIpv4Readiness', []).append(observations)
            if not ready or wifi()[0] != credentials['ssid']:
                raise RuntimeError('Setup Wi-Fi route lost during capture')
            time.sleep(1)

original_ssid, original_profile = wifi()
original_network = wifi_fields(netsh('show', 'interfaces').stdout)
def run_network(command, timeout):
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout)
original_address = run_network(['netsh','interface','ipv4','show','addresses','name='+original_network['interface']],10).stdout
original_prefix = re.search(r'Subnet Prefix:\s*([0-9./]+)', original_address)
if not original_prefix:
    raise RuntimeError('Original Wi-Fi has no IPv4 subnet')
original_prefix = original_prefix[1]
metadata['originalIpv4Prefix'] = original_prefix
if not original_ssid or not original_profile:
    raise RuntimeError('A connected original Wi-Fi profile is required for restoration')
metadata['originalWifiSSID'] = original_ssid
portal_opened = False
try:
    port.open()
    drain(3)
    before = status()
    metadata['serialBefore'] = before
    if before['portalActive'] or before['pendingVerification']:
        raise RuntimeError('Existing setup/update session; leave it undisturbed')
    if not before['wifiConnected'] or not before['storageReady']:
        raise RuntimeError('Saved network/storage not ready')
    port.write(b'portal\n')
    portal_opened = True
    drain(4)
    if not credentials or credentials['ssid'] != 'ESP32-Setup-' + args.node[6:]:
        raise RuntimeError('No matching AP credentials observed; nothing reconfigured')
    name, password = escape(credentials['ssid']), escape(credentials['password'])
    profile_file.write_text('<?xml version="1.0"?><WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1"><name>' + profile_name + '</name><SSIDConfig><SSID><name>' + name + '</name></SSID></SSIDConfig><connectionType>ESS</connectionType><connectionMode>auto</connectionMode><autoSwitch>false</autoSwitch><MSM><security><authEncryption><authentication>WPA2PSK</authentication><encryption>AES</encryption><useOneX>false</useOneX></authEncryption><sharedKey><keyType>passPhrase</keyType><protected>false</protected><keyMaterial>' + password + '</keyMaterial></sharedKey></security></MSM></WLANProfile>', encoding='utf-8')
    if netsh('add', 'profile', 'filename=' + str(profile_file.resolve()), 'user=current').returncode:
        raise RuntimeError('Temporary Wi-Fi profile could not be added')
    if netsh('set','profileorder','name='+profile_name,'interface='+original_network['interface'],'priority=1').returncode:
        raise RuntimeError('Temporary Wi-Fi profile priority failed')
    request = netsh('connect', 'name=' + profile_name, 'ssid=' + credentials['ssid'])
    metadata.setdefault('apConnectionAttempts', []).append({'returncode':request.returncode,'message':request.stdout.strip()})
    deadline = time.monotonic() + 25
    next_connect = time.monotonic() + 8
    while wifi()[0] != credentials['ssid'] and time.monotonic() < deadline:
        if time.monotonic() >= next_connect:
            request = netsh('connect','name='+profile_name,'ssid='+credentials['ssid'])
            metadata['apConnectionAttempts'].append({'returncode':request.returncode,'message':request.stdout.strip()})
            next_connect = time.monotonic()+8
        drain(1)
    if wifi()[0] != credentials['ssid']:
        raise RuntimeError('Laptop did not join expected setup AP')
    ready, observations = ensure_ipv4(run_network, original_network['interface'], '192.168.4.0/24')
    metadata['apIpv4Readiness'] = observations
    if not ready or wifi()[0] != credentials['ssid']:
        raise RuntimeError('Setup Wi-Fi DHCP subnet not ready')
    if args.manual_isolation:
        print('WAITING FOR LOCAL SETUP-TAB CONFIRMATION',flush=True)
        metadata['browserIsolation']=manual_browser_isolation(args.node)
    # Wait for a zero-pending checkpoint so baseline acknowledgments are known.
    for _ in range(8):
        state = json.loads(get('/status'))
        if state.get('nodeId') != args.node:
            raise RuntimeError('HTTP hardware identity mismatch')
        if state['pending'] == 0 or args.post_cycle_baseline:
            break
        drain(2)
    else:
        raise RuntimeError('Queue not drained; preserve partial evidence and retry later')
    metadata['portalStatusBeforeExport'] = state
    recent = None if args.full_export_only else json.loads(get('/logs'))
    body = get('/log')
    export_epoch = time.time()
    records, hashes = {}, {}
    for line in body.split(b'\n'):
        if not line:
            continue
        record = json.loads(line)
        key = record['eventId']
        if record['nodeId'] != args.node or key in records:
            raise RuntimeError('Wrong-node or duplicate local event ID')
        records[key] = record
        hashes[key] = hashlib.sha256(line).hexdigest()
    if recent is None:
        eligible = [key for key, record in records.items() if record.get('sampledAt', 0) > 1577836800]
        if len(eligible) < 30:
            raise RuntimeError('Full-export baseline needs at least 30 timestamped records')
        recent_ids = sorted(eligible, key=lambda key: (records[key]['sampledAt'], records[key].get('uptimeMs', 0), key), reverse=True)[:30]
        metadata['protectedSelection'] = '30 newest timestamped records in complete export; legacy /logs not passed'
    else:
        recent_ids = [r['eventId'] for r in recent]
        metadata['protectedSelection'] = '30 records returned by /logs'
    if len(records) != 256 or len(recent_ids) != 30 or len(set(recent_ids)) != 30:
        raise RuntimeError('Expected complete 256-record export and 30 recent records')
    if not all(key in records for key in recent_ids):
        raise RuntimeError('Recent IDs missing from full export')
    (out / 'log.ndjson').write_bytes(body)
    metadata.update(exportEpoch=export_epoch, exportBytes=len(body),
                    exportSha256=hashlib.sha256(body).hexdigest(),
                    recordCount=len(records), recordHashes=hashes,
                    recentIdsNewestFirst=recent_ids)
    metadata['portalStatusAfterExport'] = json.loads(get('/status'))
    if metadata['portalStatusAfterExport']['nodeId'] != args.node:
        raise RuntimeError('Final HTTP identity mismatch')
    metadata['result'] = 'CAPTURE COMPLETE: comparison and physical power-cycle are separate steps'
    print('Captured 256 local records and 30 protected event IDs; complete HTTP length verified', flush=True)
except BaseException as error:
    metadata['result'] = 'INCOMPLETE: ' + str(error)
    raise
finally:
    metadata['portalLeftOpenForFollowup'] = portal_opened and args.keep_portal_open
    if portal_opened and not args.keep_portal_open:
        port.write(b'portal-close\n')
        drain(2)
    if port.is_open:
        port.close()
    metadata['originalNetworkRestored'], metadata['restoreAttempts'] = restore_wifi(netsh, original_network)
    if metadata['originalNetworkRestored']:
        ready, observations = ensure_ipv4(run_network, original_network['interface'], original_prefix)
        metadata['originalIpv4Readiness'] = observations
        metadata['originalNetworkRestored'] = ready
    deleted = netsh('delete', 'profile', 'name=' + profile_name)
    metadata['temporaryProfileRemoved'] = deleted.returncode == 0 and profile_name not in netsh('show','profiles').stdout
    if profile_file.exists():
        profile_file.unlink()
    metadata['captureCompletedEpoch'] = time.time()
    (out / 'metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print('Original Wi-Fi restored: ' + str(metadata['originalNetworkRestored']), flush=True)
    if not metadata['originalNetworkRestored'] or not metadata['temporaryProfileRemoved']:
        raise RuntimeError('Capture cleanup failed; baseline cannot be used for installation')
