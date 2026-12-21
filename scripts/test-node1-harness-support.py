import unittest
from types import SimpleNamespace
from node1_harness_support import json_frames, restore_wifi, ipv4_on_network, ensure_ipv4
from fleet_hardware import NODES, registered_node, require_installation_ready
from unittest.mock import patch, Mock
from node1_harness_support import manual_browser_isolation


class SupportTests(unittest.TestCase):
    def test_restore_waits_for_asynchronous_scan_before_connect(self):
        elapsed, scanned_at, connected = [0], [None], [False]
        def net(*args):
            if args[:2] == ('show', 'networks'):
                scanned_at[0] = elapsed[0]
            if args[0] == 'connect':
                connected[0] = scanned_at[0] is not None and elapsed[0] - scanned_at[0] >= 3
            body = 'Name : Wi-Fi\nState : connected\nSSID : Original\nProfile : Original' if connected[0] else 'State : disconnected'
            return SimpleNamespace(returncode=0 if connected[0] or args[0] != 'connect' else 1, stdout=body)
        ok, attempts = restore_wifi(net, {'interface':'Wi-Fi','ssid':'Original','profile':'Original'},
                                    clock=lambda:elapsed[0], sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
        self.assertTrue(ok)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]['scanSettleSeconds'], 3)

    def test_prompt_is_separate_process_and_validates_identity(self):
        child = Mock(returncode=0)
        child.poll.return_value = 0
        child.communicate.return_value = ('{"nodeId":"esp32-3013a5f4e9d4","remainingSetupTabs":0}', '')
        with patch('node1_harness_support.subprocess.Popen', return_value=child) as spawn:
            result = manual_browser_isolation('esp32-3013a5f4e9d4')
        self.assertEqual(result['remainingSetupTabs'], 0)
        self.assertIn('node1_harness_support.py', spawn.call_args.args[0][1])
        child.terminate.assert_not_called()
        child.communicate.return_value = ('{"nodeId":"wrong","remainingSetupTabs":0}', '')
        with patch('node1_harness_support.subprocess.Popen', return_value=child):
            with self.assertRaises(ValueError):
                manual_browser_isolation('esp32-3013a5f4e9d4')

    def test_unhealthy_reader_terminates_prompt_so_caller_can_restore_wifi(self):
        child = Mock()
        child.poll.return_value = None
        child.communicate.return_value = ('', '')
        with patch('node1_harness_support.subprocess.Popen', return_value=child):
            with self.assertRaisesRegex(RuntimeError, 'reader failed'):
                manual_browser_isolation('esp32-3013a5f4e9d4', health=Mock(side_effect=RuntimeError('reader failed')))
        child.terminate.assert_called_once()

    def test_prompt_native_crash_is_failure(self):
        child = Mock(returncode=1)
        child.poll.return_value = 1
        child.communicate.return_value = ('', 'Tcl native crash')
        with patch('node1_harness_support.subprocess.Popen', return_value=child):
            with self.assertRaisesRegex(RuntimeError, 'Tcl native crash'):
                manual_browser_isolation('esp32-3013a5f4e9d4')

    def test_restore_refreshes_network_list_before_reconnect(self):
        elapsed, calls, connected = [0], [], [False]
        def net(*args):
            calls.append(args)
            if args[:2] == ('show','networks'):
                return SimpleNamespace(returncode=0,stdout='Network is visible')
            if args[0] == 'connect':
                connected[0] = any(call[:2] == ('show','networks') for call in calls)
            body='Name : Wi-Fi\nState : connected\nSSID : Original\nProfile : Original' if connected[0] else 'State : disconnected'
            return SimpleNamespace(returncode=0 if connected[0] else 1,stdout=body)
        ok, attempts=restore_wifi(net,{'interface':'Wi-Fi','ssid':'Original','profile':'Original'},
                                 clock=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
        self.assertTrue(ok)
        self.assertEqual(attempts[0]['networkListRefreshReturncode'],0)

    def test_missing_sensor_and_unhealthy_current_status_block_installation(self):
        node='esp32-7839a3f4e9d4'
        good={'nodeId':node,'sensorAddress':0x53,'storageReady':True,'wifiConnected':True,'pendingVerification':False,
              'calibration':{'nodeId':node,'revision':NODES[node][2],'enabled':True}}
        require_installation_ready(good,node)
        require_installation_ready(dict(good,sensorAddress=0x1d),node)
        for change in ({'sensorAddress':0},{'sensorAddress':None},{'wifiConnected':False},{'storageReady':False},{'pendingVerification':True},{'nodeId':'esp32-3013a5f4e9d4'}):
            with self.assertRaises(ValueError):
                require_installation_ready(dict(good,**change),node)

    def test_registered_ids_match_mac_byte_order_and_are_unique(self):
        self.assertEqual(len(NODES), 4)
        self.assertEqual(len({item[1] for item in NODES.values()}), 4)
        for node, (_, mac, revision) in NODES.items():
            self.assertEqual(node, 'esp32-' + ''.join(reversed(mac.split(':'))))
            self.assertTrue(revision.startswith('n'))
            self.assertEqual(registered_node(node), node)

    def test_unregistered_target_is_rejected(self):
        for target in ('esp32-000000000000', '', 'Node 2'):
            with self.assertRaises(ValueError):
                registered_node(target)

    def test_stale_router_address_is_not_ap_readiness(self):
        self.assertFalse(ipv4_on_network(' IP Address: 192.168.29.220\n', '192.168.4.0/24'))
        self.assertTrue(ipv4_on_network(' IP Address: 192.168.4.2\n', '192.168.4.0/24'))

    def test_dhcp_recovery_uses_only_named_interface(self):
        calls = []
        def run(args, timeout):
            calls.append(args)
            renewed = any('/renew' in call for call in calls)
            return SimpleNamespace(returncode=0, stdout=' IP Address: ' + ('192.168.4.2' if renewed else '192.168.29.220'))
        ok, evidence = ensure_ipv4(run, 'Wi-Fi', '192.168.4.0/24')
        self.assertTrue(ok)
        self.assertIn(['ipconfig', '/release', 'Wi-Fi'], calls)
        self.assertIn(['ipconfig', '/renew', 'Wi-Fi'], calls)
        self.assertGreater(len(evidence), 2)

    def test_ready_address_does_not_renew(self):
        calls = []
        def run(args, timeout):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout=' IP Address: 192.168.4.3')
        self.assertTrue(ensure_ipv4(run, 'Wi-Fi', '192.168.4.0/24')[0])
        self.assertEqual(len(calls), 1)

    def test_intact_diagnostic_survives_uart_prefix_suffix(self):
        line = 'HTTP 200 {"diagnostic":"storage-check","nodeId":"n1","valid":256} log'
        self.assertEqual(list(json_frames(line))[0]['valid'], 256)

    def test_damaged_json_is_not_invented(self):
        self.assertEqual(list(json_frames('{"nodeId":"n1","valid":25HTTP 2006}')), [])
        self.assertEqual(list(json_frames('{"calibration":{"nodeId":"n1"}}')), [])

    def test_two_objects_are_not_joined(self):
        line = '{"nodeId":"n1","version":"v"}{"nodeId":"n1","diagnostic":"storage-check"}'
        self.assertEqual(len(list(json_frames(line))), 2)

    def test_restore_checks_profile_not_just_ssid_and_retries(self):
        elapsed = [0]
        connects = []
        def net(*args):
            if args[0] == 'connect':
                connects.append(args)
            profile = 'Original' if len(connects) >= 2 else 'Wrong'
            return SimpleNamespace(returncode=0, stdout='Name : Wi-Fi\nState : connected\nSSID : Network\nProfile : ' + profile)
        ok, attempts = restore_wifi(net, {'interface':'Wi-Fi','ssid':'Network','profile':'Original'},
                                    clock=lambda: elapsed[0], sleep=lambda n: elapsed.__setitem__(0, elapsed[0]+n))
        self.assertTrue(ok)
        self.assertEqual(len(attempts), 2)

    def test_restore_failure_is_bounded(self):
        elapsed = [0]
        net = lambda *a: SimpleNamespace(returncode=1, stdout='State : disconnected')
        ok, attempts = restore_wifi(net, {'interface':'Wi-Fi','ssid':'Network','profile':'Original'}, timeout=20,
                                    clock=lambda: elapsed[0], sleep=lambda n: elapsed.__setitem__(0, elapsed[0]+n))
        self.assertFalse(ok)
        self.assertEqual(len(attempts), 2)


if __name__ == '__main__':
    unittest.main()
