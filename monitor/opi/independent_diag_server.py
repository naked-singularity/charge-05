"""Opt-in reticul read-only diagnostic feed; UART2 and ADS1015 are independent sources.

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
from collections import deque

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


def serve(port=8766, with_ads=False, stop_event=None):
    selector = selectors.DefaultSelector()
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', port))
    server.listen(4)
    server.setblocking(False)
    selector.register(server, selectors.EVENT_READ)
    clients = {}  # socket -> bounded pending bytes; partial writes cannot truncate JSONL
    max_pending = 512 * 1024
    ads_queue = queue.Queue(maxsize=4096)
    stop = stop_event if stop_event is not None else threading.Event()
    worker = None
    try:
        with DiagnosticUART() as uart:
            if with_ads:
                worker = threading.Thread(target=ads_reader, args=(ads_queue, stop), daemon=True)
                worker.start()
            while not stop.is_set():
                for key, _ in selector.select(timeout=0):
                    if key.fileobj is server:
                        conn, _ = server.accept()
                        conn.setblocking(False)
                        clients[conn] = bytearray()
                        selector.register(conn, selectors.EVENT_READ)
                rows = []
                frames = uart.read(0.001)
                receive_ns = time.monotonic_ns()  # host receive batch, NOT ADC aperture
                for frame in frames:
                    if isinstance(frame, Cycle):
                        rows.append({'source': 'attiny404_cycle', 'host_receive_ns': receive_ns,
                                     'sequence': frame.sequence,
                                     'tick': frame.tick, 'dropped': frame.dropped,
                                     'samples': frame.samples})
                    else:
                        rows.append({'source': 'attiny404', 'host_receive_ns': receive_ns,
                                     'channel': frame.channel,
                                     'sequence': frame.sequence, 'tick': frame.tick,
                                     'period': frame.period, 'samples': frame.samples})
                for _ in range(128):
                    try:
                        rows.append(ads_queue.get_nowait())
                    except queue.Empty:
                        break
                for row in rows:
                    payload = (json.dumps(row, separators=(',', ':')) + '\n').encode()
                    for conn, pending in tuple(clients.items()):
                        if len(pending) + len(payload) > max_pending:
                            selector.unregister(conn)
                            del clients[conn]
                            conn.close()
                            continue
                        pending.extend(payload)
                        selector.modify(conn, selectors.EVENT_READ | selectors.EVENT_WRITE)
                for key, mask in selector.select(timeout=0):
                    if key.fileobj is server:
                        continue
                    conn = key.fileobj
                    if conn not in clients:
                        continue
                    try:
                        if mask & selectors.EVENT_READ:
                            if not conn.recv(1, socket.MSG_PEEK):
                                raise ConnectionResetError('client closed')
                        if mask & selectors.EVENT_WRITE:
                            pending = clients[conn]
                            if pending:
                                count = conn.send(pending)
                                del pending[:count]
                            if not pending:
                                selector.modify(conn, selectors.EVENT_READ)
                    except (BlockingIOError, InterruptedError):
                        pass
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        selector.unregister(conn)
                        del clients[conn]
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
