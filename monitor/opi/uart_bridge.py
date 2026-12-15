#!/usr/bin/env python3
"""Linux UART to localhost TCP JSONL + bounded commands; use SSH forwarding."""
import argparse
import fcntl
import os
import selectors
import socket
import sys
import signal
import termios
import tty
import json
import time

from uart_decode import FrameParser, RecordEncoder
from uart_remote import Remote
from charge_profile import ProfileConfig
from load_fixture import Fixture
from battery_receipt_feedback import Envelope

HOST = "127.0.0.1"
PORT = 8765
MAX_CLIENTS = 8


class RxHealth:
    """Report UART silence separately from bytes without valid CRC frames."""
    def __init__(self, now, emit):
        self.emit = emit
        self.last_frame = self.last_report = now
        self.bytes = 0
        self.warned = False

    def received(self, count):
        self.bytes += count

    def frame(self, now):
        if self.warned:
            self.emit('UART valid frames resumed')
        self.last_frame = self.last_report = now
        self.bytes = 0
        self.warned = False

    def poll(self, now, clients):
        if now-self.last_frame < 3 or now-self.last_report < 3:
            return
        detail = (f'{self.bytes} UART bytes, no valid frame' if self.bytes
                  else 'no UART bytes in diagnostic interval')
        self.emit(f'UART stalled {now-self.last_frame:.1f}s: {detail}; TCP clients={clients}')
        self.bytes = 0
        self.last_report = now
        self.warned = True


def open_uart(device):
    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd, termios.TIOCEXCL)
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~(termios.IXON | termios.IXOFF | termios.IXANY)
        attrs[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB |
                      getattr(termios, "CRTSCTS", 0))
        attrs[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
        attrs[4] = attrs[5] = termios.B9600
        attrs[6][termios.VMIN] = 1
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        return fd
    except BaseException:
        os.close(fd)
        raise


def listen(port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, port))
        server.listen(MAX_CLIENTS)
        server.setblocking(False)
        return server
    except BaseException:
        server.close()
        raise


def serve(fd, server, stop=None, profile_config=None, fixture=None, feedback_config=None):
    parser, encoder = FrameParser(), RecordEncoder()
    clients = set()
    buffers = {}
    def transmit(packet):
        try:
            return os.write(fd, packet)==len(packet)
        except OSError:
            return False # no renewal on the MCU if the link is gone
    remote = Remote(transmit, profile_config, fixture, feedback_config)
    rx_health = RxHealth(time.monotonic(), lambda msg: print(msg, file=sys.stderr, flush=True))
    with selectors.DefaultSelector() as sel:
        sel.register(fd, selectors.EVENT_READ, "uart")
        sel.register(server, selectors.EVENT_READ, "listen")

        def drop(conn):
            sel.unregister(conn)
            clients.discard(conn)
            buffers.pop(conn, None)
            remote.disconnect(conn, time.monotonic())
            conn.close()

        try:
            while stop is None or not stop.is_set():
                for key, _ in sel.select(timeout=0.2):
                    if key.data == "listen":
                        try:
                            conn, _ = server.accept()
                        except BlockingIOError:
                            continue
                        if len(clients) >= MAX_CLIENTS:
                            conn.close()
                            continue
                        conn.setblocking(False)
                        clients.add(conn)
                        buffers[conn] = bytearray()
                        sel.register(conn, selectors.EVENT_READ, "client")
                    elif key.data == "uart":
                        try:
                            chunk = os.read(fd, 4096)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            raise OSError("UART disconnected")
                        rx_health.received(len(chunk))
                        for payload in parser.feed(chunk):
                            rx_health.frame(time.monotonic())
                            row = remote.observe(json.loads(encoder.encode(payload)), time.monotonic())
                            line = (json.dumps(row, separators=(",", ":")) + "\n").encode("ascii")
                            for conn in tuple(clients):
                                try:
                                    conn.sendall(line)
                                except OSError:
                                    # Do not let slow clients block UART reading.
                                    drop(conn)
                    else:
                        conn = key.fileobj
                        if conn not in clients:
                            continue
                        try:
                            data = conn.recv(4096)
                        except BlockingIOError:
                            continue
                        except OSError:
                            drop(conn)
                            continue
                        if not data:
                            drop(conn)
                            continue
                        buf = buffers[conn]
                        buf.extend(data)
                        if len(buf) > 256:
                            drop(conn)
                            continue
                        while b"\n" in buf:
                            line, _, rest = buf.partition(b"\n")
                            buf[:] = rest
                            remote.command(conn, bytes(line), time.monotonic())
                now = time.monotonic()
                remote.poll(now)
                rx_health.poll(now, len(clients))
        finally:
            remote.fixture_off()
            for conn in tuple(clients):
                drop(conn)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--device", default="/dev/ttyS3")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--profile-config", default=os.environ.get("CHARGE05_PROFILE_CONFIG"),
                    help="local JSON bench profile; no auto-start")
    ap.add_argument('--fixture-chip', default=os.environ.get('CHARGE05_FIXTURE_CHIP'),
                    help='explicit H3 GPIO device; absent means disabled')
    ap.add_argument('--fixture-pwm', action='store_true', default=os.environ.get('CHARGE05_FIXTURE_PWM')=='1')
    ap.add_argument('--feedback-config', default=os.environ.get('CHARGE05_FEEDBACK_CONFIG'),
                    help='explicit local passive feedback envelope; absent means disabled')
    args = ap.parse_args()
    if args.fixture_pwm and (not args.fixture_chip or os.path.realpath(args.device)!='/dev/ttyS3'):
        ap.error('PWM0 requires configured GPIO and migrated UART3 /dev/ttyS3')
    try:
        profile_config = ProfileConfig.from_json(args.profile_config) if args.profile_config else None
        feedback_config = Envelope.from_json(args.feedback_config) if args.feedback_config else None
        if feedback_config is not None and not args.fixture_pwm:
            raise ValueError('passive feedback requires hardware PWM')
    except (OSError, ValueError, TypeError) as exc:
        ap.error(f"invalid bench config: {exc}")
    fixture = None
    if args.fixture_chip:
        try:
            fixture = Fixture.open(args.fixture_chip, args.fixture_pwm)
            print(f'GPIO fixture enabled on {args.fixture_chip}; both channels commanded OFF', file=sys.stderr, flush=True)
        except (ImportError, OSError, ValueError, RuntimeError) as exc:
            ap.error(f'fixture GPIO unavailable: {exc}')
    def terminate(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, terminate)
    fd = None
    try:
        fd = open_uart(args.device)
        with listen(args.port) as server:
            print(f"{args.device}: 9600 8N1 -> {HOST}:{args.port} JSONL",
                  file=sys.stderr, flush=True)
            serve(fd, server, profile_config=profile_config, fixture=fixture, feedback_config=feedback_config)
    except KeyboardInterrupt:
        pass
    finally:
        if fixture is not None:
            fixture.close()
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    main()
