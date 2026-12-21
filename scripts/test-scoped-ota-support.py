import unittest
from scoped_ota_support import retry_ready, retryable_transport_failure


class RetryTests(unittest.TestCase):
    def test_only_transport_errors_before_activation_are_retryable(self):
        for line in ('OTA HTTPS hop=0 status=-1 length=-1', 'OTA HTTPS hop=1 status=503 length=0',
                     'OTA download timeout: remaining=80', 'OTA connection closed: remaining=90',
                     'OTA bench fixture refused: busy or invalid fixture URL'):
            self.assertTrue(retryable_transport_failure(line, 'success', False))
            self.assertFalse(retryable_transport_failure(line, 'success', True))
            self.assertFalse(retryable_transport_failure(line, 'interrupted', False))

    def test_integrity_or_flash_errors_are_not_hidden_by_transport_retries(self):
        for line in ('OTA validation failed: remaining=0 hashMatch=0 flashError=0',
                     'OTA transfer stopped: flashError=5', 'OTA rejected download URL',
                     'OTA HTTPS hop=0 status=302 length=0'):
            self.assertFalse(retryable_transport_failure(line, 'success', False))

    def test_retry_requires_fresh_confirmed_original_firmware_and_cloud(self):
        good = {'version':'seed','pendingVerification':False,'wifiConnected':True,
                'lastCloudAgeMs':200,'pendingRecords':0}
        self.assertTrue(retry_ready(good, 104, 100, 'seed', 105))
        self.assertFalse(retry_ready(good, 99, 100, 'seed', 105))
        self.assertFalse(retry_ready(good, 101, 100, 'seed', 102))
        for changes in ({'version':'new'}, {'pendingVerification':True}, {'wifiConnected':False},
                        {'lastCloudAgeMs':16000}, {'lastCloudAgeMs':0}, {'pendingRecords':3}):
            self.assertFalse(retry_ready(dict(good, **changes), 104, 100, 'seed', 105))


if __name__ == '__main__':
    unittest.main()
