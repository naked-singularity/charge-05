"""Offline sampled-current adapter. No hardware or charger policy dependency."""
from dataclasses import dataclass
from battery_surrogate import BatteryModelConfig, BatterySurrogate


@dataclass(frozen=True)
class Sample:
    seq: int
    start_ms: int
    end_ms: int
    vout_mv: int
    mean_ma: int
    applied_duty: int
    peak_bound_ma: int
    full_on_ma: int
    qualified: bool
    guard_ok: bool


@dataclass(frozen=True)
class SampledConfig:
    max_duty: int = 100
    deadband_ma: int = 50
    max_step: int = 1  # Conservative offline candidate for coupled CC/CV loops.
    decision_ms: int = 250
    settle_ms: int = 60
    max_peak_ma: int = 10000
    max_power_uw: int = 105000000
    max_mv: int = 14200

    def __post_init__(self):
        if (any(type(v) is not int for v in vars(self).values())
                or not (1 <= self.max_duty <= 100 and 1 <= self.deadband_ma <= 300
                        and 1 <= self.max_step <= 10 and 250 <= self.decision_ms <= 5000
                        and 0 <= self.settle_ms <= 5000 and 1 <= self.max_peak_ma <= 10000
                        and 1 <= self.max_power_uw <= 105000000
                        and 8000 <= self.max_mv <= 14200)):
            raise ValueError("invalid sampled config")


class SampledFeedback:
    """Explicitly estimated charge between samples; offline synchronous commands.

    stepper implements the parallel pwm_current_feedback keyword contract.
    No default stepper or hardware adapter: caller must supply it.
    """
    def __init__(self, stepper, start_ms=0, model_config=BatteryModelConfig(),
                 config=SampledConfig(), *, initial_soc_permille=0):
        if (not callable(stepper) or type(start_ms) is not int or start_ms < 0
                or type(initial_soc_permille) is not int
                or not 0 <= initial_soc_permille <= 1000):
            raise ValueError("invalid sampled session")
        self.stepper, self.config = stepper, config
        self.model = BatterySurrogate(model_config)
        self.model.charge_mas = model_config.capacity_mah * 3600 * initial_soc_permille / 1000
        self.model.skip_to(start_ms)
        self.start_ms = self.last_end = self.last_poll = start_ms
        self.changed_ms = start_ms
        self.last_decision = start_ms - config.decision_ms
        self.seq = self.previous = None
        self.duty = self.old_duty = self.demand_ma = 0
        self.measured_ms = self.estimated_ms = self.excluded_ms = 0
        self.status = "OFF"
        self.fault = None
        self.closed = False

    def stop(self, reason):
        if self.fault is None:
            self.fault = reason or "stopped"
        self.duty = 0
        self.status = "STOPPED"
        return 0

    def close(self):
        self.closed = True
        self.duty = 0

    def poll(self, now_ms):
        if self.closed or self.fault:
            return 0
        if (type(now_ms) is not int or now_ms < self.last_poll
                or now_ms - self.last_end > 250):
            return self.stop("sample timeout or clock")
        self.last_poll = now_ms
        return self.duty

    def _command(self, duty, now_ms):
        if duty != self.duty:
            self.old_duty, self.duty = self.duty, duty
            self.changed_ms = now_ms
            self.previous = None
        return self.duty

    def _skip(self, end_ms):
        self.excluded_ms += end_ms - self.model.last_ms
        self.model.skip_to(end_ms)
        self.previous = None

    def _credit(self, s):
        gap = s.start_ms - self.model.last_ms
        if gap:
            if self.previous is not None:
                a = self.previous.mean_ma if self.duty else 0
                b = s.mean_ma if self.duty else 0
                self.model.advance(s.start_ms, (a+b)/2, qualified=True)
                self.estimated_ms += gap
            else:
                self._skip(s.start_ms)
        self.model.advance(s.end_ms, s.mean_ma if self.duty else 0, qualified=True)
        self.measured_ms += s.end_ms - s.start_ms
        self.previous = s

    def step(self, s, now_ms):
        self.poll(now_ms)
        if self.closed or self.fault:
            return 0
        c = self.config
        if (not isinstance(s, Sample)
                or s.qualified is not True or s.guard_ok is not True
                or any(type(v) is not int for k,v in vars(s).items()
                       if k not in ("qualified", "guard_ok"))
                or not 0 <= s.seq <= 65535
                or self.seq is not None and s.seq != (self.seq+1) & 65535
                or s.start_ms < self.last_end
                or not 0 < s.end_ms-s.start_ms <= 250
                or not 0 <= now_ms-s.end_ms <= 250
                or not 8000 <= s.vout_mv <= c.max_mv
                or not 0 <= s.mean_ma <= self.model.config.max_ma
                or not 0 <= s.applied_duty <= c.max_duty
                or not 0 < s.full_on_ma <= s.peak_bound_ma <= c.max_peak_ma
                or s.mean_ma > s.peak_bound_ma
                or s.vout_mv*s.peak_bound_ma > c.max_power_uw
                or s.applied_duty == 0 and s.mean_ma > c.deadband_ma):
            return self.stop("invalid sample or guard")
        self.seq, self.last_end = s.seq, s.end_ms
        # A mean that straddles an actual command change cannot be qualified.
        if s.start_ms < self.changed_ms < s.end_ms:
            return self.stop("capture crosses command change")
        expected = self.old_duty if s.end_ms <= self.changed_ms else self.duty
        if s.applied_duty != expected:
            return self.stop("capture command mismatch")
        if s.start_ms < self.changed_ms + c.settle_ms:
            self._skip(s.end_ms)
            self.status = "SETTLING"
            return self.duty
        self._credit(s)
        self.demand_ma = self.model.demand_ma(s.vout_mv)
        if self.demand_ma == 0:
            self.status = "OFF"
            self.last_decision = now_ms
            return self._command(0, now_ms)
        if now_ms-self.last_decision < c.decision_ms:
            return self.duty
        self.last_decision = now_ms
        try:
            result = self.stepper(target_ma=self.demand_ma, delivered_ma=s.mean_ma,
                                  full_on_ma=s.full_on_ma, duty=self.duty,
                                  max_duty=c.max_duty, qualified=True,
                                  deadband_ma=c.deadband_ma, max_step=c.max_step)
            if (type(result.duty) is not int or not 0 <= result.duty <= c.max_duty
                    or type(result.stop) is not bool or type(result.status) is not str
                    or abs(result.duty-self.duty) > c.max_step and not result.stop):
                return self.stop("invalid stepper result")
            if result.stop:
                return self.stop("stepper: "+result.status)
        except Exception:
            return self.stop("stepper error")
        self.status = result.status
        return self._command(result.duty, now_ms)
