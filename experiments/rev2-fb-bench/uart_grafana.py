#!/usr/bin/env python3
"""Record S72 JSONL and ship every valid sample to VictoriaMetrics (stdlib)."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import socket
import sys
import threading
import time
import urllib.request

MAX_LINE = 65536
FIELDS = {
    "out_mv": ("out_volts", 0.001),
    "target_mv": ("target_volts", 0.001),
    "error_mv": ("error_millivolts", 1),
    "gate_mv": ("gate_volts", 0.001),
    "adj_mv": ("adj_volts", 0.001),
    "interval_min_mv": ("interval_min_volts", 0.001),
    "interval_max_mv": ("interval_max_volts", 0.001),
    "pwm_pct": ("pwm_percent", 1),
    "pwm_counts": ("pwm_counts", 1),
    "effective_pwm_counts": ("effective_pwm_counts", 1),
    "adc_sum": ("adc_sum", 1),
    "vdd_mv": ("vdd_volts", 0.001),
    "intref_sum": ("intref_sum", 1),
    "adc_calibrated": ("adc_calibrated", 1),
    "settled": ("settled", 1),
    "seq": ("seq", 1),
    "loop": ("loop", 1),
    "seq_gap": ("seq_gap", 1),
    "boot": ("boot", 1),
    "frozen": ("frozen", 1),
}
MODES = ("IDLE", "ADJUST", "HOLD", "LIMIT", "OVERVOLT", "LOW", "MANUAL")
FAULTS = ("NONE", "OVERVOLT", "LOW", "ADC")
EVENTS = ("TOUCH_SHORT", "TOUCH_LONG", "MODE", "TARGET", "FAULT", "PWM")


def metrics(row):
    timestamp = dt.datetime.fromisoformat(row["ts"])
    if timestamp.tzinfo is None:
        raise ValueError("timestamp has no timezone")
    ms = int(timestamp.timestamp() * 1000)
    vals = {}
    for field, (name, scale) in FIELDS.items():
        v = row.get(field) if field in ('vdd_mv','intref_sum','adc_calibrated') else row[field]
        if v is None:
            continue
        if not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(field)
        vals[name] = v * scale
    vals["mode"] = MODES.index(row["mode"]) if row["mode"] in MODES else -1
    vals["fault"] = FAULTS.index(row["fault"]) if row["fault"] in FAULTS else -1
    vals["event_mask"] = sum(1 << i for i, name in enumerate(EVENTS) if name in row["event"])
    for name in EVENTS:
        vals["event_" + name.lower()] = int(name in row["event"])
    return ms, vals


def encode(lines, bench):
    series = {}
    valid = 0
    for line in lines:
        try:
            ms, vals = metrics(json.loads(line))
        except (ValueError, KeyError, TypeError, OverflowError, AttributeError):
            print("Invalid telemetry record; retained in raw log", file=sys.stderr)
            continue
        valid += 1
        for name, value in vals.items():
            item = series.setdefault(name, {"metric": {"__name__": "charge05_" + name,
                                                        "bench": bench},
                                            "values": [], "timestamps": []})
            item["values"].append(value)
            item["timestamps"].append(ms)
    return b"".join((json.dumps(v, separators=(",", ":"))+"\n").encode()
                    for v in series.values()), valid


def send(url, body):
    request = urllib.request.Request(url.rstrip("/") + "/api/v1/import",
                                      data=body, headers={"Content-Type": "application/json"},
                                      method="POST")
    with urllib.request.urlopen(request, timeout=5) as response:
        if not 200 <= response.status < 300:
            raise OSError(f"HTTP {response.status}")


def upload(path, url, bench, done, replay=False):
    """The raw file is the disk spool; retry the same batch until accepted."""
    sent = 0
    with path.open("rb") as src:
        while True:
            batch = []
            while len(batch) < 256:
                pos = src.tell()
                line = src.readline(MAX_LINE+1)
                if not line or not line.endswith(b"\n"):
                    if len(line) > MAX_LINE:
                        raise ValueError("oversized raw line")
                    src.seek(pos)
                    break
                batch.append(line)
            if batch:
                body, count = encode(batch, bench)
                if body:
                    while True:
                        try:
                            send(url, body)
                            break
                        except OSError as exc:
                            print(f"VictoriaMetrics unavailable: {exc}; raw log retained",
                                  file=sys.stderr, flush=True)
                            if replay or done.wait(3):
                                return False
                sent += count
                print(f"Imported {sent} frames", file=sys.stderr, flush=True)
            elif replay or done.is_set():
                return True
            else:
                done.wait(1)


def capture(host, port, raw, done):
    while not done.is_set():
        try:
            with socket.create_connection((host, port), timeout=3) as sock:
                sock.settimeout(1)
                print("TCP connected", file=sys.stderr, flush=True)
                buf = bytearray()
                discard = False
                while not done.is_set():
                    try:
                        chunk = sock.recv(16384)
                    except socket.timeout:
                        continue
                    if not chunk:
                        raise ConnectionError("TCP closed")
                    parts = chunk.split(b"\n")
                    for i, part in enumerate(parts):
                        if not discard:
                            buf.extend(part)
                            if len(buf) > MAX_LINE:
                                print("Oversized record discarded", file=sys.stderr)
                                buf.clear()
                                discard = True
                        if i < len(parts)-1:
                            if not discard:
                                try:
                                    raw.write(bytes(buf)+b"\n")
                                except OSError as exc:
                                    raise RuntimeError(f"Raw log write failed: {exc}") from exc
                            buf.clear()
                            discard = False
        except OSError as exc:
            print(f"TCP disconnected: {exc}; retrying", file=sys.stderr, flush=True)
            done.wait(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vm-url", required=True, help="VictoriaMetrics single-node base URL")
    ap.add_argument("--bench", default="s72", help="stable bench label")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--log", type=Path, help="new raw log path (must not exist)")
    ap.add_argument("--replay", type=Path, help="import existing JSONL without TCP")
    args = ap.parse_args()
    if args.log and args.replay:
        ap.error("--log and --replay are mutually exclusive")
    if args.replay:
        return 0 if upload(args.replay, args.vm_url, args.bench, threading.Event(), True) else 1
    path = args.log or (Path(__file__).resolve().parents[2] / "charge05-data" /
                        ("grafana-s72-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl"))
    path.parent.mkdir(parents=True, exist_ok=True)
    done = threading.Event()
    result = []
    with path.open("xb", buffering=0) as raw:
        print(f"Raw JSONL: {path}", flush=True)

        def worker():
            try:
                result.append(upload(path, args.vm_url, args.bench, done))
            except Exception as exc:
                print(f"Uploader stopped: {exc}; raw file retained", file=sys.stderr)
                result.append(False)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            capture(args.host, args.port, raw, done)
        except KeyboardInterrupt:
            pass
        finally:
            done.set()
            thread.join(8)
    if thread.is_alive() or result != [True]:
        print(f"Import may be incomplete; replay {path} if needed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
