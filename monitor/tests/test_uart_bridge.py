import json
import os
import pty
import select
import socket
import struct
import threading
import time
import unittest

from uart_bridge import listen, open_uart, serve
from uart_decode import SYNC, SYNC_V2, crc8
from remote_control import packet as cmd_packet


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

    def test_bidirectional_packets_and_disconnect_stop(self):
        master, slave=pty.openpty()
        fd=open_uart(os.ttyname(slave))
        server=listen(0)
        stop=threading.Event()
        errors=[]
        def run():
            try:
                serve(fd,server,stop)
            except Exception as exc:
                errors.append(exc)
        worker=threading.Thread(target=run,daemon=True)
        worker.start()
        def frame(seq,target=0,active=False):
            data=struct.pack("<10H4BHHB",seq,20+5*seq,12000 if target else 9920,target,
                             2680 if active else 0,9000,4092,2048,9920,12000,
                             2 if target else 0,0,8 if target else 0,4 if target else 0,5080,8049,0x39|(0x40 if active else 0))
            return SYNC_V2+data+bytes([crc8(data)])
        def read_command(code):
            deadline=time.monotonic()+2
            buf=b""
            while time.monotonic()<deadline:
                if select.select([master],[],[],.1)[0]:
                    buf+=os.read(master,64)
                    if cmd_packet(code) in buf:
                        return
            self.fail("missing UART command "+repr(buf))
        try:
            with socket.create_connection(server.getsockname(),timeout=2) as client:
                with client.makefile("rb") as stream:
                    time.sleep(.1)
                    os.write(master,frame(1))
                    self.assertTrue(json.loads(stream.readline())["remote_capable"])
                    client.sendall(b"raw garbage\nSET 14600\n")
                    self.assertFalse(select.select([master],[],[],.1)[0])
                    client.sendall(b"SET 12")
                    client.sendall(b"000\n")
                    read_command(1)
                    os.write(master,frame(2,12000,True))
                    row=json.loads(stream.readline())
                    self.assertTrue(row["remote_active"])
                    self.assertIn("accepted",row["remote_status"])
            read_command(0)
        finally:
            stop.set()
            worker.join(2)
            server.close()
            os.close(fd); os.close(master); os.close(slave)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])


if __name__ == "__main__":
    unittest.main()
