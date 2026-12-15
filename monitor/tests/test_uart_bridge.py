import json
import os
import pty
import socket
import struct
import threading
import time
import unittest

from uart_bridge import listen, open_uart, serve
from uart_decode import SYNC, SYNC_V2, SYNC_V4, crc8
from uart_remote import packet as command_packet, ARM, STOP


def packet(seq):
    payload = struct.pack("<10H4B", seq, 20, 12980, 13000, 2000, 12345,
                          1200, 80, 12960, 13010, 2, 0, 9, 3)
    return SYNC + payload + bytes([crc8(payload)])


def remote_packet(seq, *, armed=False, target=0, fault=0, version=2):
    flags=59|(64 if armed else 0) # CAL, ACS, NTC, explicit-ARM protocol
    mode=2 if target else 0
    body=struct.pack("<10H4BHHB",seq,seq*5+1,12000 if target else 9920,
                     target,2700 if target else 0,9500,4092,2048,9920,12000,
                     mode,fault,0,4 if target else 0,5080,8048,flags)
    if version==4:
        body=body[:24]+body[26:28]+bytes([flags|128])
        return SYNC_V4+body+bytes([crc8(body)])
    return SYNC_V2+body+bytes([crc8(body)])


class BridgeTest(unittest.TestCase):
    def test_pty_remote_commands_ack_and_disconnect(self):
        import select
        master,slave=pty.openpty()
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)
        fd=open_uart(os.ttyname(slave))
        self.addCleanup(os.close,fd)
        server=listen(0)
        self.addCleanup(server.close)
        stop=threading.Event()
        errors=[]
        def run():
            try:
                serve(fd,server,stop)
            except Exception as exc:
                errors.append(exc)
        worker=threading.Thread(target=run,daemon=True)
        worker.start()
        def finish():
            stop.set()
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])
        self.addCleanup(finish)
        def expect_uart(expected):
            received=b""
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                ready,_,_=select.select([master],[],[],.1)
                if ready:
                    received+=os.read(master,256)
                    if expected in received:
                        return
            self.fail(f"Missing {expected!r}, got {received!r}")
        with socket.create_connection(server.getsockname(),timeout=2) as client:
            with client.makefile("rb") as stream:
                time.sleep(.1)
                os.write(master,remote_packet(1))
                self.assertTrue(json.loads(stream.readline())["remote_capable"])
                client.sendall(b"SET 12")
                client.sendall(b"000\n")
                expect_uart(command_packet(ARM))
                os.write(master,remote_packet(2,armed=True))
                self.assertTrue(json.loads(stream.readline())["remote_armed"])
                expect_uart(command_packet(1))
                client.sendall(b"PING\n")
                os.write(master,remote_packet(3,armed=True,target=12000))
                self.assertEqual(json.loads(stream.readline())["target_mv"],12000)
                client.sendall(b"STOP\n")
                expect_uart(command_packet(STOP))
                os.write(master,remote_packet(4))
                self.assertFalse(json.loads(stream.readline())["remote_armed"])
                client.sendall(b"SET 12000\n")
                expect_uart(command_packet(ARM))
                os.write(master,remote_packet(5,armed=True))
                json.loads(stream.readline())
                expect_uart(command_packet(1))
        expect_uart(command_packet(STOP))

    def test_pty_v4_low_target_ack_and_disconnect(self):
        import select
        master,slave=pty.openpty()
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)
        fd=open_uart(os.ttyname(slave))
        self.addCleanup(os.close,fd)
        server=listen(0)
        self.addCleanup(server.close)
        stop=threading.Event()
        errors=[]
        def run():
            try:
                serve(fd,server,stop)
            except Exception as exc:
                errors.append(exc)
        worker=threading.Thread(target=run,daemon=True)
        worker.start()
        def finish():
            stop.set()
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])
        self.addCleanup(finish)
        def expect_uart(expected):
            received=b""
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                ready,_,_=select.select([master],[],[],.1)
                if ready:
                    received+=os.read(master,256)
                    if expected in received:
                        return
            self.fail(f"Missing {expected!r}, got {received!r}")
        with socket.create_connection(server.getsockname(),timeout=2) as client:
            with client.makefile("rb") as stream:
                time.sleep(.1)
                os.write(master,remote_packet(1,version=4))
                self.assertTrue(json.loads(stream.readline())["remote_capable"])
                client.sendall(b"SET 10")
                client.sendall(b"000\n")
                expect_uart(command_packet(ARM,4))
                os.write(master,remote_packet(2,version=4,armed=True))
                self.assertTrue(json.loads(stream.readline())["remote_armed"])
                expect_uart(command_packet(100,4))
                client.sendall(b"PING\n")
                os.write(master,remote_packet(3,version=4,armed=True,target=10000))
                self.assertEqual(json.loads(stream.readline())["target_mv"],10000)
                client.sendall(b"STOP\n")
                expect_uart(command_packet(STOP,4))
                os.write(master,remote_packet(4,version=4))
                self.assertFalse(json.loads(stream.readline())["remote_armed"])
                client.sendall(b"SET 10000\n")
                expect_uart(command_packet(ARM,4))
                os.write(master,remote_packet(5,version=4,armed=True))
                json.loads(stream.readline())
                expect_uart(command_packet(100,4))
        expect_uart(command_packet(STOP,4))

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


class RxHealthTest(unittest.TestCase):
    def test_silence_bad_frames_and_recovery(self):
        from uart_bridge import RxHealth
        messages=[]
        h=RxHealth(0, messages.append)
        h.poll(2.9,1)
        self.assertEqual(messages,[])
        h.poll(3.0,1)
        self.assertIn("no UART bytes",messages[-1])
        h.received(17)
        h.poll(4,1)
        self.assertEqual(len(messages),1)
        h.poll(6,1)
        self.assertIn("17 UART bytes, no valid frame",messages[-1])
        h.frame(6.1)
        self.assertEqual(messages[-1],"UART valid frames resumed")
        h.frame(6.2)
        self.assertEqual(len(messages),3)
        h.poll(9.3,0)
        self.assertIn("TCP clients=0",messages[-1])
