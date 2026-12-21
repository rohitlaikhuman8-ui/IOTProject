"""Safety gates for retrying a one-shot OTA fixture after transport failure."""
import re


def retryable_transport_failure(line, case, activated):
    if activated or case not in ('success', 'rollback', 'zero-size'):
        return False
    return bool(re.search(r'OTA HTTPS hop=\d+ status=(?:-\d+|[45]\d\d)\b', line) or
                any(token in line for token in ('OTA download timeout:', 'OTA connection closed:',
                                                'OTA bench fixture refused:')))


def retry_ready(state, status_epoch, failure_epoch, running_version, now):
    return (now >= failure_epoch + 3 and status_epoch > failure_epoch and
            state.get('version') == running_version and not state.get('pendingVerification', True) and
            state.get('wifiConnected') and 0 < state.get('lastCloudAgeMs', 999999) < 15000 and
            state.get('pendingRecords', 999) <= 2)
