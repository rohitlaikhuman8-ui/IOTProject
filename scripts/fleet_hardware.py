"""Commissioned hardware identities; require an explicit registered target."""
NODES = {
    'esp32-d01de2f4e9d4': ('Node 1', 'd4:e9:f4:e2:1d:d0', 'n1-20261125-v1'),
    'esp32-7839a3f4e9d4': ('Node 2', 'd4:e9:f4:a3:39:78', 'n2-20261126-v2'),
    'esp32-986aa3f4e9d4': ('Node 3', 'd4:e9:f4:a3:6a:98', 'n3-20261126-v1'),
    'esp32-3013a5f4e9d4': ('Node 4', 'd4:e9:f4:a5:13:30', 'n4-20261126-v1'),
}


def registered_node(value):
    if value not in NODES:
        raise ValueError('Expected one of the four commissioned Node IDs')
    return value


def require_installation_ready(status, node):
    registered_node(node)
    if status.get('nodeId') != node:
        raise ValueError('USB Node ID mismatch')
    calibration = status.get('calibration', {})
    if calibration.get('nodeId') != node or calibration.get('revision') != NODES[node][2] or not calibration.get('enabled'):
        raise ValueError('Saved calibration mismatch or disabled')
    if status.get('sensorAddress') not in (0x1d, 0x53):
        raise ValueError('ADXL345 not detected; check unpowered wiring before installation')
    if not status.get('storageReady') or not status.get('wifiConnected') or status.get('pendingVerification'):
        raise ValueError('Storage/network not ready or previous image not confirmed')


def read_installation_status(port, node, timeout=15):
    """Read current USB status without toggling reset; do not trust old snapshots."""
    import time
    import serial
    from node1_harness_support import json_frames
    stream = serial.Serial(port=None, baudrate=115200, timeout=.1)
    stream.port, stream.dtr, stream.rts = port, False, False
    try:
        stream.open()
        stream.reset_input_buffer()
        deadline, next_request, buffer = time.monotonic()+timeout, 0, bytearray()
        while time.monotonic() < deadline:
            if time.monotonic() >= next_request:
                stream.write(b'\nstatus\n')
                next_request = time.monotonic()+4
            buffer.extend(stream.read(min(stream.in_waiting or 1, 16384)))
            if len(buffer) > 65536:
                raise ValueError('USB status exceeds bound')
            while b'\n' in buffer:
                line, _, tail = buffer.partition(b'\n')
                buffer[:] = tail
                for status in json_frames(line.decode(errors='replace')):
                    if 'version' in status:
                        require_installation_ready(status, node)
                        return status
        raise ValueError('No complete fresh USB installation status')
    finally:
        if stream.is_open:
            stream.close()
