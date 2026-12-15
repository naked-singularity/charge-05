#!/usr/bin/env python3
"""Decode S72 binary UART from stdin; stdout = JSONL with host timestamps."""
import datetime
import json
import math
import struct
import sys

SYNC = b"\xa5\x5a"
SIZE = 27
SYNC_V2 = b"\xa5\x5b"
SIZE_V2 = 32
SYNC_V3 = b"\xa5\x5c"
SIZE_V3 = 30
SYNC_V4 = b"\xa5\x5d"
SIZE_V4 = SIZE_V3
SYNC_V5 = b"\xa5\x5e"
SIZE_V5 = 42
SYNC_V6 = b"\xa5\x5f"
RAW_COUNT = 40
SIZE_V6 = 30 + 3 * RAW_COUNT
SYNC_V7 = b"\xa5\x60"
SIZE_V7 = SIZE_V6 + 1
SYNC_MEAN = b"\xa5\x61"
SIZE_MEAN = SIZE_V4 + 4
# Matches the active s72-uart build; new INTREF calibration requires decoder update.
INTREF_MV_V3 = 2498
MODES = ("IDLE", "ADJUST", "HOLD", "LIMIT", "OVERVOLT", "LOW", "MANUAL", "CC/CP", "CC", "CP")
FAULTS = ("NONE", "OVERVOLT", "LOW", "ADC", "REVERSE")
EVENTS = ("TOUCH_SHORT", "TOUCH_LONG", "MODE", "TARGET", "FAULT", "PWM", "TEST_START", "TEST_END")

# S72 bench ACS712-20A on PB0, pin 9, measured 2026-12-13.
# Specific to the installed sensor; requalify if it is replaced.
# See docs/measurements/2026-12-13-s72-acs712-calibration.md.
ACS_ZERO_SUM = 2048
ACS_COUNTS_PER_AMP = 83.75
ACS_CALIBRATION_ID = "s72-acs712-20261213"

def crc8(data):
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return crc

class FrameParser:
    """Incremental CRC-checked framing shared by CLI and TCP bridge."""
    def __init__(self):
        self.buf = bytearray()

    def feed(self, chunk):
        buf = self.buf
        buf.extend(chunk)
        while True:
            i = buf.find(b"\xa5")
            if i < 0:
                buf.clear()
                return
            del buf[:i]
            if len(buf) < 2:
                return
            size = {0x5a: SIZE, 0x5b: SIZE_V2, 0x5c: SIZE_V3, 0x5d: SIZE_V4, 0x5e: SIZE_V5, 0x5f: SIZE_V6, 0x60: SIZE_V7, 0x61: SIZE_MEAN}.get(buf[1])
            if size is None:
                del buf[:1]
                continue
            if len(buf) < size:
                return
            if (crc8(buf[2:size-1]) != buf[size-1] or
                    (buf[1] in (0x5c, 0x5d) and bool(buf[size-2] & 128) != (buf[1] == 0x5d)) or
                    (buf[1] in (0x5e, 0x5f, 0x60) and buf[28] != 137) or
                    (buf[1] == 0x61 and not buf[28] & 128)):
                print("UART CRC error; resync", file=sys.stderr)
                del buf[:1]
                continue
            payload = bytes(buf[2:size-1])
            del buf[:size]
            yield payload


def frames(stream):
    parser = FrameParser()
    while True:
        chunk = stream.read1(256) if hasattr(stream, "read1") else stream.read(256)
        if not chunk:
            return
        yield from parser.feed(chunk)

def ntc_estimate(raw):
    # 10k fixed to VDD, 10k NTC to RET; TTC05103 nominal B4050, uncalibrated.
    if raw is None or not 0 < raw < 4092:
        return None, None
    resistance = 10000 * raw / (4092 - raw)
    inv_t = 1 / 298.15 + math.log(resistance / 10000) / 4050
    if inv_t <= 0:
        return round(resistance), None
    temp = 1 / inv_t - 273.15
    return round(resistance), round(temp * 1000) if -40 <= temp <= 125 else None

def decode(payload):
    if len(payload) == SIZE_MEAN - 3:
        row = decode(payload[:SIZE_V4 - 3])
        mean, peak = struct.unpack("<HH", payload[SIZE_V4 - 3:])
        valid = (not row["boot"] and row["fault"] == "NONE" and row["adc_calibrated"]
                 and row["current_ma"] is not None
                 and 0 < mean < 4092 and 0 < peak < 1023 and mean <= 4*peak)
        convert = lambda v: round((v-ACS_ZERO_SUM)*1000/ACS_COUNTS_PER_AMP)
        ma = convert(mean) if valid else None
        row.update(current_acquisition="mean128-10ms-v1", current_mean_valid=bool(valid),
                   current_mean_adc_sum=mean if valid else None,
                   current_mean_ma=ma, current_peak_adc=peak if valid else None,
                   current_peak_ma=convert(4*peak) if valid else None,
                   current_mean_window_us=9997 if valid else None,
                   current_mean_samples=128 if valid else None,
                   power_mean_mw=round(row["out_mv"]*ma/1000) if valid and row["out_mv"] is not None else None)
        return row
    if len(payload) in (SIZE_V6 - 3, SIZE_V7 - 3):
        row = decode(payload[:SIZE_V4 - 3])
        sweep = len(payload) == SIZE_V7 - 3
        mode = payload[-1] if sweep else 0
        pairs = list(struct.iter_unpack("<HB", payload[SIZE_V4 - 3:-1] if sweep else payload[SIZE_V4 - 3:]))
        unit = 2 if sweep else 1
        step = 300 if mode == 1 else 60
        codes = [v for v, dt in pairs]
        times = []
        elapsed = 0
        for v, dt in pairs:
            elapsed += dt * unit
            times.append(elapsed)
        # Keep every raw value including first post-MUX reading and faults.
        # Only statistics exclude the first settling conversion.
        a = codes[1:]
        span = times[-1] - times[1]
        valid = (not row["boot"] and row["fault"] == "NONE" and row["adc_calibrated"]
                 and not row["target_mv"] and not row["pwm_counts"]
                 and 0 <= codes[0] <= 1023 and all(0 < v < 1023 for v in a)
                 and all(0 < dt <= 255 for v, dt in pairs)
                 and mode in (0, 1)
                 and (all(250 <= dt * unit <= 350 for v, dt in pairs[1:])
                      and 11000 <= span <= 12000 if mode == 1 else
                      all(40 <= dt * unit <= 120 for v, dt in pairs[1:])
                      and 2000 <= span <= 3000))
        convert = lambda adc: round((4 * adc - ACS_ZERO_SUM) * 1000 / ACS_COUNTS_PER_AMP)
        short = sum(a[:4])
        ma = convert(short/4) if valid else None
        row.update(wire_version=7 if sweep else 6, adc_diagnostic=True, adc_diag_valid=bool(valid),
                   remote_capable=False, remote_armed=False, profile_capable=False,
                   limiting_capable=False, profile_external=False, charge_state=None,
                   current_adc_sum=short if valid else None, current_ma=ma,
                   power_mw=round(row["out_mv"]*ma/1000) if valid and row["out_mv"] is not None else None,
                   adc_raw_codes=codes, adc_raw_time_us=times, adc_raw_first_settling=True,
                   adc_diag_sum=sum(a) if valid else None,
                   adc_diag_count=len(a) if valid else None,
                   adc_diag_min=min(a) if valid else None,
                   adc_diag_max=max(a) if valid else None,
                   adc_diag_window_us=span if valid else None,
                   adc_diag_mean_ma=convert(sum(a)/len(a)) if valid else None,
                   adc_diag_min_ma=convert(min(a)) if valid else None,
                   adc_diag_max_ma=convert(max(a)) if valid else None)
        if sweep:
            row.update(adc_raw_step_us=step if mode in (0, 1) else None,
                       adc_raw_timing_unit_us=unit)
        return row
    if len(payload) == SIZE_V5 - 3:
        # Explicit passive-only diagnostic wire version. Legacy v4 unchanged.
        row = decode(payload[:SIZE_V4 - 3])
        total, count, lo, hi, elapsed = struct.unpack("<I4H", payload[SIZE_V4 - 3:])
        valid = (not row["boot"] and row["fault"] == "NONE"
                 and row["current_ma"] is not None and row["adc_calibrated"]
                 and not row["target_mv"] and not row["pwm_counts"]
                 and 2 <= count <= 512 and 0 < lo <= hi < 1023
                 and lo * count <= total <= hi * count
                 and 10000 <= elapsed <= 11000)
        convert = lambda adc: round((4 * adc - ACS_ZERO_SUM) * 1000 / ACS_COUNTS_PER_AMP)
        row.update(wire_version=5, adc_diagnostic=True, adc_diag_valid=bool(valid),
                   remote_capable=False, remote_armed=False, profile_capable=False,
                   limiting_capable=False, profile_external=False, charge_state=None,
                   adc_diag_sum=total if valid else None,
                   adc_diag_count=count if valid else None,
                   adc_diag_min=lo if valid else None,
                   adc_diag_max=hi if valid else None,
                   adc_diag_window_us=elapsed if valid else None,
                   adc_diag_mean_ma=convert(total/count) if valid else None,
                   adc_diag_min_ma=convert(lo) if valid else None,
                   adc_diag_max_ma=convert(hi) if valid else None)
        return row
    v3 = len(payload) == SIZE_V3 - 3
    v4 = v3 and bool(payload[-1] & 128)
    if v3:
        ref, flags = struct.unpack("<HB", payload[24:])
        vdd = (INTREF_MV_V3 * 16368 + ref // 2) // ref if 0 < ref < 16368 else 65535
        if not 4500 <= vdd <= 5500:
            vdd = 65535
        payload = payload[:24] + struct.pack("<HHB", vdd, ref, flags & 127)
    seq, tick, mv, target, duty, raw, gate, adj, lo, hi, mode, fault, events, settled = struct.unpack("<10H4B", payload[:24])
    valid = lambda v: None if v == 65535 else v
    v = valid(mv)
    vdd, ref, calibrated = struct.unpack("<HHB", payload[24:]) if len(payload)==29 else (65535,65535,None)
    # v2 extension bit3 changes only the former ADJ word's meaning.
    # Ratiometric ACS712: four 10-bit ADCs, calibrated for the bench sensor.
    # Diagnostic only; not MCU feedback or protection.
    acs = calibrated is not None and bool(calibrated & 8)
    current_sum = valid(adj) if acs else None
    current_ma = (round((current_sum - ACS_ZERO_SUM) * 1000 / ACS_COUNTS_PER_AMP)
                  if current_sum is not None and 0 < current_sum < 4092
                  and not fault and not mode & 128 else None)
    power_mw = round(v * current_ma / 1000) if v is not None and current_ma is not None else None
    ntc = calibrated is not None and bool(calibrated & 16)
    ntc_sum = valid(gate) if ntc else None
    ntc_ohm, temp_mc = ntc_estimate(ntc_sum) if not fault and not mode & 128 else (None, None)
    integrated = bool(v4 and settled & 128)
    external = bool(v4 and settled & 0xf0 == 0xd0)
    profile = (settled >> 4) & 7 if integrated else 0
    return dict(limiting_capable=integrated, profile_capable=integrated,
                profile_external=external,
                charge_state=("OFF" if external else
                    ("OFF", "BULK", "ABSORPTION", "FLOAT", "INHIBIT")[profile]
                    if profile <= 4 and integrated else None),
                charge_timeout=bool(integrated and not external and settled & 8),
                wire_version=4 if v4 else 3 if v3 else 2 if calibrated is not None else 1, ntc_present=ntc, ntc_adc_sum=ntc_sum, ntc_ohm=ntc_ohm, temp_mc=temp_mc,
                current_adc_sum=current_sum, current_ma=current_ma,
                power_mw=power_mw, current_calibrated=True if acs else None,
                current_calibration_id=ACS_CALIBRATION_ID if acs else None,
                vdd_mv=valid(vdd), intref_sum=valid(ref),
                adc_calibrated=None if calibrated is None else bool(calibrated & 1),
                remote_capable=bool(calibrated is not None and calibrated & 32 and calibrated & 2 and not calibrated & 128),
                remote_rx_error=bool(calibrated is not None and calibrated & 32 and calibrated & 2 and calibrated & 4 and not calibrated & 128),
                remote_armed=bool(calibrated is not None and calibrated & 64 and calibrated & 32 and calibrated & 2 and not calibrated & 128),
                test_state=("READY", "RUNNING", "DONE", "FAILED")[(calibrated >> 1) & 3]
                    if calibrated is not None and calibrated & 128 else None,
                seq=seq, loop=tick, boot=bool(mode & 128),
                mode=MODES[mode & 127] if (mode & 127) < len(MODES) else "UNKNOWN",
                fault=FAULTS[fault] if fault < len(FAULTS) else "UNKNOWN",
                event=[label for bit, label in enumerate(EVENTS) if events & (1 << bit)],
                out_mv=v, target_mv=target, error_mv=v-target if v is not None and target else None,
                pwm_counts=duty, pwm_pct=round(duty * 100 / 4096, 3),
                effective_pwm_counts=0 if fault else duty,
                adc_sum=valid(raw), gate_mv=None if ntc else valid(gate), adj_mv=None if acs else valid(adj),
                interval_min_mv=valid(lo), interval_max_mv=valid(hi),
                settled=settled & 7 if integrated else settled, frozen=bool(fault))

class RecordEncoder:
    def __init__(self):
        self.previous = None
        self.previous_v3 = None

    def encode(self, payload):
        row = decode(payload)
        seq = row["seq"]
        row["seq_gap"] = None if self.previous is None else (seq - self.previous - 1) & 65535
        self.previous = seq
        if row["wire_version"] >= 3:
            prev = self.previous_v3
            if prev is not None and prev["wire_version"] == row["wire_version"] and row["seq_gap"] == 0 and not row["boot"] and not prev["boot"]:
                for field, label in (("target_mv", "TARGET"), ("pwm_counts", "PWM"), ("charge_state", "CHARGE_STATE")):
                    if row[field] != prev[field]:
                        row["event"].append(label)
            self.previous_v3 = row
        else:
            self.previous_v3 = None
        row["ts"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return json.dumps(row, separators=(",", ":"))


def main():
    encoder = RecordEncoder()
    for payload in frames(sys.stdin.buffer):
        print(encoder.encode(payload), flush=True)


if __name__ == "__main__":
    main()
