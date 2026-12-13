#!/usr/bin/env python3
"""Charge-05 read-only FB bench terminal dashboard. Python stdlib only."""
import argparse
from collections import deque
import curses
import datetime as dt
import json
import math
from pathlib import Path
import socket
import time

WINDOW = 5.0
STALE = 2.0
MAX_LINE = 65536
NUMERIC = ("out_mv", "target_mv", "error_mv", "pwm_counts", "pwm_pct",
           "effective_pwm_counts", "adc_sum", "gate_mv", "adj_mv",
           "interval_min_mv", "interval_max_mv", "settled", "seq", "loop", "seq_gap")
MODES = ("IDLE", "ADJUST", "HOLD", "LIMIT", "OVERVOLT", "LOW", "MANUAL", "UNKNOWN")
FAULTS = ("NONE", "OVERVOLT", "LOW", "ADC", "UNKNOWN")


def clean(value):
    return "".join(c if 32 <= ord(c) < 127 else "?" for c in str(value))[:160]


def voltage(value):
    return "--" if value is None else f"{value / 1000:.3f} V"


def number(value):
    return "--" if value is None else str(value)


def signed(value):
    return "--" if value is None else f"{value:+d} mV"


def validate(line):
    row = json.loads(line)
    if not isinstance(row, dict):
        raise ValueError("expected object")
    for key in NUMERIC:
        value = row[key]
        if value is None:
            continue
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(key)
        if key != "pwm_pct" and type(value) is not int:
            raise ValueError(key)
    for key in ("vdd_mv", "intref_sum"):
        if row.get(key) is not None and type(row[key]) is not int:
            raise ValueError(key)
    if row.get("adc_calibrated") is not None and type(row["adc_calibrated"]) is not bool:
        raise ValueError("adc_calibrated")
    if row.get("test_state") not in (None, "READY", "RUNNING", "DONE", "FAILED"):
        raise ValueError("test_state")
    if row["mode"] not in MODES or row["fault"] not in FAULTS:
        raise ValueError("mode/fault")
    if not isinstance(row["event"], list) or not all(isinstance(x, str) for x in row["event"]):
        raise ValueError("event")
    if type(row["boot"]) is not bool or type(row["frozen"]) is not bool:
        raise ValueError("flags")
    for key in ("seq", "loop", "pwm_counts", "pwm_pct", "target_mv", "settled"):
        if row[key] is None:
            raise ValueError(key)
    stamp = dt.datetime.fromisoformat(row["ts"])
    if stamp.utcoffset() is None:
        raise ValueError("timestamp must include timezone")
    return row


class Lines:
    """TCP chunk boundaries do not correspond to JSONL record boundaries."""
    def __init__(self):
        self.buf = bytearray()
        self.discarding = False

    def feed(self, chunk):
        parts = chunk.split(b"\n")
        for i, part in enumerate(parts):
            if not self.discarding:
                self.buf.extend(part)
                if len(self.buf) > MAX_LINE:
                    self.buf.clear()
                    self.discarding = True
            if i < len(parts) - 1:
                if self.discarding:
                    yield None
                else:
                    yield bytes(self.buf) + b"\n"
                self.buf.clear()
                self.discarding = False


class HoldTiming:
    """Time observed controller transitions using source timestamps, not UI time.

    UART events may be coalesced; timestamps describe received frames, not the
    exact MCU instruction time. Never invent a start after missing telemetry.
    """
    def __init__(self, log, output=None):
        self.log = log
        self.output = output
        self.previous = None
        self.active = None
        self.primary = None
        self.rehold = None
        self.unknown = False

    def finish(self, stamp, status):
        if self.active is None:
            return
        start, target, reason = self.active
        duration = (stamp - start).total_seconds() if stamp is not None else None
        if status == "hold" and (duration is None or duration <= 0):
            status = "ambiguous"
        if status != "hold":
            duration = None
        result = dict(start_ts=start.isoformat(),
                      end_ts=stamp.isoformat() if stamp is not None else None,
                      target_mv=target, reason=reason, status=status,
                      duration_s=duration)
        if self.output is not None:
            self.output.write((json.dumps(result, separators=(",", ":")) + "\n").encode("ascii"))
        label = "REHOLD" if reason == "reacquire" else "TO HOLD"
        if duration is not None:
            if reason == "reacquire":
                self.rehold = duration
            else:
                self.primary = duration
            self.log(f"{label} {duration:.3f}s | SET={voltage(target)}", "event")
        else:
            self.log(f"{label} incomplete ({status}) | SET={voltage(target)}", "warn")
            if reason != "reacquire":
                self.unknown = True
        self.active = None

    def interrupt(self, reason):
        self.finish(None, reason)
        if reason != "monitor exited":
            self.primary = self.rehold = None
            self.unknown = bool(self.previous and self.previous["target_mv"])
        self.previous = None

    def observe(self, row):
        stamp = dt.datetime.fromisoformat(row["ts"])
        old = self.previous
        self.previous = row
        gap = bool(row["seq_gap"])
        if old is not None:
            elapsed = (stamp - dt.datetime.fromisoformat(old["ts"])).total_seconds()
            gap |= ((row["seq"] - old["seq"]) & 65535) != 1
            gap |= not 0 < ((row["loop"] - old["loop"]) & 65535) < 32768
            gap |= elapsed < 0 or elapsed >= STALE
        if gap:
            self.finish(stamp, "telemetry gap/reset/clock")
            # Even a completed result belongs to an uncertain controller epoch.
            self.primary = self.rehold = None
            self.unknown = bool(row["target_mv"])
            return
        if row["boot"] or row["fault"] != "NONE" or row["frozen"] or not row["target_mv"]:
            if row["boot"]:
                reason = "boot"
            elif row["fault"] != "NONE" or row["frozen"]:
                reason = "fault"
            else:
                reason = "reset/idle"
            self.finish(stamp, reason)
            self.primary = self.rehold = None
            self.unknown = False
            return
        event = row["event"]
        changed = old is not None and old["target_mv"] != row["target_mv"]
        # The first frame may be a genuine accepted button event. A plain
        # first ADJUST/HOLD sample is not evidence of when adjustment began.
        explicit_start = old is None and "TARGET" in event and ("TOUCH_SHORT" in event or "TEST_START" in event)
        if changed or explicit_start:
            self.finish(stamp, "superseded")
            self.primary = self.rehold = None
            self.unknown = False
            self.active = (stamp, row["target_mv"],
                           "button" if "TOUCH_SHORT" in event else "start")
        elif old is None:
            self.unknown = True
        elif (old["mode"] == "HOLD" and row["mode"] in ("ADJUST", "LIMIT")
              and self.active is None):
            self.rehold = None
            self.active = (stamp, row["target_mv"], "reacquire")
        if row["mode"] == "HOLD" and self.active is not None:
            self.finish(stamp, "hold")

    def display(self):
        text = "TO HOLD: " + (f"{self.primary:.3f}s" if self.primary is not None
                               else "unknown" if self.unknown else "--")
        if self.active is not None:
            start, _, reason = self.active
            elapsed = (dt.datetime.fromisoformat(self.previous["ts"]) - start).total_seconds()
            running = f"{max(0, elapsed):.3f}s ..."
            if reason == "reacquire":
                text += " | REHOLD: " + running
            else:
                text = "TO HOLD: " + running
        elif self.rehold is not None:
            text += f" | REHOLD: {self.rehold:.3f}s"
        return text


class TestReports:
    """Separate files for witnessed test runs; raw session is independent."""
    def __init__(self, path, log):
        self.path, self.log = path, log
        self.raw = self.hold_file = self.timing = None
        self.previous = None
        self.run_path = None
        self.start = None
        self.count = 0

    def finish(self, status, row=None):
        if self.raw is None:
            return
        self.timing.interrupt(status)
        self.raw.close()
        self.hold_file.close()
        summary = dict(status=status, start_ts=self.start, end_ts=row["ts"] if row else None,
                       frames=self.count, raw=self.run_path.name,
                       hold=self.run_path.stem+"-hold.jsonl")
        try:
            self.run_path.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2)+"\n")
            self.log("TEST REPORT "+self.run_path.name+" | "+status, "event" if status=="done" else "warn")
        except OSError as exc:
            self.log("TEST report summary failed: "+str(exc), "warn")
        self.raw = self.hold_file = self.timing = None
        self.previous = None

    def observe(self, row):
        if self.path is None:
            return
        state = row.get("test_state")
        old = self.previous
        self.previous = row
        if self.raw is not None:
            gap = bool(row["seq_gap"]) or row["boot"]
            if old is not None:
                elapsed=(dt.datetime.fromisoformat(row["ts"])-dt.datetime.fromisoformat(old["ts"])).total_seconds()
                gap |= ((row["seq"]-old["seq"]) & 65535)!=1 or not 0 < ((row["loop"]-old["loop"]) & 65535)<32768
                gap |= elapsed<0 or elapsed>=STALE
            if gap or state is None:
                self.finish("telemetry gap/reset")
                return
        if "TEST_START" in row["event"] and state=="RUNNING" and not row["boot"] and not row["seq_gap"]:
            self.finish("superseded")
            self.previous = row
            stamp=dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            self.run_path=self.path.with_name(self.path.stem+"-test-"+stamp+".jsonl")
            try:
                self.raw=self.run_path.open("xb",buffering=0)
                self.hold_file=self.run_path.with_name(self.run_path.stem+"-hold.jsonl").open("xb",buffering=0)
            except OSError as exc:
                if self.raw is not None:
                    self.raw.close()
                self.raw=self.hold_file=None
                self.log("TEST report open failed: "+str(exc),"warn")
                return
            self.start=row["ts"]
            self.count=0
            self.timing=HoldTiming(lambda *args: None,self.hold_file)
            self.log("TEST REPORT "+self.run_path.name,"event")
        if self.raw is not None:
            try:
                self.raw.write((json.dumps(row,separators=(",",":"))+"\n").encode("ascii"))
                self.count+=1
                self.timing.observe(row)
                if row["fault"]!="NONE" or row["frozen"]:
                    self.finish("fault",row)
                elif state in ("DONE","FAILED"):
                    self.finish("done" if state=="DONE" and "TEST_END" in row["event"]
                                else "failed" if state=="FAILED" else "missing end event",row)
            except OSError as exc:
                self.log("TEST report write failed: "+str(exc),"warn")
                self.raw.close()
                self.hold_file.close()
                self.raw=self.hold_file=self.timing=None


class State:
    def __init__(self, hold_log=None, path=None):
        self.row = None
        self.last = None
        self.connected = False
        self.samples = deque(maxlen=2000)
        self.events = deque(maxlen=1000)
        self.total = 0
        self.invalid = 0
        self.gaps = 0
        self.resets = 0
        self.last_summary = None
        self.offset = 0
        self.follow = True
        self.show_samples = False
        self.hold = HoldTiming(self.log, hold_log)
        self.tests = TestReports(path,self.log)

    def log(self, message, level="info"):
        self.events.append((dt.datetime.now().strftime("%H:%M:%S"), level, clean(message)))
        if not self.follow:
            self.offset = min(self.offset + 1, max(0, len(self.events) - 1))

    def link(self, connected, message):
        self.connected = connected
        if not connected:
            self.hold.interrupt("disconnected")
            self.tests.finish("disconnected")
            self.samples.clear()
        self.log(message, "info" if connected else "warn")

    def age(self, now):
        return None if self.last is None else max(0, now - self.last)

    def health(self, now):
        if not self.connected:
            return "DISCONNECTED"
        age = self.age(now)
        if age is None or age >= STALE:
            return "STALE / NO DATA"
        return "LIVE"

    def prune(self, now):
        while self.samples and self.samples[0][0] < now - WINDOW:
            self.samples.popleft()

    def bounds(self, key):
        vals = []
        for _, row in self.samples:
            keys = ("out_mv", "interval_min_mv", "interval_max_mv") if key == "out_mv" else (key,)
            vals.extend(row[k] for k in keys if row[k] is not None)
        return (min(vals), max(vals)) if vals else (None, None)

    def rate(self):
        if len(self.samples) < 2:
            return 0.0
        elapsed = self.samples[-1][0] - self.samples[0][0]
        return (len(self.samples) - 1) / elapsed if elapsed > 0 else 0.0

    def accept(self, row, now):
        old = self.row
        if self.last is not None and now - self.last >= STALE:
            self.samples.clear()
            self.log("Telemetry resumed")
        self.row, self.last = row, now
        self.total += 1
        labels = [clean(x) for x in row["event"]]
        if old is None:
            labels.insert(0, "FIRST SAMPLE")
        else:
            for key, label in (("mode", "MODE"), ("fault", "FAULT"),
                               ("target_mv", "TARGET"), ("pwm_counts", "PWM"),
                               ("boot", "BOOT"), ("frozen", "FROZEN")):
                if old[key] != row[key] and label not in labels:
                    labels.append(label)
        if row["seq_gap"]:
            self.gaps += 1
            labels.append(f"SEQ GAP/RESET {row['seq_gap']}")
        if old is not None and row["boot"] and not old["boot"]:
            self.resets += 1
            self.samples.clear()
        self.hold.observe(row)
        self.tests.observe(row)
        self.samples.append((now, row))
        self.prune(now)
        status = (f"{row['mode']} OUT={voltage(row['out_mv'])} "
                  f"SET={voltage(row['target_mv'])} PWM={row['pwm_pct']:.2f}% "
                  f"FAULT={row['fault']}")
        if labels:
            level = "error" if row["fault"] != "NONE" else "warn" if row["seq_gap"] else "event"
            self.log(",".join(labels) + " | " + status, level)
        if self.show_samples and (self.last_summary is None or now - self.last_summary >= 1):
            self.log(status)
            self.last_summary = now

    def ingest(self, line, now, raw):
        if line is None:
            self.invalid += 1
            self.hold.interrupt("oversized record")
            self.tests.finish("oversized record")
            self.log("Oversized JSONL record discarded", "warn")
            return
        if raw is not None:
            raw.write(line)
        try:
            row = validate(line)
        except (ValueError, KeyError, TypeError, OverflowError, UnicodeError):
            self.invalid += 1
            self.hold.interrupt("invalid record")
            self.tests.finish("invalid record")
            self.log("Invalid JSONL record (see raw log)", "warn")
            return
        self.accept(row, now)


def draw(screen, state, endpoint, path, now, colors, paused=False):
    screen.erase()
    h, w = screen.getmaxyx()

    def put(y, x, text, attr=0):
        if 0 <= y < h and 0 <= x < w - 1:
            try:
                screen.addnstr(y, x, str(text), w - x - 1, attr)
            except curses.error:
                pass

    def rule(y, title):
        put(y, 0, "-- " + title + " " + "-" * w, colors["dim"])

    if h < 20 or w < 60:
        put(0, 0, "Charge-05 | resize terminal to >= 60 x 20", colors["warn"])
        put(1, 0, "Q quit | data reception and logging continue")
        screen.refresh()
        return
    state.prune(now)
    health = state.health(now)
    health_color = colors["ok"] if health == "LIVE" else colors["warn"]
    put(0, 1, "CHARGE-05 / FB S72 | " + ("DISPLAY PAUSED / P resume" if paused else "READ ONLY"), colors["warn"] if paused else colors["title"])
    put(1, 1, f"{health}  {endpoint}  |  age: " +
        ("--" if state.age(now) is None else f"{state.age(now):.2f}s") +
        f"  |  {state.rate():.1f} frames/s", health_color)
    rule(2, "CURRENT VALUES (last received)")
    row = state.row
    split = w // 2
    if row is None:
        put(4, 2, "Waiting for telemetry...", colors["warn"])
    else:
        live = health == "LIVE"
        value_attr = colors["title"] if live else colors["dim"]
        fault_color = colors["error"] if row["fault"] != "NONE" else colors["ok"] if live else colors["dim"]
        put(3, 2, f"OUT     {voltage(row['out_mv'])}", value_attr)
        put(3, split, f"TARGET  {voltage(row['target_mv'])}", value_attr)
        put(4, 2, f"ERROR   {signed(row['error_mv'])}", value_attr)
        put(4, split, f"PWM     {row['pwm_pct']:.3f}% ({row['pwm_counts']}/4096)", value_attr)
        put(5, 2, f"MODE    {row['mode']}" + (" / TEST "+row["test_state"] if row.get("test_state") else ""), value_attr)
        put(5, split, f"FAULT   {row['fault']}", fault_color)
        put(6, 2, f"VGS     {voltage(row['gate_mv'])}", value_attr)
        put(6, split, f"ADJ     {voltage(row['adj_mv'])}", value_attr)
        put(7, 2, f"ADC_SUM {number(row['adc_sum'])}", value_attr)
        put(7, split, f"INTREF_SUM {number(row.get('intref_sum'))}", value_attr)
        cal = row.get("adc_calibrated")
        put(8, 2, f"VDD {voltage(row.get('vdd_mv'))} CAL " + ("--" if cal is None else "OK" if cal else "LOCK"), colors["warn"] if cal is False else value_attr)
        put(8, split, f"EFFECTIVE PWM {number(row['effective_pwm_counts'])}", value_attr)
        put(9, 2, f"SEQ {row['seq']}  LOOP {row['loop']}", colors["dim"])
        put(9, split, f"SETTLED {row['settled']}  BOOT {int(row['boot'])}  FROZEN {int(row['frozen'])}", colors["dim"])
    put(10, 2, state.hold.display(), colors["title"] if health == "LIVE" else colors["dim"])
    rule(11, "ROLLING 5s (ADC samples, not scope)")
    for i, (label, key) in enumerate((("OUT", "out_mv"), ("VGS", "gate_mv"), ("ADJ", "adj_mv"))):
        lo, hi = state.bounds(key)
        pp = "--" if lo is None else str(hi - lo)
        put(12+i, 2, f"{label:3s}   {voltage(lo):>9s} .. {voltage(hi):>9s}   PP={pp} mV")
    put(15, 2, f"Frames {state.total} | gap/reset reports {state.gaps} | invalid {state.invalid} | boots {state.resets}")
    rule(16, "EVENT LOG / " + ("FOLLOW" if state.follow else "PAUSED") +
         (" + 1s snapshots" if state.show_samples else ""))
    capacity = max(1, h - 19)
    items = list(state.events)
    end = max(0, len(items) - state.offset)
    for y, (stamp, level, message) in enumerate(items[max(0, end-capacity):end], 17):
        put(y, 1, f"{stamp} {message}", colors.get(level, 0))
    put(h-2, 1, "RAW: " + (str(path) if path else "disabled"), colors["dim"])
    put(h-1, 1, "P pause display | Q quit | Space follow | Arrows/Pg scroll | End live | S snapshots", colors["title"])
    screen.refresh()


def run(screen, args, path, raw, hold_log=None):
    curses.curs_set(0)
    screen.keypad(True)
    screen.timeout(50)
    colors = dict.fromkeys(("title", "dim", "ok", "warn", "error", "event", "info"), 0)
    colors.update(title=curses.A_BOLD, dim=curses.A_DIM)
    if curses.has_colors():
        curses.start_color()
        try:
            curses.use_default_colors()
            bg = -1
        except curses.error:
            bg = curses.COLOR_BLACK
        for i, (name, fg) in enumerate((("ok", curses.COLOR_GREEN), ("warn", curses.COLOR_YELLOW),
                                        ("error", curses.COLOR_RED), ("event", curses.COLOR_CYAN),
                                        ("info", curses.COLOR_WHITE)), 1):
            curses.init_pair(i, fg, bg)
            colors[name] = curses.color_pair(i) | (curses.A_BOLD if name in ("error", "warn") else 0)
    state = State(hold_log,path)
    state.show_samples = args.snapshots
    endpoint = f"{args.host}:{args.port}"
    sock = None
    lines = Lines()
    retry = 0.0
    paused = False
    state.log("Connecting via existing SSH tunnel")
    try:
        while True:
            now = time.monotonic()
            if sock is None and now >= retry:
                try:
                    sock = socket.create_connection((args.host, args.port), timeout=0.4)
                    sock.setblocking(False)
                    lines = Lines()
                    state.link(True, "TCP connected; waiting for data")
                except OSError as exc:
                    if sock is not None:
                        sock.close()
                    sock = None
                    retry = now + 2
                    state.link(False, f"Connect failed: {exc}")
            if sock is not None:
                # Bound work per UI tick even if the peer sends a backlog.
                for _ in range(32):
                    try:
                        chunk = sock.recv(16384)
                        if not chunk:
                            raise ConnectionError("TCP closed")
                    except BlockingIOError:
                        break
                    except OSError as exc:
                        sock.close()
                        sock = None
                        retry = time.monotonic() + 2
                        if lines.buf or lines.discarding:
                            state.log("Incomplete final record discarded", "warn")
                        state.link(False, f"Disconnected: {exc}")
                        break
                    for line in lines.feed(chunk):
                        state.ingest(line, time.monotonic(), raw)
            if not paused:
                draw(screen, state, endpoint, path, time.monotonic(), colors)
            key = screen.getch()
            if key in (ord("q"), ord("Q"), 27):
                break
            if key in (ord("p"), ord("P")):
                paused = not paused
                if paused:
                    # Paint the paused marker once, then leave terminal selection alone.
                    draw(screen, state, endpoint, path, time.monotonic(), colors, paused=True)
                continue
            if paused:
                continue  # Only P or quit acts on the frozen display.
            if key == ord(" "):
                state.follow = not state.follow
                if state.follow:
                    state.offset = 0
            elif key in (curses.KEY_UP, curses.KEY_PPAGE):
                state.follow = False
                step = 1 if key == curses.KEY_UP else max(1, screen.getmaxyx()[0]-19)
                state.offset = min(max(0, len(state.events)-1), state.offset+step)
            elif key in (curses.KEY_DOWN, curses.KEY_NPAGE):
                step = 1 if key == curses.KEY_DOWN else max(1, screen.getmaxyx()[0]-19)
                state.offset = max(0, state.offset-step)
            elif key == curses.KEY_END:
                state.follow = True
                state.offset = 0
            elif key in (ord("s"), ord("S")):
                state.show_samples = not state.show_samples
                state.last_summary = None
    finally:
        state.hold.interrupt("monitor exited")
        state.tests.finish("monitor exited")
        if sock is not None:
            sock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log", type=Path, help="JSONL output (append)")
    parser.add_argument("--no-log", action="store_true", help="disable recording")
    parser.add_argument("--snapshots", action="store_true", help="show 1s snapshots in event log")
    args = parser.parse_args()
    if args.log and args.no_log:
        parser.error("--log and --no-log are mutually exclusive")
    path = None if args.no_log else args.log or (
        Path(__file__).resolve().parents[2] / "charge05-data" /
        ("s72-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl"))
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Line-sized writes are flushed to the OS on each record.
        hold_path = path.with_name(path.stem + "-hold.jsonl")
        with path.open("ab", buffering=0) as raw, hold_path.open("ab", buffering=0) as hold_log:
            curses.wrapper(run, args, path, raw, hold_log)
        print(f"Raw JSONL: {path}\nHOLD timing: {hold_path}")
    else:
        curses.wrapper(run, args, None, None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
