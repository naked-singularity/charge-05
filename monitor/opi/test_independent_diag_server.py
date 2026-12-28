"""Synthetic end-to-end TCP test; does not open UART, I2C or DUT."""
import json
import socket
import threading
import time
import unittest
from unittest.mock import patch

from monitor.opi import independent_diag_server as server
from monitor.opi.independent_diag_wire import CYCLE_MUX, Cycle


class FakeUART:
    def __init__(self):
        self.seq = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, timeout):
        time.sleep(0.001)
        start = self.seq
        self.seq += 2
        return [Cycle(seq & 0xffff, seq * 14, 0,
                      tuple((mux, seq & 1023) for mux in CYCLE_MUX))
                for seq in range(start, self.seq)]


class FakeADS:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def sample(self, channel):
        time.sleep(0.001)
        return time.monotonic_ns(), channel, channel * 0.002


class TCPIntegration(unittest.TestCase):
    def test_both_sources_share_read_only_jsonl_feed(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        stop = threading.Event()
        errors = []

        def run():
            try:
                server.serve(port=port, with_ads=True, stop_event=stop)
            except BaseException as exc:
                errors.append(exc)

        with patch.object(server, 'DiagnosticUART', FakeUART), patch.object(server, 'ADS1015', FakeADS):
            thread = threading.Thread(target=run, daemon=True)
            thread.start()
            try:
                conn = None
                for _ in range(200):
                    try:
                        conn = socket.create_connection(('127.0.0.1', port), timeout=0.1)
                        break
                    except ConnectionRefusedError:
                        time.sleep(0.005)
                self.assertIsNotNone(conn)
                with conn:
                    conn.settimeout(2)
                    rows = []
                    pending = b''
                    until = time.monotonic() + 2
                    while time.monotonic() < until and (sum(r['source']=='attiny404_cycle' for r in rows) < 100 or
                                                        {r.get('channel') for r in rows if r['source']=='ads1015'} != set(range(4))):
                        pending += conn.recv(65536)
                        while b'\n' in pending:
                            line, pending = pending.split(b'\n', 1)
                            rows.append(json.loads(line))
                    fast = [r for r in rows if r['source']=='attiny404_cycle']
                    slow = [r for r in rows if r['source']=='ads1015']
                    self.assertGreaterEqual(len(fast), 100)
                    self.assertEqual({r['channel'] for r in slow}, set(range(4)))
                    self.assertEqual([r['sequence'] for r in fast], list(range(fast[0]['sequence'], fast[0]['sequence'] + len(fast))))
                    self.assertTrue(all(len(r['samples']) == 14 and r['host_receive_ns'] > 0 for r in fast))
                    self.assertTrue(all(r['host_monotonic_ns'] > 0 for r in slow))
            finally:
                stop.set()
                thread.join(timeout=3)
            self.assertFalse(thread.is_alive(), 'server did not stop')
            self.assertFalse(errors, errors)


if __name__ == '__main__':
    unittest.main()
