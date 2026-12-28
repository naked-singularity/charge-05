#!/usr/bin/env python3
"""Charge-05 FB bench monitor; Qt control, --terminal read-only fallback."""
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
MODES = ("IDLE", "ADJUST", "HOLD", "LIMIT", "OVERVOLT", "LOW", "MANUAL", "CC/CP", "CC", "CP", "UNKNOWN")
FAULTS = ("NONE", "OVERVOLT", "LOW", "ADC", "REVERSE", "UNKNOWN")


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
    if isinstance(row,dict) and row.get('observer') is True:
        cv=row.get('cv_isolated') is True
        supply=('cv_isolated','vdd_mv','ref_adc','pwm_counts') if cv else ('vdd_assumed_mv',)
        if cv and 'vset_mv' in row:
            supply+=('vset_mv','neg_mv','echo_mv')
        if cv and not (type(row.get('ref_adc')) is int and 0<row['ref_adc']<1023 and type(row.get('pwm_counts')) is int and 0<=row['pwm_counts']<=4096):
            raise ValueError('CV frame')
        for key in ('seq','cmd_mv','acs_mv','adj_mv','gate_mv','psu_mv',*supply[int(cv):]):
            if type(row.get(key)) is not int or not 0 <= row[key] <= 65535:
                raise ValueError(key)
        row.setdefault('cv_closed_capable',False)
        row.setdefault('cv_closed_load_capable',False)
        row.setdefault('load_ready',False)
        row.setdefault('load_pwm',False)
        row.setdefault('load_pct',0)
        if any(type(row[k]) is not bool for k in ('load_ready','load_pwm','cv_closed_capable','cv_closed_load_capable')) or type(row['load_pct']) is not int or row['load_pct'] not in range(0,101,10):
            raise ValueError('load')
        diag=('diag_errors','diag_discontinuities','psu_min_mv','psu_max_mv','psu_pp_mv','psu_delta_mv')
        if any(k in row for k in diag):
            if not all(type(row.get(k)) is int for k in diag):
                raise ValueError('Incomplete diagnostic frame')
        else:
            diag=()
        if row.get('cccv_dual') is True:
            if (not cv or type(row.get('cc_target_ma')) is not int
                    or not 0<=row['cc_target_ma']<=5000
                    or type(row.get('cc_pwm_counts')) is not int
                    or not 0<=row['cc_pwm_counts']<=4095):
                raise ValueError('CCCV dual frame')
            diag+=('cccv_dual','cc_target_ma','cc_pwm_counts')
        if row.get('retained_adc_mode') is True: diag+=('retained_adc_mode',)
        if cv and isinstance(row.get('cv_check'),dict): diag+=('cv_check',)
        if cv and row.get('cv_adc_capable') is True:
            a=row['cv_adc']
            if (not isinstance(a,dict) or type(a.get('mode')) is not int or not 0<=a['mode']<86
                    or not all(isinstance(a.get(k),list) and len(a[k])==8
                               and all(type(x) is int and 0<=x<=limit for x in a[k])
                               for k,limit in (('codes',1023),('trigger_ticks',4095)))
                    or (a.get('min_adc'),a.get('max_adc'),a.get('sum_adc'))!=
                        (min(a['codes']),max(a['codes']),sum(a['codes']))):
                raise ValueError('CV ADC burst')
            diag+=('cv_adc_capable','cv_adc','vset_adc','neg_adc','psu_adc','psu_min_adc',
                   'psu_max_adc','psu_slow_adc','wire','bridge_monotonic_s')
        if isinstance(row.get('cv_adc_check'),dict):
            diag+=('cv_adc_check',)
            if row.get('test_kind')=='cv_adc':
                diag+=('test_kind','test_state','event')
        if isinstance(row.get('cv_closed_check'),dict):
            check=row['cv_closed_check']
            if (check.get('kind') not in ('cv_closed_no_load','cv_closed_load',
                                       'cv_closed_transient','cv_closed_loaded_setpoint',
                                       'cv_passive_load','cv_passive_transient')
                    or check.get('status') not in ('running','complete') and not isinstance(check.get('status'),str)
                    or not isinstance(check.get('steps'),list)
                    or not isinstance(check.get('commands'),list)):
                raise ValueError('CV closed loop report')
            diag+=('cv_closed_check','test_kind','test_state','event')
        return {k:row[k] for k in (*diag,'observer','cv_closed_capable','cv_closed_load_capable',
                    'load_ready','load_pwm','load_pct','seq','cmd_mv','acs_mv','adj_mv','gate_mv','psu_mv',*supply)}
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
    for key in ("vdd_mv", "intref_sum", "current_adc_sum", "current_ma", "power_mw", "ntc_adc_sum", "ntc_ohm", "temp_mc", "adc_diag_sum", "adc_diag_count", "adc_diag_min", "adc_diag_max", "adc_diag_window_us", "adc_diag_mean_ma", "adc_diag_min_ma", "adc_diag_max_ma", "current_mean_adc_sum", "current_mean_ma", "current_peak_adc", "current_peak_ma", "current_mean_window_us", "current_mean_samples", "power_mean_mw"):
        if row.get(key) is not None and type(row[key]) is not int:
            raise ValueError(key)
    for key in ("adc_calibrated", "current_calibrated", "ntc_present", "remote_capable", "remote_armed", "remote_rx_error", "load_test_capable", "adc_diagnostic", "adc_diag_valid", "current_mean_valid"):
        if row.get(key) is not None and type(row[key]) is not bool:
            raise ValueError(key)
    if row.get("current_adc_sum") is not None and not 0 <= row["current_adc_sum"] <= 4092:
        raise ValueError("current_adc_sum")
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
        explicit_start = old is None and "TARGET" in event and ("TOUCH_SHORT" in event or "TEST_START" in event or row.get("remote_armed"))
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
        self.kind = None
        self.strips = None

    def finish(self, status, row=None):
        if self.raw is None:
            return
        self.timing.interrupt(status)
        self.raw.close()
        self.hold_file.close()
        summary = dict(status=status, start_ts=self.start, end_ts=row["ts"] if row else None,
                       frames=self.count, raw=self.run_path.name,
                       hold=self.run_path.stem+"-hold.jsonl",
                       test_kind=self.kind,load_strips=self.strips,
                       reason=(row.get("remote_note") or status) if row else status,
                       last_sample={k:row.get(k) for k in ("target_mv","out_mv","current_ma","power_mw","current_mean_ma","current_mean_valid","current_peak_ma","power_mean_mw","fault","load_stage","load_cycle","load_voltage_index","load_voltage_count","fixture_mask","fixture_duty","fixture_hz","pwm_test_index","pwm_test_count","pwm_test_mask","pwm_test_duty","feedback_channel","feedback_stage","feedback_stage_count","feedback_demand_ma","feedback_mean_corrected_ma","feedback_zero_ma","feedback_status","feedback_fault","feedback_done","feedback_full_on_ma","feedback_peak_bound_ma","feedback_max_duty","feedback_min_mv","feedback_max_mv","feedback_estimated_ms","feedback_excluded_ms")} if row else None)
        if row and self.kind=="virtual_battery":
            summary["last_sample"].update({k:row.get(k) for k in (
                "virtual_charge_stage","virtual_charge_reason","virtual_stage","virtual_off_observed",
                "virtual_tracking_seen","feedback_soc","feedback_charge_mah",
                "feedback_effective_mv","feedback_transition_estimated_ms")})
            summary["physical_off_verified"] = False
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
            self.kind=row.get("test_kind","voltage")
            self.strips=row.get("load_strips") if self.kind=="load" else None
            suffix={"load":"-load.jsonl","pwm":"-pwm.jsonl","profile":"-profile.jsonl",
                    "feedback":"-feedback.jsonl","virtual_battery":"-virtual-battery.jsonl"}.get(self.kind,"-auto.jsonl")
            self.run_path=self.path.with_name(self.path.stem+"-"+stamp+suffix)
            try:
                self.raw=self.run_path.open("xb",buffering=0)
                self.hold_file=self.run_path.with_name(self.run_path.stem+"-hold.jsonl").open("xb",buffering=0)
            except OSError as exc:
                if self.raw is not None:
                    self.raw.close()
                self.raw=self.hold_file=None
                self.run_path=None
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


class BurstReport:
    def __init__(self, path):
        self.path = path
        self.n = self.total = self.delta = self.absolute = 0
        self.low, self.high, self.pp = 100000, 0, 0
        self.last_write = -1

    def add(self, row, now):
        if not self.n:
            self.start = now
        self.n += 1
        self.total += row['psu_mv']
        self.delta += row['psu_delta_mv']
        self.absolute += abs(row['psu_delta_mv'])
        self.low = min(self.low, row['psu_min_mv'])
        self.high = max(self.high, row['psu_max_mv'])
        self.pp = max(self.pp, row['psu_pp_mv'])
        elapsed = now-self.start
        if elapsed-self.last_write < 1:
            return
        self.last_write = elapsed
        fps = (self.n-1)/elapsed if elapsed else 0
        self.summary = dict(frames=self.n, seconds=elapsed, received_fps=fps,
            received_psu_burst_samples_s=fps*64, other_channel_samples_s=fps*16,
            minimum_mv=self.low, maximum_mv=self.high, mean_mv=self.total/self.n,
            worst_burst_pp_mv=self.pp, mean_fast_minus_slow_mv=self.delta/self.n,
            mean_absolute_delta_mv=self.absolute/self.n,
            bridge_invalid=row['diag_errors'], bridge_gap_events=row['diag_discontinuities'],
            baud_configured=250000, continuous=False)
        if self.path is not None:
            dest=self.path.with_name(self.path.stem+'-diag.summary.json')
            tmp=dest.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.summary,indent=2)+'\n', encoding='utf8')
            tmp.replace(dest)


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
        self.burst = BurstReport(path)
        self.cv_adc_run=None
        self.cv_adc_path=None
        self.cv_adc_terminal=False
        self.cv_connected_run=None
        self.cv_connected_path=None
        self.cv_connected_terminal=False
        self.test_result = None
        self.test_running = False

    def log(self, message, level="info"):
        self.events.append((dt.datetime.now().strftime("%H:%M:%S"), level, clean(message)))
        if not self.follow:
            self.offset = min(self.offset + 1, max(0, len(self.events) - 1))

    def remember_test_result(self, status, reason, row):
        """Latch the terminal sample, not the later mutable remote_note."""
        reason=clean(reason)
        details=[]
        if row:
            if row.get("load_stage"):
                details.append(f"stage {clean(row['load_stage'])}, cycle {row.get('load_cycle','?')}")
            details.extend((f"SET {voltage(row.get('target_mv'))}",f"OUT {voltage(row.get('out_mv'))}"))
            if row.get("current_ma") is not None:
                details.append(f"I {row['current_ma']/1000:.3f} A")
            if row.get("power_mw") is not None:
                details.append(f"P {row['power_mw']/1000:.3f} W")
            details.append(f"FAULT {row.get('fault','?')}")
        self.test_result=(status,reason," | ".join(details))
        self.test_running=False
        self.log(f"AUTOTEST {status}: {reason}","event" if status=="DONE" else "error")
        if details and status!="DONE":
            self.log("TEST LAST SAMPLE | "+self.test_result[2],"warn")

    def interrupt_test(self, reason):
        if self.test_running:
            self.remember_test_result("INTERRUPTED",reason,self.row)

    def observe_test_result(self,row,old):
        state=row.get("test_state")
        if state=="RUNNING":
            if "TEST_START" in row["event"] or (old or {}).get("test_state")!="RUNNING":
                self.test_result=None
                self.test_running=True
            if row["fault"]!="NONE" or row["frozen"]:
                self.remember_test_result("FAILED",f"MCU fault: {row['fault']}",row)
            elif row["boot"] or row["seq_gap"]:
                self.interrupt_test("MCU reset / telemetry gap")
        elif state in ("DONE","FAILED") and ("TEST_END" in row["event"] or self.test_running):
            reason=row.get("remote_note") or ("Completed" if state=="DONE" else f"MCU fault: {row['fault']}" if row["fault"]!="NONE" else "No failure reason received")
            self.remember_test_result(state,reason,row)
        elif state is None:
            self.interrupt_test("Test state lost")

    def link(self, connected, message):
        self.connected = connected
        if not connected:
            self.interrupt_test("Connection lost; final controller state unknown")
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
            if key in ("current_mean_ma","power_mean_mw") and row.get("current_mean_valid") is not True:
                continue
            keys = ("out_mv", "interval_min_mv", "interval_max_mv") if key == "out_mv" else (key,)
            vals.extend(row[k] for k in keys if row.get(k) is not None)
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
        if row.get('observer'):
            check=row.get('cv_adc_check')
            if check and self.tests.path is not None:
                run=check.get('run_id')
                if run!=self.cv_adc_run:
                    self.cv_adc_run=run
                    self.cv_adc_terminal=False
                    self.cv_adc_path=self.tests.path.with_name(
                        self.tests.path.stem+'-cv-adc-'+str(time.time_ns())+'.jsonl')
                if not self.cv_adc_terminal and self.cv_adc_path is not None:
                    with self.cv_adc_path.open('a',encoding='utf8') as output:
                        output.write(json.dumps(row,separators=(',',':'))+'\n')
                    self.cv_adc_terminal=check.get('status')!='running'
            closed=row.get('cv_closed_check')
            if closed and self.tests.path is not None:
                run=closed.get('run_id')
                if run!=self.cv_connected_run:
                    self.cv_connected_run=run
                    self.cv_connected_terminal=False
                    self.cv_connected_path=self.tests.path.with_name(
                        self.tests.path.stem+'-cv-closed-'+str(time.time_ns())+'.jsonl')
                if not self.cv_connected_terminal and self.cv_connected_path is not None:
                    with self.cv_connected_path.open('a',encoding='utf8') as output:
                        output.write(json.dumps(row,separators=(',',':'))+'\n')
                    self.cv_connected_terminal=closed.get('status')!='running'
            if 'diag_errors'  in row:
                try:
                    self.burst.add(row,now)
                except OSError as exc:
                    self.log('Diagnostic report: '+str(exc))
            if old and old.get('observer') and (row['seq']-old['seq'])%65536 != 1:
                self.gaps += 1
            self.samples.append((now,row))
            self.prune(now)
            return
        if old and old.get('observer'): old=None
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
        self.observe_test_result(row,old)
        self.hold.observe(row)
        self.tests.observe(row)
        self.samples.append((now, row))
        self.prune(now)
        if row.get("remote_rx_error"):
            labels.append("UART RX ERROR")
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
            self.interrupt_test("Oversized telemetry record")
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
            self.interrupt_test("Invalid telemetry record")
            self.tests.finish("invalid record")
            self.log("Invalid JSONL record (see raw log)", "warn")
            return
        self.accept(row, now)


# Muted xterm-256 colors, using the terminal's own background.
PALETTE = {
    "text": (252, curses.COLOR_WHITE), "dim": (245, curses.COLOR_WHITE),
    "title": (253, curses.COLOR_WHITE), "ok": (114, curses.COLOR_GREEN),
    "warn": (215, curses.COLOR_YELLOW), "error": (174, curses.COLOR_RED),
    "event": (110, curses.COLOR_CYAN), "info": (250, curses.COLOR_WHITE),
    "target": (110, curses.COLOR_CYAN), "pwm": (140, curses.COLOR_MAGENTA),
}


def value_styles(row, live):
    if not live:
        return dict.fromkeys(("out","error","target","mode","fault"), "dim")
    if row["fault"] != "NONE" or row["frozen"]:
        return dict(out="error",error="error",target="dim",mode="error",fault="error")
    mode, active, error = row["mode"], row["target_mv"] > 0, row["error_mv"]
    error_style = "dim" if error is None or not active else (
        "target" if abs(error) <= (45 if mode == "HOLD" else 25) else "warn")
    out_style = "ok" if mode == "HOLD" and active else ("warn" if active else "text")
    mode_style = "error" if row.get("test_state") == "FAILED" else (
        "ok" if row.get("test_state") == "DONE" else out_style)
    if row["boot"]:
        out_style = mode_style = "dim"
    return dict(out=out_style if row["out_mv"] is not None else "dim",
                error=error_style,target="target" if active else "dim",
                mode=mode_style,fault="ok")


def make_colors():
    colors = dict.fromkeys(PALETTE, 0)
    colors.update(title=curses.A_BOLD,dim=curses.A_DIM,
                  warn=curses.A_BOLD,error=curses.A_BOLD)
    if curses.has_colors():
        curses.start_color()
        try:
            curses.use_default_colors()
            bg = -1
        except curses.error:
            bg = curses.COLOR_BLACK
        for i,(name,(fg256,fg8)) in enumerate(PALETTE.items(),1):
            if i >= curses.COLOR_PAIRS:
                break
            try:
                curses.init_pair(i,fg256 if curses.COLORS >= 256 else fg8,bg)
            except curses.error:
                continue
            colors[name] = curses.color_pair(i) | (
                curses.A_BOLD if name in ("title","error","warn") else
                curses.A_DIM if name == "dim" and curses.COLORS < 256 else 0)
    return colors


def temperature_text(value):
    return "--" if value is None else f"{value/1000:.1f} C EST"


def current_text(row, *, mean=None):
    if mean is None:
        mean = row.get("current_acquisition") == "mean128-10ms-v1"
    value = (row.get("current_mean_ma") if row.get("current_mean_valid") else None) if mean else row.get("current_ma")
    corrected = row.get('current_mean_zeroed_ma')
    if mean and value is not None and type(corrected) is int:
        return f"{corrected/1000:.3f} A AVG (zeroed)"
    if value is None:
        return "--"
    return f"{value/1000:.3f} A" + (" AVG" if mean else "" if row.get("current_calibrated") else " EST")


def draw(screen, state, endpoint, path, now, colors, paused=False):
    screen.erase()
    h,w = screen.getmaxyx()

    def put(y,x,text,attr=0):
        if 0<=y<h and 0<=x<w-1:
            try:
                screen.addnstr(y,x,str(text),w-x-1,attr)
            except curses.error:
                pass

    def rule(y,title):
        put(y,0,"-- "+title+" "+"-"*w,colors["dim"])

    if h<23 or w<60:
        put(0,0,"Charge-05 | resize terminal to >= 60 x 23",colors["warn"])
        put(1,0,"Q quit | data reception and logging continue")
        screen.refresh()
        return
    state.prune(now)
    health=state.health(now)
    live=health=="LIVE"
    put(0,1,"CHARGE-05 / FB S72 | "+("DISPLAY PAUSED / P resume" if paused else "READ ONLY"),colors["warn"] if paused else colors["title"])
    put(1,1,f"{health}  {endpoint}  |  age: "+
        ("--" if state.age(now) is None else f"{state.age(now):.2f}s")+
        f"  |  {state.rate():.1f} frames/s",colors["ok"] if live else colors["warn"])
    rule(2,"CURRENT VALUES (last received)")
    row=state.row
    if row and row.get('observer'):
        for i,k in enumerate(('psu_mv','cmd_mv','adj_mv','gate_mv','acs_mv')):
            put(3+i,1,f"{k}: {row[k]} mV",colors['text'])
        if row.get('cccv_dual') is True:
            put(8,1,f"CC echo: {row['cc_target_ma']} mA | PWM: {row['cc_pwm_counts']}/4096 (unqualified)",colors['warn'])
        return
    split=w//2
    value_attr=colors["text"] if live else colors["dim"]

    def field(y,x,label,value,attr=value_attr,pad=8):
        prefix=label.ljust(pad)
        edge=split if x<split else w-1
        put(y,x,prefix[:max(0,edge-x)],colors["dim"])
        put(y,x+len(prefix),str(value)[:max(0,edge-x-len(prefix))],attr)

    if row is None:
        put(4,2,"Waiting for telemetry...",colors["warn"])
    else:
        style={k:colors[v] for k,v in value_styles(row,live).items()}
        field(3,2,"OUT",voltage(row["out_mv"]),style["out"])
        field(3,split,"TARGET",voltage(row["target_mv"]),style["target"])
        field(4,2,"ERROR",signed(row["error_mv"]),style["error"])
        field(4,split,"PWM",f"{row['pwm_pct']:.3f}% ({row['pwm_counts']}/4096)")
        field(5,2,"MODE",row["mode"]+(" / TEST "+row["test_state"] if row.get("test_state") else ""),style["mode"])
        field(5,split,"FAULT",row["fault"],style["fault"])
    if row is not None:
        mean_mode=row.get("current_acquisition")=="mean128-10ms-v1"
        current=row.get("current_mean_ma") if mean_mode and row.get("current_mean_valid") is True else row.get("current_ma") if not mean_mode else None
        power=row.get("power_mean_mw") if mean_mode and row.get("current_mean_valid") is True else row.get("power_mw") if not mean_mode else None
        current_attr=colors["warn"] if live and current is not None and not row.get("current_calibrated") else value_attr
        field(6,2,"I AVG" if mean_mode else "CURRENT",current_text(row),current_attr)
        field(6,split,"I SHORT" if mean_mode else "POWER",current_text(row,mean=False) if mean_mode else "--" if power is None else f"{power/1000:.2f} W"+("" if row.get("current_calibrated") else " EST"),current_attr)
    put(7,2,state.hold.display(),colors["target"] if live else colors["dim"])
    rule(8,"CONTROL VALUES")
    if row is not None:
        field(9,2,"TEMP" if row.get("ntc_present") else "VGS",temperature_text(row.get("temp_mc")) if row.get("ntc_present") else voltage(row["gate_mv"]))
        if row.get("current_calibrated") is not None:
            field(9,split,"ACS_SUM",number(row.get("current_adc_sum")))
        else:
            field(9,split,"ADJ",voltage(row["adj_mv"]))
        field(10,2,"ADC_SUM",number(row["adc_sum"]))
        field(10,split,"INTREF_SUM",number(row.get("intref_sum")),pad=11)
        cal=row.get("adc_calibrated")
        field(11,2,"VDD",voltage(row.get("vdd_mv"))+" CAL "+("--" if cal is None else "OK" if cal else "LOCK"),
              colors["warn"] if live and cal is False else value_attr,pad=4)
        field(11,split,"EFFECTIVE PWM",number(row["effective_pwm_counts"]),pad=14)
        put(12,2,f"SEQ {row['seq']}  LOOP {row['loop']}",colors["dim"])
        put(12,split,f"SETTLED {row['settled']}  BOOT {int(row['boot'])}  FROZEN {int(row['frozen'])}",colors["error"] if live and row["frozen"] else colors["dim"])
    rule(13,"ROLLING 5s (ADC samples, not scope)")
    mean_mode=bool(row and row.get("current_acquisition")=="mean128-10ms-v1")
    channels=(("OUT","out_mv"),("VGS","gate_mv"),("AVG","current_mean_ma") if mean_mode else ("I","current_ma")) if row and row.get("current_calibrated") is not None else (("OUT","out_mv"),("VGS","gate_mv"),("ADJ","adj_mv"))
    if row and row.get("ntc_present"):
        channels=(channels[0],("TEMP","temp_mc"),channels[2])
    for i,(label,key) in enumerate(channels):
        lo,hi=state.bounds(key)
        pp="--" if lo is None else str(hi-lo)
        if key=="temp_mc":
            put(14+i,2,f"TEMP  {temperature_text(lo)} .. {temperature_text(hi)}",value_attr)
        elif key in ("current_ma","current_mean_ma"):
            amps=lambda v:"--" if v is None else f"{v/1000:.3f} A"
            put(14+i,2,f"{label:3s}   {amps(lo):>9s} .. {amps(hi):>9s}   PP={pp} mA"+(" AVG" if mean_mode else ""),value_attr)
        else:
            put(14+i,2,f"{label:3s}   {voltage(lo):>9s} .. {voltage(hi):>9s}   PP={pp} mV",value_attr)
    put(17,2,f"Frames {state.total} | gap/reset reports {state.gaps} | invalid {state.invalid} | boots {state.resets}",
        colors["warn"] if state.gaps or state.invalid else colors["dim"])
    log_y=18
    rule(log_y,"EVENT LOG / "+("FOLLOW" if state.follow else "PAUSED")+
         (" + 1s snapshots" if state.show_samples else ""))
    capacity=max(1,h-log_y-3)
    items=list(state.events)
    end=max(0,len(items)-state.offset)
    for y,(stamp,level,message) in enumerate(items[max(0,end-capacity):end],log_y+1):
        put(y,1,f"{stamp} {message}",colors.get(level,0))
    report=state.tests.run_path
    put(h-2,1,("SESSION: "+path.parent.name+" | "+("AUTO: "+report.name if report else "RAW: "+path.name) if path else "RAW: disabled"),colors["dim"])
    put(h-1,1,"P pause | Q quit | Space follow | Arrows/Pg scroll | End live | S snapshots",colors["title"])
    screen.refresh()


def run(screen, args, path, raw, hold_log=None):
    curses.curs_set(0)
    screen.keypad(True)
    screen.timeout(50)
    colors = make_colors()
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
                step = 1 if key == curses.KEY_UP else max(1, screen.getmaxyx()[0]-21)
                state.offset = min(max(0, len(state.events)-1), state.offset+step)
            elif key in (curses.KEY_DOWN, curses.KEY_NPAGE):
                step = 1 if key == curses.KEY_DOWN else max(1, screen.getmaxyx()[0]-21)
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


def session_path(custom=None, *, root=None, stamp=None):
    """Allocate one exclusive directory per invocation, even with --log.
    Custom path selects parent and basename, not a shared append target."""
    if stamp is None:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    name = "s72-" + stamp
    parent = custom.parent if custom is not None else (
        root if root is not None else Path(__file__).resolve().parent / "charge05-data")
    parent.mkdir(parents=True, exist_ok=True)
    index = 0
    while True:
        folder = parent / (name if index == 0 else f"{name}-{index}")
        try:
            folder.mkdir()
        except FileExistsError:
            index += 1
            continue
        return folder / (custom.name if custom is not None else folder.name + ".jsonl")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log", type=Path, help="custom JSONL basename and parent of a new session directory")
    parser.add_argument("--no-log", action="store_true", help="disable recording")
    parser.add_argument("--terminal", action="store_true", help="use text-only fallback instead of Qt")
    parser.add_argument("--graphs", action="store_true", help=argparse.SUPPRESS) # old invocation remains valid
    parser.add_argument("--snapshots", action="store_true", help="show 1s snapshots in event log")
    args = parser.parse_args()
    if args.log and args.no_log:
        parser.error("--log and --no-log are mutually exclusive")
    if args.terminal and args.graphs:
        parser.error("--terminal and --graphs are mutually exclusive")
    if args.terminal:
        launch=lambda *a: curses.wrapper(run,*a)
    else:
        try:
            from uart_gui import run_gui as launch
        except ImportError as exc:
            parser.exit(2, f"Qt monitor needs monitor/run init (or use --terminal): {exc}\n")
    path = None if args.no_log else session_path(args.log)
    if path is not None:
        # Line-sized writes are flushed to the OS on each record.
        hold_path = path.with_name(path.stem + "-hold.jsonl")
        with path.open("xb", buffering=0) as raw, hold_path.open("xb", buffering=0) as hold_log:
            print(f"Session directory: {path.parent}\nRaw JSONL: {path}\nHOLD timing: {hold_path}",flush=True)
            launch(args, path, raw, hold_log)
    else:
        launch(args, None, None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
