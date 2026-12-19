"""Small, independently testable Windows/UART helpers for Node 1 acceptance."""
import json
import re
import time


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
            reply = net('connect', 'name=' + original['profile'],
                        'ssid=' + original['ssid'], 'interface=' + interface)
            attempts.append({'returncode': reply.returncode, 'message': reply.stdout.strip()})
            next_connect = clock() + 15
        sleep(1)
    return False, attempts
