import json
import os
import pty
import socket
import struct
import threading
import time
import unittest

from uart_bridge import listen, open_uart, serve
from uart_decode import SYNC, crc8


def packet(seq):
    payload = struct.pack("<10H4B", seq, 20, 12980, 13000, 2000, 12345,
                          1200, 80, 12960, 13010, 2, 0, 9, 3)
    return SYNC + payload + bytes([crc8(payload)])


class BridgeTest(unittest.TestCase):
    def test_pty_tcp_reconnect_and_no_writeback(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        fd = open_uart(os.ttyname(slave))
        self.addCleanup(os.close, fd)
        server = listen(0)
        self.addCleanup(server.close)
        stop = threading.Event()
        errors = []

        def run():
            try:
                serve(fd, server, stop)
            except Exception as exc:
                errors.append(exc)

        worker = threading.Thread(target=run, daemon=True)
        worker.start()

        def finish():
            stop.set()
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])

        self.addCleanup(finish)
        address = server.getsockname()
        self.assertEqual(address[0], "127.0.0.1")
        with socket.create_connection(address, timeout=2) as client:
            with client.makefile("rb") as stream:
                time.sleep(0.1)
                bad = packet(99)
                os.write(master, b"junk" + bad[:-1] + bytes([bad[-1] ^ 1]))
                os.write(master, packet(0)[:8])
                os.write(master, packet(0)[8:] + packet(1))
                row = json.loads(stream.readline())
                self.assertEqual(row["seq"], 0)
                self.assertEqual(row["error_mv"], -20)
                self.assertIsNone(row["seq_gap"])
                row = json.loads(stream.readline())
                self.assertEqual(row["seq"], 1)
                self.assertEqual(row["seq_gap"], 0)
                client.sendall(b"do not forward")
                time.sleep(0.05)
                os.set_blocking(master, False)
                with self.assertRaises(BlockingIOError):
                    os.read(master, 1024)
        with socket.create_connection(address, timeout=2) as client:
            time.sleep(0.1)
            os.write(master, packet(3))
            with client.makefile("rb") as stream:
                row = json.loads(stream.readline())
                self.assertEqual(row["seq"], 3)
                self.assertEqual(row["seq_gap"], 1)


if __name__ == "__main__":
    unittest.main()
