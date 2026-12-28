"""Opt-in read-only diagnostic feed; UART2 and ADS1015 are independent sources.

Run on Axon only after approved wiring/overlay validation. SSH forward port 8766.
Never opens UART3 or sends control commands to Charge-05.
"""
import argparse
import json
import queue
import selectors
import socket
import threading
import time

from .independent_diag_device import DiagnosticUART
from .independent_diag_wire import Cycle
from .independent_ads1015 import ADS1015


def ads_reader(outbox, stop):
    """Acquire ADS channels independently of UART; rate is measured, not assumed."""
    try:
        with ADS1015() as ads:
            channel = 0
            while not stop.is_set():
                stamp, code, volts = ads.sample(channel)
                row = {'source': 'ads1015', 'channel': channel,
                       'host_monotonic_ns': stamp, 'code': code, 'volts': volts}
                try:
                    outbox.put_nowait(row)
                except queue.Full:
                    # Never block ADC thread; dropped ADS samples are reported.
                    try:
                        outbox.put_nowait({'source': 'ads1015_loss', 'host_monotonic_ns': stamp})
                    except queue.Full:
                        pass
                channel = (channel + 1) % 4
    except (OSError, TimeoutError, ValueError) as exc:
        try:
            outbox.put_nowait({'source': 'ads1015_error', 'message': str(exc)})
        except queue.Full:
            pass


def serve(port=8766, with_ads=False):
    selector = selectors.DefaultSelector()
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', port))
    server.listen(4)
    server.setblocking(False)
    selector.register(server, selectors.EVENT_READ)
    clients = set()
    ads_queue = queue.Queue(maxsize=4096)
    stop = threading.Event()
    worker = None
    try:
        with DiagnosticUART() as uart:
            if with_ads:
                worker = threading.Thread(target=ads_reader, args=(ads_queue, stop), daemon=True)
                worker.start()
            while True:
                for key, _ in selector.select(timeout=0):
                    if key.fileobj is server:
                        conn, _ = server.accept()
                        conn.setblocking(False)
                        clients.add(conn)
                rows = []
                for frame in uart.read(0.001):
                    if isinstance(frame, Cycle):
                        rows.append({'source': 'attiny404_cycle', 'sequence': frame.sequence,
                                     'tick': frame.tick, 'dropped': frame.dropped,
                                     'samples': frame.samples})
                    else:
                        rows.append({'source': 'attiny404', 'channel': frame.channel,
                                     'sequence': frame.sequence, 'tick': frame.tick,
                                     'period': frame.period, 'samples': frame.samples})
                for _ in range(128):
                    try:
                        rows.append(ads_queue.get_nowait())
                    except queue.Empty:
                        break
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
        stop.set()
        if worker:
            worker.join(timeout=0.1)
        for conn in clients:
            conn.close()
        selector.close()
        server.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--ads1015', action='store_true')
    args = parser.parse_args()
    serve(args.port, args.ads1015)


if __name__ == '__main__':
    main()
