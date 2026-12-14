"""Portable supervised bench charge policy, no UART/socket/GPIO dependencies.
VOUT is only a bench surrogate for V_BAT; no battery permission.
The transport must enforce fresh CRC-checked ordered frames, local limits,
explicit ARM/STOP and lease. Time credit uses observed intervals, not a
claim of continuous current between telemetry samples.
"""
from dataclasses import dataclass, fields
import json

@dataclass(frozen=True)
class ProfileConfig:
    abs_mv: int = 14200
    float_mv: int = 13600
    rebulk_mv: int = 12800
    band_mv: int = 50
    bulk_ms: int = 10000
    abs_valid_ms: int = 7200000
    abs_wall_ms: int = 14400000
    rebulk_ms: int = 60000
    own_charge_raw: int = 2065
    max_gap_ms: int = 250
    # Zero tail threshold preserves the legacy timed candidate.
    tail_ma: int = 0
    tail_ms: int = 10000
    abs_min_ms: int = 0
    bulk_wall_ms: int = 0

    def __post_init__(self):
        if any(type(getattr(self,f.name)) is not int for f in fields(self)):
            raise ValueError('profile parameters must be integers')
        if not (10000 <= self.rebulk_mv < self.float_mv < self.abs_mv <= 14200
                and self.abs_mv % 100 == self.float_mv % 100 == 0
                and 0 < self.band_mv < min(self.abs_mv-self.float_mv,
                                            self.float_mv-self.rebulk_mv)
                and 0 < self.bulk_ms and 0 < self.abs_valid_ms <= self.abs_wall_ms
                and 0 < self.rebulk_ms and 0 < self.max_gap_ms <= 250
                and 2048 < self.own_charge_raw < 4092
                and 0 <= self.tail_ma <= 10000
                and 0 < self.tail_ms
                and 0 <= self.abs_min_ms <= self.abs_valid_ms
                and (not self.tail_ma or self.abs_min_ms + self.tail_ms <= self.abs_wall_ms)
                and (self.bulk_wall_ms == 0 or self.bulk_wall_ms >= self.bulk_ms)):
            raise ValueError("invalid bench profile")

    @classmethod
    def bench(cls, **overrides):
        """Explicit resistor-load fixture; never battery operating settings."""
        defaults = dict(abs_min_ms=20000, tail_ma=500, tail_ms=10000,
                        abs_valid_ms=120000, abs_wall_ms=180000,
                        rebulk_ms=10000, bulk_wall_ms=180000)
        defaults.update(overrides)
        return cls(**defaults)

    @classmethod
    def from_json(cls, path):
        """Explicit local bench configuration; reject unknown/invalid keys."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if type(data) is not dict or set(data)-{f.name for f in fields(cls)}:
            raise ValueError("unknown or invalid profile configuration")
        return cls.bench(**data)

class ChargeProfile:
    def __init__(self, config=ProfileConfig(), *, bench=False):
        self.config = config
        self.bench = bench
        if config.tail_ma and not bench:
            raise ValueError("tail current requires a qualified battery-current source; bench only")
        self.state = "OFF"
        self.reason = ""
        self.entered_ms = self.last_ms = None
        self.qualified_ms = 0
        self.last_good = False
        self.tail_elapsed_ms = 0
        self.last_tail_good = False
        self.tail_condition = "waiting for minimum absorption"
        self.condition = 'waiting for qualifying samples'

    @property
    def target_mv(self):
        return (self.config.float_mv if self.state == "FLOAT" else
                self.config.abs_mv if self.state in ("BULK", "ABSORPTION") else 0)

    def _enter(self, state, now_ms, reason=""):
        self.state, self.reason = state, reason
        self.entered_ms = self.last_ms = now_ms
        self.qualified_ms = 0
        self.last_good = False
        self.tail_elapsed_ms = 0
        self.last_tail_good = False
        self.tail_condition = "waiting for minimum absorption"
        self.condition = 'waiting for qualifying samples'

    def start(self, vout_mv, now_ms):
        if self.state != "OFF" or type(vout_mv) is not int or not 8000 <= vout_mv < 14800:
            raise ValueError("profile start not permitted")
        self._enter("BULK" if vout_mv <= self.config.rebulk_mv else "FLOAT", now_ms)
        return self.target_mv

    def observe(self, row, now_ms, eligible):
        """Return target. Caller stops on ValueError or transport/guard failure.
        Voltage checks include MCU interval extrema. Both adjacent current
        samples must qualify; unobserved within-frame current is not known.
        """
        if not self.target_mv:
            raise ValueError("profile inactive")
        dt = now_ms - self.last_ms
        if not 0 <= dt <= self.config.max_gap_ms:
            raise ValueError("profile telemetry timing gap")
        c = self.config
        v, lo, hi, raw = (row.get(k) for k in
                        ("out_mv", "interval_min_mv", "interval_max_mv", "current_adc_sum"))
        if not (all(type(x) is int for x in (v,lo,hi,raw)) and
                0 < raw < 4092 and 8000 <= lo <= v <= hi < 14800):
            raise ValueError("invalid profile sample/extrema")
        good = eligible and (hi <= c.rebulk_mv if self.state == "FLOAT" else
                lo >= c.abs_mv-c.band_mv and hi <= c.abs_mv+c.band_mv and
                (self.state != "ABSORPTION" or raw >= c.own_charge_raw))
        # Explain qualification without changing the transition predicates.
        if not eligible:
            self.condition = "waiting for target acknowledgment"
        elif self.state == "FLOAT" and hi > c.rebulk_mv:
            self.condition = "voltage above rebulk threshold"
        elif self.state != "FLOAT" and (lo < c.abs_mv-c.band_mv or hi > c.abs_mv+c.band_mv):
            self.condition = "voltage outside absorption band"
        elif self.state == "ABSORPTION" and raw < c.own_charge_raw:
            self.condition = "own current below qualification threshold"
        else:
            self.condition = "counting" if self.last_good else "waiting for next qualifying sample"
        if good and self.last_good:
            self.qualified_ms += dt
        elif self.state != "ABSORPTION":
            self.qualified_ms = 0
        self.last_ms, self.last_good = now_ms, good
        if self.state == "BULK" and c.bulk_wall_ms and now_ms-self.entered_ms >= c.bulk_wall_ms:
            raise ValueError("Bulk timeout: absorption voltage not reached")
        if self.state == "BULK" and self.qualified_ms >= c.bulk_ms:
            self._enter("ABSORPTION", now_ms)
        elif self.state == "ABSORPTION":
            if c.tail_ma:
                # Bench branch current is a surrogate only; allow zero noise.
                current_ma = round((raw-2048)*1000/83.75)
                tail_good = (eligible and lo >= c.abs_mv-c.band_mv
                             and hi <= c.abs_mv+c.band_mv
                             and self.qualified_ms >= c.abs_min_ms
                             and -200 <= current_ma <= c.tail_ma)
                if self.qualified_ms < c.abs_min_ms:
                    self.tail_condition = "keep one strip: minimum absorption"
                elif not eligible or lo < c.abs_mv-c.band_mv or hi > c.abs_mv+c.band_mv:
                    self.tail_condition = "waiting for absorption voltage"
                elif not -200 <= current_ma <= c.tail_ma:
                    self.tail_condition = "disconnect last strip: current outside tail band"
                else:
                    self.tail_condition = "counting tail current"
                if tail_good and self.last_tail_good:
                    self.tail_elapsed_ms += dt
                elif not tail_good:
                    self.tail_elapsed_ms = 0
                self.last_tail_good = tail_good
                if self.tail_elapsed_ms >= c.tail_ms:
                    self._enter("FLOAT", now_ms, "ABS_TAIL")
                elif self.qualified_ms >= c.abs_valid_ms or now_ms-self.entered_ms >= c.abs_wall_ms:
                    self._enter("FLOAT", now_ms, "ABS_TIMEOUT")
            elif self.qualified_ms >= c.abs_valid_ms:
                self._enter("FLOAT", now_ms, "ABS_COMPLETE")
            elif now_ms-self.entered_ms >= c.abs_wall_ms:
                self._enter("FLOAT", now_ms, "ABS_TIMEOUT")
        elif self.state == "FLOAT" and self.qualified_ms >= c.rebulk_ms:
            self._enter("BULK", now_ms)
        return self.target_mv

    def fields(self):
        goal = {"BULK":self.config.bulk_ms, "ABSORPTION":self.config.abs_valid_ms,
                "FLOAT":self.config.rebulk_ms}.get(self.state)
        adaptive = self.state == "ABSORPTION" and bool(self.config.tail_ma)
        wall_limit = (self.config.abs_wall_ms if self.state == "ABSORPTION" else
                      (self.config.bulk_wall_ms or None) if self.state == "BULK" else None)
        if adaptive:
            goal = self.config.abs_min_ms
        return dict(charge_bench=self.bench,
                    charge_tail_enabled=adaptive,
                    charge_tail_ma=self.config.tail_ma if adaptive else None,
                    charge_tail_s=self.tail_elapsed_ms/1000 if adaptive else None,
                    charge_tail_goal_s=self.config.tail_ms/1000 if adaptive else None,
                    charge_tail_condition=self.tail_condition if adaptive else None,
                    charge_abs_valid_limit_s=self.config.abs_valid_ms/1000 if adaptive else None,
                    charge_goal_s=goal/1000 if goal is not None else None,
                    charge_wall_limit_s=wall_limit/1000 if wall_limit is not None else None,
                    charge_condition=self.condition,
                    charge_state=self.state, charge_timeout=self.reason=="ABS_TIMEOUT",
                    charge_reason=self.reason, charge_source="supervisor",
                    charge_valid_s=self.qualified_ms/1000,
                    charge_wall_s=(self.last_ms-self.entered_ms)/1000 if self.last_ms is not None else 0)
