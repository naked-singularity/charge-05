"""Offline current-feedback extension of ADR-0061. Never opens hardware."""
from dataclasses import dataclass
import argparse
import csv
import math
import sys

from battery_surrogate import BatteryModelConfig, BatterySurrogate


@dataclass(frozen=True)
class Window:
    start_ms: int
    end_ms: int
    vout_mv: int
    mean_ma: float
    applied_duty: int
    peak_bound_ma: int
    qualified: bool
    guard_ok: bool


@dataclass(frozen=True)
class FeedbackConfig:
    max_duty: int = 100
    deadband_ma: int = 50
    slew_pp: int = 10
    gain_pp_per_a: int = 20
    max_peak_ma: int = 10000
    max_power_uw: int = 105000000
    max_mv: int = 14200

    def __post_init__(self):
        if (any(type(v) is not int for v in vars(self).values())
                or not (1 <= self.max_duty <= 100
                        and 1 <= self.deadband_ma <= 300
                        and 1 <= self.slew_pp <= 100
                        and 1 <= self.gain_pp_per_a <= 100
                        and 1 <= self.max_peak_ma <= 10000
                        and 1 <= self.max_power_uw <= 105000000
                        and 8000 <= self.max_mv <= 14200)):
            raise ValueError("invalid offline feedback config")


class Feedback:
    """One session, initially OFF; failures latch OFF. No actuator ownership."""
    def __init__(self, start_ms=0, model_config=BatteryModelConfig(),
                 config=FeedbackConfig()):
        if type(start_ms) is not int or start_ms < 0:
            raise ValueError("invalid start timestamp")
        self.model = BatterySurrogate(model_config)
        self.config = config
        self.last_ms = self.last_poll_ms = start_ms
        self.model.advance(start_ms, 0, qualified=True)
        self.duty = self.demand_ma = 0
        self.saturated = False
        self.fault = None

    def stop(self, reason):
        if self.fault is None:
            self.fault = reason
        self.duty = 0
        self.saturated = False
        return 0

    def poll(self, now_ms):
        if self.fault:
            return 0
        if (type(now_ms) is not int or now_ms < self.last_poll_ms
                or now_ms - self.last_ms > 250):
            return self.stop("measurement timeout or clock")
        self.last_poll_ms = now_ms
        return self.duty

    def step(self, w, now_ms):
        self.poll(now_ms)
        if self.fault:
            return 0
        c = self.config
        if (not isinstance(w, Window)
                or w.qualified is not True or w.guard_ok is not True
                or any(type(v) is not int for v in
                       (w.start_ms, w.end_ms, w.vout_mv, w.applied_duty, w.peak_bound_ma))
                or w.start_ms != self.last_ms
                or not 0 < w.end_ms - w.start_ms <= 250
                or not 0 <= now_ms - w.end_ms <= 250
                or w.applied_duty != self.duty
                or not 8000 <= w.vout_mv <= c.max_mv
                or type(w.mean_ma) not in (int, float)
                or not math.isfinite(w.mean_ma)
                or not 0 <= w.mean_ma <= self.model.config.max_ma
                or not w.mean_ma <= w.peak_bound_ma <= c.max_peak_ma
                or w.vout_mv * w.peak_bound_ma > c.max_power_uw):
            return self.stop("invalid window, command mismatch or guard")
        self.model.advance(w.end_ms, w.mean_ma, qualified=True)
        self.last_ms = w.end_ms
        self.demand_ma = self.model.demand_ma(w.vout_mv)
        error = self.demand_ma - w.mean_ma
        if self.demand_ma == 0:
            self.duty = 0
        elif abs(error) > c.deadband_ma:
            delta = min(c.slew_pp, max(1, round(abs(error)*c.gain_pp_per_a/1000)))
            self.duty = max(0, min(c.max_duty, self.duty + (delta if error > 0 else -delta)))
        self.saturated = self.duty == c.max_duty and error > c.deadband_ma
        return self.duty


def simulate_window(start_ms, vout_mv, duty, peak_ma=3000):
    """Illustrative nonlinear plant, not a calibration or a safety envelope."""
    d = duty / 100
    mean = peak_ma * (d + 0.055 * math.sin(math.pi*d))
    return Window(start_ms, start_ms+100, vout_mv, mean, duty, peak_ma, True, True)


def read_windows(stream):
    """Explicit normalized CSV; no guessing legacy current_ma or timestamps."""
    for row in csv.DictReader(stream):
        def flag(name):
            if row[name] not in ("0", "1"):
                raise ValueError("expected 0/1 in "+name)
            return row[name] == "1"
        yield Window(int(row["start_ms"]), int(row["end_ms"]), int(row["vout_mv"]),
                     float(row["mean_ma"]), int(row["applied_duty"]),
                     int(row["peak_bound_ma"]), flag("qualified"), flag("guard_ok"))


def run_offline(feedback, windows):
    for w in windows:
        duty = feedback.step(w, w.end_ms)
        yield (w.end_ms, w.vout_mv, w.mean_ma, w.applied_duty, duty,
               feedback.demand_ma, feedback.model.soc, feedback.saturated,
               feedback.fault or "")
        if feedback.fault:
            break


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--replay", help="normalized interval CSV (not live telemetry)")
    ap.add_argument("--voltage-mv", type=int, default=14200)
    ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--peak-ma", type=int, default=3000, help="synthetic plant only")
    ap.add_argument("--start-mv", type=int, default=12000)
    ap.add_argument("--full-mv", type=int, default=14200)
    ap.add_argument("--resistance-mohm", type=int, default=550)
    ap.add_argument("--capacity-mah", type=int, default=30)
    ap.add_argument("--max-ma", type=int, default=3000)
    ap.add_argument("--max-duty", type=int, default=100)
    args = ap.parse_args()
    try:
        if not 1 <= args.seconds <= 3600 or not 1 <= args.peak_ma <= 10000:
            raise ValueError("invalid synthetic duration or peak")
        fb = Feedback(model_config=BatteryModelConfig(
            args.start_mv, args.full_mv, args.resistance_mohm,
            args.capacity_mah, args.max_ma), config=FeedbackConfig(max_duty=args.max_duty))
        writer = csv.writer(sys.stdout)
        writer.writerow(("end_ms","vout_mv","mean_ma","applied_duty","next_duty",
                         "demand_ma","soc","saturated","fault"))
        if args.replay:
            with open(args.replay, newline="") as stream:
                writer.writerows(run_offline(fb, read_windows(stream)))
        else:
            windows = (simulate_window(t*100, args.voltage_mv, fb.duty, args.peak_ma)
                       for t in range(args.seconds*10))
            writer.writerows(run_offline(fb, windows))
        if fb.fault:
            return 1
    except (ValueError, KeyError, OSError, TypeError) as exc:
        ap.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
