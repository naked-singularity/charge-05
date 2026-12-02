#!/usr/bin/env python3
"""Read-only Charge-05 T1 serial logger, Python 3.8+. No commands sent to MCU."""
import argparse
import csv
import datetime as dt
import json
import logging
import signal
import time
import uuid
from pathlib import Path

MASK = 0xFFFFFFFF
MODE = ('ABSORB', 'RECOVERY', 'PULSE')
FIELDS = ('utc', 'host_monotonic_ns', 'session', 'mcu_ms', 'seq', 'missing',
          'v_raw_x10', 'i_raw_x10', 'v_adc_span', 'i_adc_span', 'voltage_v',
          'sensor_current_a', 'charge_current_a', 'tap_before', 'tap_after',
          'mode', 'flags', 'overcurrent', 'adc_rail', 'limited', 'pulse_up')


def parse_t1(line):
    parts = line.split(',')
    if len(parts) != 11 or parts[0] != 'T1':
        raise ValueError('invalid T1 field count or version')
    if any(not p.isascii() or not p.isdecimal() for p in parts[1:]):
        raise ValueError('non-integer field')
    ms, seq, v, i, before, after, mode, flags, vs, ins = map(int, parts[1:])
    if not (0 <= ms <= MASK and 0 <= seq <= MASK and
            0 <= v <= 10230 and 0 <= i <= 10230 and
            0 <= before <= 99 and 0 <= after <= 99 and
            0 <= mode < len(MODE) and 0 <= flags <= 15 and
            0 <= vs <= 1023 and 0 <= ins <= 1023):
        raise ValueError('field out of range')
    # Exactly the calibration used by the Rev.1 firmware (VCC_OFFSET unused).
    voltage = (v / 10) * (1.1 / 1023) / (15000 / (216000 + 15000))
    current = ((i / 10) * (1.1 / 1023) / (2200 / 12200) - 2.55) / 0.1
    return dict(mcu_ms=ms, seq=seq, v_raw_x10=v, i_raw_x10=i,
                v_adc_span=vs, i_adc_span=ins, voltage_v=round(voltage, 5),
                sensor_current_a=round(current, 5), tap_before=before,
                tap_after=after, mode=MODE[mode], flags=flags,
                overcurrent=int(bool(flags & 1)), adc_rail=int(bool(flags & 2)),
                limited=int(bool(flags & 4)), pulse_up=int(bool(flags & 8)))


class Logger:
    def __init__(self, directory, sign=None):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.sign = sign
        self.day = None
        self.data = self.events = self.writer = None
        self.session = None
        self.last = None

    def rotate(self, stamp):
        day = stamp[:10]
        if day == self.day:
            return
        self.close()
        path = self.directory / ('samples-' + day + '.csv')
        empty = not path.exists() or path.stat().st_size == 0
        self.data = path.open('a', encoding='utf-8', newline='')
        self.writer = csv.DictWriter(self.data, fieldnames=FIELDS)
        if empty:
            self.writer.writeheader()
        self.events = (self.directory / ('events-' + day + '.jsonl')).open('a', encoding='utf-8')
        self.day = day

    def flush(self):
        for f in (self.data, self.events):
            if f:
                f.flush()

    def close(self):
        for f in (self.data, self.events):
            if f:
                f.close()
        self.data = self.events = self.writer = None
        self.day = None

    def event(self, kind, detail, stamp=None):
        stamp = stamp or utc_now()
        self.rotate(stamp)
        self.events.write(json.dumps(dict(utc=stamp, session=self.session,
                                          kind=kind, detail=detail), ensure_ascii=False) + '\n')

    def new_session(self, reason, stamp=None):
        self.session = uuid.uuid4().hex[:12]
        self.last = None
        self.event('session', reason, stamp)

    def line(self, line, stamp=None, host_ns=None):
        stamp = stamp or utc_now()
        host_ns = time.monotonic_ns() if host_ns is None else host_ns
        if line.startswith('Charge-05 Rev.1 maintenance;'):
            self.new_session('MCU boot banner', stamp)
        if not line.startswith('T1,'):
            self.event('mcu', line, stamp)
            return
        try:
            row = parse_t1(line)
        except ValueError as e:
            self.event('invalid_sample', dict(error=str(e), line=line), stamp)
            return
        if self.session is None:
            self.new_session('first sample', stamp)
        missing = ''
        if self.last is not None:
            prev_ms, prev_seq = self.last
            ds = (row['seq'] - prev_seq) & MASK
            dm = (row['mcu_ms'] - prev_ms) & MASK
            if ds == 0 and dm == 0:
                self.event('duplicate', line, stamp)
                return
            if ds == 0 or ds > 0x7FFFFFFF or dm > 0x7FFFFFFF:
                self.new_session('MCU counters restarted or stream discontinuity', stamp)
            else:
                missing = ds - 1
        self.last = (row['mcu_ms'], row['seq'])
        row.update(utc=stamp, host_monotonic_ns=host_ns, session=self.session,
                   missing=missing, charge_current_a='' if self.sign is None else
                   round(self.sign * row['sensor_current_a'], 5))
        self.rotate(stamp)
        self.writer.writerow(row)
        return True


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyS3', help='GPIO UART3 on Orange Pi One; verify device name')
    parser.add_argument('--baud', type=int, default=9600)
    parser.add_argument('--out', default='./charge05-data')
    parser.add_argument('--idle-seconds', type=float, default=10,
                        help='log one telemetry silence event after this interval (0 disables)')
    parser.add_argument('--charge-sign', type=int, choices=(-1, 1), default=None,
                        help='optional: multiplier of ACS712 signed current, after physical verification')
    args = parser.parse_args()
    if not (0 <= args.idle_seconds < float('inf')):
        parser.error('--idle-seconds must be finite and nonnegative')
    try:
        import serial
    except ImportError:
        parser.exit(2, 'Install pyserial (Debian/Armbian: sudo apt install python3-serial)\n')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    stop = False

    def halt(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, halt)
    signal.signal(signal.SIGINT, halt)
    log = Logger(args.out, args.charge_sign)
    retry = 2
    last_flush = time.monotonic()
    try:
        while not stop:
            device = None
            pending = bytearray()
            discarding = False
            try:
                device = serial.Serial(port=None, baudrate=args.baud, timeout=0.5,
                                       exclusive=True, rtscts=False, dsrdtr=False)
                device.dtr = False
                device.rts = False
                device.port = args.port
                device.open()
                log.new_session('serial connected: ' + args.port)
                logging.info('Connected: %s @ %s', args.port, args.baud)
                # PA6/C945 is controlled ONLY by the external flashing tool.
                # No GPIO access, no UART writes, no reset here.
                last_sample = time.monotonic()
                silent = False
                while not stop:
                    chunk = device.read(min(4096, device.in_waiting or 1))
                    if chunk:
                        pending.extend(chunk)
                        while b'\n' in pending:
                            line, _, rest = pending.partition(b'\n')
                            pending = bytearray(rest)
                            if discarding:
                                discarding = False
                                continue
                            if len(line) > 512:
                                log.event('oversize_line', len(line))
                            else:
                                decoded = line.decode('ascii', errors='replace').strip()
                                if decoded:
                                    if log.line(decoded):
                                        if silent:
                                            log.event('telemetry_resumed', round(time.monotonic() - last_sample, 3))
                                            logging.info('Telemetry resumed')
                                        last_sample = time.monotonic()
                                        silent = False
                                        retry = 2
                        if len(pending) > 512:
                            if not discarding:
                                log.event('oversize_fragment', len(pending))
                            pending.clear()
                            discarding = True
                    if args.idle_seconds and not silent and time.monotonic() - last_sample >= args.idle_seconds:
                        silent = True
                        log.event('telemetry_silent', round(time.monotonic() - last_sample, 3))
                        logging.warning('No valid T1 telemetry; UART may still be open')
                    if time.monotonic() - last_flush >= 2:
                        log.flush()
                        last_flush = time.monotonic()
            except serial.SerialException as e:
                log.event('serial_error', str(e))
                logging.warning('Serial unavailable: %s; retry in %ss', e, retry)
            finally:
                if pending:
                    log.event('partial_line', pending.decode('ascii', errors='replace'))
                if device is not None and device.is_open:
                    device.close()
                    log.event('serial_closed', args.port)
                log.flush()
            if not stop:
                deadline = time.monotonic() + retry
                while not stop and time.monotonic() < deadline:
                    time.sleep(0.2)
                retry = min(retry * 2, 60)
    finally:
        log.event('logger_stop', 'normal exit or error')
        log.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
