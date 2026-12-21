"""Small, independently testable Windows/UART helpers for Node 1 acceptance."""
import json
import ipaddress
import re
import time
import subprocess
import sys
from pathlib import Path


def ipv4_on_network(body, network):
    expected = ipaddress.IPv4Network(network, strict=False)
    addresses = re.findall(r'^\s*IP Address\s*:\s*([0-9.]+)', body, re.M)
    return any(ipaddress.IPv4Address(address) in expected for address in addresses)


def manual_browser_isolation(node, *, health=None, timeout=120):
    """Keep Tcl objects out of the threaded serial/HTTP process entirely."""
    child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), node, str(timeout)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        deadline = time.monotonic() + timeout + 5
        while child.poll() is None:
            if health:
                health()
            if time.monotonic() >= deadline:
                raise TimeoutError('Local confirmation process exceeded its deadline')
            time.sleep(.1)
        output, error = child.communicate(timeout=2)
        if child.returncode:
            raise RuntimeError('Local confirmation failed: ' + error.strip()[-500:])
        confirmation = json.loads(output)
        if confirmation.get('nodeId') != node or confirmation.get('remainingSetupTabs') != 0:
            raise ValueError('Local confirmation identity mismatch')
        return confirmation
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate(timeout=3)


def _local_dialog(node, timeout):
    """Local operator dialog; does not read or control a browser or require Internet."""
    import tkinter as tk
    outcome = {}
    deadline = time.monotonic()+timeout
    dialog = tk.Tk()
    dialog.title('ESP32 test: close setup tabs, then Continue')
    dialog.geometry('630x280')
    tk.Label(dialog,text='Testing '+node,font=('Segoe UI',12,'bold')).pack(pady=(15,8))
    tk.Label(dialog,text='The laptop is now on this node\'s setup Wi-Fi.\n\nClose EVERY ESP32 setup tab (192.168.4.1) in all browsers.\nLeave Wi-Fi and USB unchanged. Keep setup tabs closed during the test.\n\nClick Continue only after the tabs are closed.\nThe test restores your original Wi-Fi automatically.',font=('Segoe UI',10),justify='left').pack(padx=15)
    def confirm():
        outcome['confirmation']={'nodeId':node,'remainingSetupTabs':0,'confirmedEpoch':time.time(),'confirmationSource':'operator clicked local Continue after closing setup tabs'}
        dialog.destroy()
    def cancel():
        outcome['cancelled']=True
        dialog.destroy()
    buttons=tk.Frame(dialog)
    buttons.pack(pady=15)
    tk.Button(buttons,text='Continue — setup tabs are closed',command=confirm).pack(side='left',padx=8)
    tk.Button(buttons,text='Cancel and restore Wi-Fi',command=cancel).pack(side='left',padx=8)
    dialog.protocol('WM_DELETE_WINDOW',cancel)
    def monitor():
        if time.monotonic()>=deadline:
            outcome['timedOut']=True
            dialog.destroy()
        else:
            dialog.after(250,monitor)
    dialog.after(250,monitor)
    dialog.lift()
    dialog.mainloop()
    if 'error' in outcome:
        raise outcome['error']
    if outcome.get('timedOut'):
        raise TimeoutError('Portal-tab isolation was not confirmed before timeout')
    if outcome.get('cancelled') or 'confirmation' not in outcome:
        raise RuntimeError('Operator cancelled isolation; restoring Wi-Fi')
    return outcome['confirmation']


def ensure_ipv4(run, interface, network, *, clock=time.monotonic, sleep=time.sleep):
    """Association is insufficient: renew a stale DHCP address on this interface."""
    observations = []
    def ready():
        reply = run(['netsh', 'interface', 'ipv4', 'show', 'addresses', 'name=' + interface], 10)
        observations.append({'operation': 'address', 'details': reply.stdout})
        return reply.returncode == 0 and ipv4_on_network(reply.stdout, network)
    if ready():
        return True, observations
    for operation in ('/release', '/renew'):
        reply = run(['ipconfig', operation, interface], 45)
        observations.append({'operation': operation, 'returncode': reply.returncode, 'details': reply.stdout})
    deadline = clock() + 20
    while clock() < deadline:
        if ready():
            return True, observations
        sleep(1)
    return False, observations


def wifi_fields(body):
    def value(name):
        found = re.search(r'^\s*' + name + r'\s*:\s*(.+)$', body, re.M)
        return found[1].strip() if found else ''
    return {'ssid': value('SSID'), 'profile': value('Profile'),
            'state': value('State'), 'interface': value('Name')}


def json_frames(line):
    """Recover intact objects surrounded by UART logs, never repair corrupt JSON."""
    decoder = json.JSONDecoder()
    offset = 0
    while offset < len(line):
        start = line.find('{', offset)
        if start < 0:
            return
        try:
            obj, length = decoder.raw_decode(line[start:])
        except ValueError:
            offset = start + 1
            continue
        if isinstance(obj, dict) and 'nodeId' in obj and ('version' in obj or 'diagnostic' in obj):
            yield obj
        offset = start + length


def restore_wifi(net, original, *, timeout=60, clock=time.monotonic, sleep=time.sleep):
    """Reconnect the exact profile/interface; retain command results for evidence."""
    attempts = []
    deadline = clock() + timeout
    next_connect = 0
    interface = original['interface']
    net('disconnect', 'interface=' + interface)
    sleep(1)
    while clock() < deadline:
        current = wifi_fields(net('show', 'interfaces').stdout)
        if (current['state'].lower() == 'connected' and
                current['ssid'] == original['ssid'] and
                current['profile'] == original['profile']):
            return True, attempts
        if clock() >= next_connect:
            # Windows can retain the setup AP's stale available-network list.
            # Refresh it before asking WLAN AutoConfig to reconnect elsewhere.
            scanned = net('show', 'networks', 'mode=bssid', 'interface=' + interface)
            # The query triggers an asynchronous Intel/WLAN scan. Connecting
            # immediately can still use the setup AP's stale BSS list.
            sleep(3)
            reply = net('connect', 'name=' + original['profile'],
                        'ssid=' + original['ssid'], 'interface=' + interface)
            attempts.append({'returncode': reply.returncode, 'message': reply.stdout.strip(),
                             'networkListRefreshReturncode': scanned.returncode,
                             'scanSettleSeconds': 3})
            next_connect = clock() + 15
        sleep(1)
    return False, attempts


if __name__ == '__main__':
    try:
        from fleet_hardware import registered_node
        print(json.dumps(_local_dialog(registered_node(sys.argv[1]), int(sys.argv[2]))), flush=True)
    except Exception as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(2)
