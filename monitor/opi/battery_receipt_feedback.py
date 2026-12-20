"""Receipt-time mean feedback and bounded passive qualification, no hardware I/O.

No acquisition timestamp is invented. Physical qualification uses settled
same-command samples; model charge estimates all valid receipts,
explicitly classifying transition intervals. Not a physical coulomb counter.
"""
from dataclasses import dataclass
from statistics import median

from battery_surrogate import BatterySurrogate
from pwm_current_feedback import feedback_step

MAX_GAP_MS = 250
SETTLE_MS = 300
DECISION_MS = 250
DEADBAND_MA = 50


@dataclass(frozen=True)
class Envelope:
    channel: str
    min_mv: int
    max_mv: int
    full_on_ma: int
    peak_bound_ma: int
    max_duty: int

    def __post_init__(self):
        if (self.channel not in ("A", "B", "LOAD")
                or any(type(x) is not int for x in
                       (self.min_mv,self.max_mv,self.full_on_ma,self.peak_bound_ma,self.max_duty))
                or not 8000 <= self.min_mv <= self.max_mv <= (14500 if self.channel == "LOAD" else 14200)
                or not 0 < self.full_on_ma <= self.peak_bound_ma <= 10000
                or self.max_mv*self.peak_bound_ma > 105000000
                or not 1 <= self.max_duty <= 100):
            raise ValueError("invalid feedback envelope")

    def passive_checked(self):
        if not (8600 <= self.min_mv <= self.max_mv <= 9000
                and 1000 <= self.full_on_ma <= self.peak_bound_ma <= 4000
                and self.max_duty <= 50):
            raise ValueError("passive test envelope only (8.6..9V, <=4A peak, <=50% duty)")
        return self

# Fixed first qualification on the already tested A channel. The gain
# reference is the measured ~2.75 A full-on mean, not a peak measurement.
# 4 A is the conservative diagnostic ceiling, not an independent limiter.
PASSIVE_A = Envelope("A",8600,9000,2750,4000,50).passive_checked()


class ReceiptFeedback:
    """Shared regulator for fixed-current qualification and virtual load."""
    def __init__(self, envelope, start_ms, *, model=None):
        if type(start_ms) is not int or start_ms < 0:
            raise ValueError("invalid receipt clock")
        if model is not None and not isinstance(model,BatterySurrogate):
            raise ValueError("invalid model")
        self.envelope,self.model = envelope,model
        self.start_ms = self.last_ms = self.changed_ms = start_ms
        self.last_decision = start_ms - DECISION_MS
        self.seq = self.loop = self.previous = None
        self.duty = self.target_ma = 0
        self.mean_ma = self.offset_ma = None
        self.zero = []
        self.zero_start = None
        self.estimated_ms = self.excluded_ms = self.transition_estimated_ms = 0
        self.charge_previous = None
        self.status = "ZERO"
        self.settled = False
        self.fault = None
        self.zero_limit = 300 if envelope.channel == "LOAD" else 150
        if model is not None:
            model.skip_to(start_ms)

    def stop(self,reason):
        if self.fault is None:
            self.fault = reason
        self.duty = 0
        self.status = "STOPPED"
        self.settled = False
        return 0

    def poll(self,now_ms):
        if self.fault:
            return 0
        if (type(now_ms) is not int or now_ms < self.last_ms
                or now_ms-self.last_ms > MAX_GAP_MS):
            return self.stop("feedback telemetry timeout or clock")
        return self.duty

    @staticmethod
    def compatible(row):
        return (row.get("wire_version")==4
                and row.get("current_acquisition")=="mean128-10ms-v1"
                and row.get("current_mean_valid") is True
                and row.get("current_mean_window_us")==9997
                and row.get("current_mean_samples")==128
                and row.get("current_calibrated") is True
                and row.get("adc_calibrated") is True
                and row.get("boot") is False and row.get("fault")=="NONE"
                and row.get("seq_gap")==0 and not row.get("remote_rx_error"))

    def valid_receipt(self,row):
        e = self.envelope
        v,lo,hi,mean,peak,seq,loop = (row.get(k) for k in
                ("out_mv","interval_min_mv","interval_max_mv","current_mean_ma",
                 "current_peak_ma","seq","loop"))
        return (self.compatible(row) and all(type(x) is int for x in (v,lo,hi,mean,peak,seq,loop))
                and 0 <= seq <= 65535 and 0 <= loop <= 65535
                and e.min_mv <= lo <= v <= hi <= e.max_mv
                and -self.zero_limit <= mean <= e.peak_bound_ma
                and -self.zero_limit <= peak <= e.peak_bound_ma and mean <= peak
                and (self.seq is None or (seq-self.seq)&65535==1)
                and (self.loop is None or (loop-self.loop)&65535==5))

    def _exclude(self,now_ms):
        self.excluded_ms += now_ms-self.last_ms
        self.previous = None
        if self.model is not None:
            self.model.skip_to(now_ms)

    def _estimate_model(self,now_ms,delivered,settling):
        """Trapezoid of valid mean samples, not duty.

        Receipt times approximate acquisition times. Keep transition duration
        visible; unknown latency/coverage is not a measured charge interval.
        """
        if self.charge_previous is None:
            self._exclude(now_ms)
        else:
            old,epoch,old_settling = self.charge_previous
            dt = now_ms-self.last_ms
            self.model.advance(now_ms,(old+delivered)/2,qualified=True)
            self.estimated_ms += dt
            if settling or old_settling or epoch!=self.changed_ms:
                self.transition_estimated_ms += dt
        self.charge_previous = (delivered,self.changed_ms,settling)

    def _command(self,duty,now_ms):
        if duty != self.duty:
            self.duty = duty
            self.changed_ms = now_ms
            self.previous = None
            self.settled = False
        return self.duty

    def update(self,row,now_ms,*,fixed_target_ma=0,enable=True):
        self.poll(now_ms)
        if self.fault:
            return 0
        if (not self.valid_receipt(row) or (self.seq is not None and now_ms-self.last_ms < 20)
                or type(fixed_target_ma) is not int or not 0 <= fixed_target_ma <= 3000):
            return self.stop("invalid/discontinuous mean128 receipt or envelope")
        self.seq,self.loop = row["seq"],row["loop"]
        raw = row["current_mean_ma"]
        self.settled = False
        if self.offset_ma is None:
            if abs(raw)>self.zero_limit:
                return self.stop(f"OFF baseline outside {self.zero_limit}mA")
            if self.zero_start is None:
                self.zero_start = now_ms
            self.zero.append(raw)
            if max(self.zero)-min(self.zero)>50:
                return self.stop("OFF baseline not stable")
            self._exclude(now_ms)
            self.last_ms = now_ms
            if now_ms-self.zero_start>=2000:
                self.offset_ma = round(median(self.zero))
                self.status = "OFF"
            return 0
        corrected = raw-self.offset_ma
        self.mean_ma = corrected
        settling = now_ms-self.changed_ms<SETTLE_MS
        if corrected < -DEADBAND_MA or (not settling and not self.duty and abs(corrected)>75):
            return self.stop("unexpected signed/OFF current")
        # Integrate the valid measured mean, including
        # in-flight/transition observations. Never substitute command or demand.
        delivered = max(0,corrected)
        if self.model is not None:
            if delivered>self.model.config.max_ma:
                return self.stop("model mean cap exceeded")
            self._estimate_model(now_ms,delivered,settling)
            self.target_ma = self.model.demand_ma(row["out_mv"])
        else:
            self.target_ma = fixed_target_ma
        if not enable:
            if self.duty:
                return self.stop("load enabled without acknowledged charger target")
            self.last_ms = now_ms
            self.status = "INHIBITED"
            return 0
        if settling:
            if self.model is None:
                self._exclude(now_ms)
            self.last_ms = now_ms
            self.status = "SETTLING"
            if self.target_ma==0:
                return self._command(0,now_ms)
            return self.duty
        dt = now_ms-self.last_ms
        if self.model is None:
            if self.previous is None:
                self._exclude(now_ms)
            else:
                self.estimated_ms += dt
        self.previous = delivered
        self.last_ms = now_ms
        self.settled = True
        if self.target_ma==0:
            self.status = "OFF"
            return self._command(0,now_ms)
        if now_ms-self.last_decision<DECISION_MS:
            return self.duty
        self.last_decision = now_ms
        result=feedback_step(target_ma=self.target_ma,delivered_ma=corrected,
                             full_on_ma=self.envelope.full_on_ma,duty=self.duty,
                             max_duty=self.envelope.max_duty,qualified=True,
                             deadband_ma=DEADBAND_MA,max_step=3 if self.envelope.channel == "LOAD" else 1)
        if result.stop:
            return self.stop("feedback "+result.status)
        self.status=result.status
        return self._command(result.duty,now_ms)

    def fields(self):
        return dict(feedback_demand_ma=self.target_ma,feedback_mean_corrected_ma=self.mean_ma,
                    feedback_zero_ma=self.offset_ma,feedback_status=self.status,
                    feedback_estimated_ms=self.estimated_ms,feedback_excluded_ms=self.excluded_ms,
                    feedback_transition_estimated_ms=self.transition_estimated_ms,
                    feedback_soc=None if self.model is None else self.model.soc,
                    feedback_charge_mah=None if self.model is None else self.model.charge_mas/3600,
                    feedback_effective_mv=None if self.model is None else self.model.effective_mv,
                    feedback_fault=self.fault)


class PassiveFeedbackTest:
    """Fixed current stages only; completion requires fresh settled OFF."""
    TARGETS = (500,1000,500,0)
    def __init__(self,envelope,start_ms):
        self.control=ReceiptFeedback(envelope.passive_checked(),start_ms)
        self.index=-1
        self.since=start_ms
        self.stable_since=None
        self.done=False

    def observe(self,row,now_ms):
        target=0 if self.index<0 else self.TARGETS[self.index]
        duty=self.control.update(row,now_ms,fixed_target_ma=target)
        if self.control.fault:
            return 0
        if now_ms-self.since>=20000:
            return self.control.stop("feedback stage timeout")
        if self.index<0:
            if self.control.offset_ma is not None:
                self.index,self.since=0,now_ms
            return duty
        good=(self.control.settled and self.control.mean_ma is not None
              and abs(self.control.mean_ma-target)<=75
              and (target>0 or not duty))
        if not good:
            self.stable_since=None
        elif self.stable_since is None:
            self.stable_since=now_ms
        elif now_ms-self.stable_since>=2000:
            self.stable_since=None
            self.since=now_ms
            if self.index==len(self.TARGETS)-1:
                self.done=True
                return 0
            self.index+=1
        return duty

    def fields(self):
        e=self.control.envelope
        return dict(self.control.fields(),feedback_stage=self.index+1,
                    feedback_stage_count=len(self.TARGETS),feedback_done=self.done,
                    feedback_channel=e.channel,feedback_min_mv=e.min_mv,
                    feedback_max_mv=e.max_mv,feedback_full_on_ma=e.full_on_ma,
                    feedback_peak_bound_ma=e.peak_bound_ma,feedback_max_duty=e.max_duty)


def virtual_envelope(full_on_ma, peak_bound_ma):
    """Measured same-fixture reference and independently qualified upper bound."""
    return Envelope("LOAD",8000,14500,full_on_ma,peak_bound_ma,100)
