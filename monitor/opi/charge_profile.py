"""Portable supervised charge policy, no UART/socket/GPIO dependencies.
VOUT is only a bench surrogate for V_BAT; no battery permission.
Battery mode is an unwired kernel interface requiring independent qualified readings.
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
                and (not self.tail_ma or 0 < self.abs_min_ms and
                     self.abs_min_ms + self.tail_ms <= self.abs_valid_ms)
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

@dataclass(frozen=True)
class BatteryReading:
    """Future hardware adapter contract, NOT supplied by the present UART.
    Voltage extrema and signed net battery current must be measured independently
    of the PSU output; validity and permission are attested by that adapter.
    Positive current means charge into the entire battery bank.
    """
    voltage_mv: int
    min_mv: int
    max_mv: int
    net_ma: int
    valid: bool
    permitted: bool

    def checked(self):
        if not (self.valid is True and self.permitted is True and
                all(type(x) is int for x in (self.voltage_mv,self.min_mv,self.max_mv,self.net_ma))
                and 8000 <= self.min_mv <= self.voltage_mv <= self.max_mv < 14800):
            raise ValueError("qualified battery reading/permission unavailable")
        return self.voltage_mv, self.min_mv, self.max_mv, self.net_ma


class ChargeProfile:
    def __init__(self, config=ProfileConfig(), *, bench=False, battery=False, guided_start=False, fixture_start=False):
        self.config = config
        self.bench = bench
        self.battery = battery
        self.guided_start = guided_start
        self.fixture_start = fixture_start
        if fixture_start and not guided_start:
            raise ValueError('fixture requires guided start')
        if guided_start and not bench:
            raise ValueError('guided strip start is bench only')
        self.start_phase = None
        if bench and battery:
            raise ValueError("conflicting current sources")
        if config.tail_ma and not (bench or battery):
            raise ValueError("tail current requires an explicit current source")
        if battery and not config.tail_ma:
            raise ValueError("battery adaptive policy requires explicit tail settings")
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
        return (10000 if self.state == "START" else self.config.float_mv if self.state == "FLOAT" else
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

    def _battery_values(self, sample):
        if not isinstance(sample,BatteryReading):
            raise ValueError("qualified battery reading required")
        return sample.checked()

    def start(self, vout_mv, now_ms, *, battery_sample=None):
        if self.state != "OFF" or type(vout_mv) is not int or not 8000 <= vout_mv < 14800:
            raise ValueError("profile start not permitted")
        voltage = self._battery_values(battery_sample)[0] if self.battery else vout_mv
        if self.guided_start:
            self._enter("START", now_ms)
            self.start_phase = "UNLOADED"
        else:
            self._enter("BULK" if voltage <= self.config.rebulk_mv else "FLOAT", now_ms)
        return self.target_mv

    def _observe_start(self, now_ms, dt, eligible, lo, hi, current_ma):
        """Attach each strip at 10V, not at the final 14.2V target.
        Candidate windows from existing strip measurements, not certified
        load identification. Independent host guards remain in force.
        """
        if now_ms-self.entered_ms >= 45000:
            raise ValueError("Profile START timeout: verify load")
        phase = self.start_phase
        if hi > 10300:
            raise ValueError("Profile START voltage excursion")
        if phase == "UNLOADED":
            if abs(current_ma)>300:
                raise ValueError("Profile START: unexpected current with loads OFF")
            good_current = True
        elif phase == "ONE":
            if current_ma>4000 or current_ma < -300:
                raise ValueError("Profile START: unexpected single-channel current")
            good_current = 1000 <= current_ma <= 4000
        elif phase == "SHED":
            if current_ma>7000 or current_ma < -300:
                raise ValueError("Profile START: invalid current after shedding B")
            good_current = 1000 <= current_ma <= 4000
        else:
            if current_ma>7000 or current_ma < 1000:
                raise ValueError("Profile START: unexpected two-strip current")
            good_current = 4500 <= current_ma <= 7000
        good = eligible and 9900 <= lo <= hi <= 10100 and good_current
        self.qualified_ms = self.qualified_ms+dt if good and self.last_good else (self.qualified_ms if good else 0)
        self.last_good, self.last_ms = good, now_ms
        prompts = ({"UNLOADED":"Both channels OFF; waiting for 10 V",
                    "ONE":"Qualifying channel A at 10 V",
                    "TWO":"Qualifying channels A+B at 10 V",
                    "SHED":"Channel B OFF; qualifying A before ramp"}
                   if self.fixture_start else
                   {"UNLOADED":"Switch all loads OFF until 10 V settles",
                    "ONE":"Switch one rated strip ON at 10 V",
                    "TWO":"Switch second rated strip ON at 10 V",
                    "SHED":"Switch B OFF and qualify A before ramp"})
        self.condition = prompts[phase]
        if self.qualified_ms >= 1000:
            if phase == "TWO" and self.fixture_start:
                self._enter("START", now_ms)
                self.start_phase = "SHED"
                self.condition = prompts["SHED"]
            elif phase in ("TWO", "SHED"):
                self._enter("BULK", now_ms)
                self.start_phase = None
            else:
                self._enter("START", now_ms)
                self.start_phase = "ONE" if phase == "UNLOADED" else "TWO"
                self.condition = prompts[self.start_phase]
        return self.target_mv

    def observe(self, row, now_ms, eligible, *, battery_sample=None, tail_allowed=True,
                bench_measured_mean_ma=None):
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
        current_ma = round((raw-2048)*1000/83.75)
        if self.fixture_start and row.get("current_acquisition") is not None:
            # Phase qualification uses the separate mean, never a PWM burst.
            # The caller still applies the original short-current safety guard.
            mean, mean_raw = row.get("current_mean_ma"), row.get("current_mean_adc_sum")
            if (row.get("current_acquisition") != "mean128-10ms-v1"
                    or row.get("current_mean_valid") is not True
                    or type(mean) is not int or type(mean_raw) is not int
                    or not 0 < mean_raw < 4092):
                raise ValueError("Profile GPIO: invalid mean current")
            current_ma, raw = mean, mean_raw
        if self.state == 'START':
            return self._observe_start(now_ms, dt, eligible, lo, hi, current_ma)
        if bench_measured_mean_ma is not None:
            if (not self.bench or self.battery or self.guided_start
                    or type(bench_measured_mean_ma) is not int
                    or not -10000 <= bench_measured_mean_ma <= 10000):
                raise ValueError("invalid bench mean current source")
            current_ma = bench_measured_mean_ma
            # Same own-current criterion, expressed in calibrated mA.
            raw = 2048 + round(current_ma*83.75/1000)
        if self.battery:
            v, lo, hi, current_ma = self._battery_values(battery_sample)
        own_good = raw >= c.own_charge_raw and (not self.battery or current_ma > 0)
        good = eligible and (hi <= c.rebulk_mv if self.state == "FLOAT" else
                lo >= c.abs_mv-c.band_mv and hi <= c.abs_mv+c.band_mv and
                (self.state != "ABSORPTION" or own_good))
        # Explain qualification without changing the transition predicates.
        if not eligible:
            self.condition = "waiting for target acknowledgment"
        elif self.state == "FLOAT" and hi > c.rebulk_mv:
            self.condition = "voltage above rebulk threshold"
        elif self.state != "FLOAT" and (lo < c.abs_mv-c.band_mv or hi > c.abs_mv+c.band_mv):
            self.condition = "voltage outside absorption band"
        elif self.state == "ABSORPTION" and not own_good:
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
                # Only the bench surrogate permits the measured zero noise.
                tail_low = -200 if self.bench else 0
                tail_good = (tail_allowed and eligible and lo >= c.abs_mv-c.band_mv
                             and hi <= c.abs_mv+c.band_mv
                             and self.qualified_ms >= c.abs_min_ms
                             and tail_low <= current_ma <= c.tail_ma)
                if self.qualified_ms < c.abs_min_ms:
                    self.tail_condition = ("keep one strip: minimum absorption" if self.bench
                                           else "waiting for minimum qualified absorption")
                elif not tail_allowed:
                    self.tail_condition = 'fixture PWM taper; tail not qualified'
                elif not eligible or lo < c.abs_mv-c.band_mv or hi > c.abs_mv+c.band_mv:
                    self.tail_condition = "waiting for absorption voltage"
                elif not tail_low <= current_ma <= c.tail_ma:
                    self.tail_condition = ("load current outside tail band" if self.bench
                                           else "net battery current outside tail band")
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
        goal = {"START":1000, "BULK":self.config.bulk_ms, "ABSORPTION":self.config.abs_valid_ms,
                "FLOAT":self.config.rebulk_ms}.get(self.state)
        adaptive = self.state == "ABSORPTION" and bool(self.config.tail_ma)
        wall_limit = (45000 if self.state=="START" else self.config.abs_wall_ms if self.state == "ABSORPTION" else
                      (self.config.bulk_wall_ms or None) if self.state == "BULK" else None)
        if adaptive:
            goal = self.config.abs_min_ms
        return dict(charge_bench=self.bench,
                    charge_start_phase=self.start_phase,
                    charge_current_source='battery_net' if self.battery else 'bench_branch' if self.bench else 'branch_timed',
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
