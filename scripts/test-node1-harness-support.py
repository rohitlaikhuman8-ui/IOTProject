import unittest
from types import SimpleNamespace
from node1_harness_support import json_frames, restore_wifi


class SupportTests(unittest.TestCase):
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
