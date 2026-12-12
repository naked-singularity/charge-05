#!/usr/bin/env python3
"""Decode S72 binary UART from stdin; stdout = JSONL with host timestamps."""
import datetime
import json
import struct
import sys

SYNC = b"\xa5\x5a"
SIZE = 27
MODES = ("IDLE", "ADJUST", "HOLD", "LIMIT", "OVERVOLT", "LOW", "MANUAL")
FAULTS = ("NONE", "OVERVOLT", "LOW", "ADC")
EVENTS = ("TOUCH_SHORT", "TOUCH_LONG", "MODE", "TARGET", "FAULT", "PWM")

def crc8(data):
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return crc

def frames(stream):
    buf = bytearray()
    while True:
        chunk = stream.read1(256) if hasattr(stream, "read1") else stream.read(256)
        if not chunk:
            return
        buf.extend(chunk)
        while True:
            i = buf.find(SYNC)
            if i < 0:
                buf[:] = buf[-1:] if buf.endswith(SYNC[:1]) else b""
                break
            del buf[:i]
            if len(buf) < SIZE:
                break
            if crc8(buf[2:26]) != buf[26]:
                print("UART CRC error; resync", file=sys.stderr)
                del buf[:1]
                continue
            yield bytes(buf[2:26])
            del buf[:SIZE]

def decode(payload):
    seq, tick, mv, target, duty, raw, gate, adj, lo, hi, mode, fault, events, settled = struct.unpack("<10H4B", payload)
    valid = lambda v: None if v == 65535 else v
    v = valid(mv)
    return dict(seq=seq, loop=tick, boot=bool(mode & 128),
                mode=MODES[mode & 127] if (mode & 127) < len(MODES) else "UNKNOWN",
                fault=FAULTS[fault] if fault < len(FAULTS) else "UNKNOWN",
                event=[label for bit, label in enumerate(EVENTS) if events & (1 << bit)],
                out_mv=v, target_mv=target, error_mv=v-target if v is not None and target else None,
                pwm_counts=duty, pwm_pct=round(duty * 100 / 4096, 3),
                effective_pwm_counts=0 if fault else duty,
                adc_sum=valid(raw), gate_mv=valid(gate), adj_mv=valid(adj),
                interval_min_mv=valid(lo), interval_max_mv=valid(hi),
                settled=settled, frozen=bool(fault))

def main():
    previous = None
    for payload in frames(sys.stdin.buffer):
        row = decode(payload)
        seq = row["seq"]
        row["seq_gap"] = None if previous is None else (seq - previous - 1) & 65535
        previous = seq
        row["ts"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        print(json.dumps(row, separators=(",", ":")), flush=True)

if __name__ == "__main__":
    main()
