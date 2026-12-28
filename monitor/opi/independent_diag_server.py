"""Opt-in loopback-only diagnostic JSONL feed; separate from UART3 bridge.

Run on Axon only after approved wiring/overlay validation. SSH forward port 8766.
"""
import argparse
import json
import selectors
import socket
import time

from .independent_diag_device import DiagnosticUART
from .independent_diag_wire import Cycle
from .independent_ads1015 import ADS1015


def serve(port=8766, with_ads=False):
    selector = selectors.DefaultSelector()
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', port))
    server.listen(4)
    server.setblocking(False)
    selector.register(server, selectors.EVENT_READ)
    clients = set()
    with DiagnosticUART() as uart:
        ads = ADS1015().open() if with_ads else None
        try:
            next_ads = time.monotonic()
            channel = 0
            while True:
                for key, _ in selector.select(timeout=0):
                    if key.fileobj is server:
                        conn, _ = server.accept()
                        conn.setblocking(False)
                        clients.add(conn)
                rows = []
                for frame in uart.read(0.0002 if ads else 0.005):
                    if isinstance(frame, Cycle):
                        rows.append({'source': 'attiny404_cycle', 'sequence': frame.sequence,
                                     'tick': frame.tick, 'dropped': frame.dropped,
                                     'samples': frame.samples})
                    else:
                        rows.append({'source': 'attiny404', 'channel': frame.channel,
                                     'sequence': frame.sequence, 'tick': frame.tick,
                                     'period': frame.period, 'samples': frame.samples})
                if ads and time.monotonic() >= next_ads:
                    stamp, code, volts = ads.sample(channel)
                    rows.append({'source': 'ads1015', 'channel': channel,
                                 'host_monotonic_ns': stamp, 'code': code, 'volts': volts})
                    channel = (channel + 1) % 4
                    next_ads = time.monotonic() + 0.005
                for row in rows:
                    payload = (json.dumps(row, separators=(',', ':')) + '\n').encode()
                    for conn in tuple(clients):
                        try:
                            if conn.send(payload) != len(payload):
                                clients.remove(conn)
                                conn.close()
                        except (BlockingIOError, BrokenPipeError, ConnectionResetError, OSError):
                            clients.remove(conn)
                            conn.close()
        finally:
            if ads:
                ads.close()
            for conn in clients:
                conn.close()
            server.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--ads1015', action='store_true')
    args = parser.parse_args()
    serve(args.port, args.ads1015)


if __name__ == '__main__':
    main()
