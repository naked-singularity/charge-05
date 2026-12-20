"""Synthetic sampled experiment harness; no hardware I/O.

A caller supplies the duty primitive (e.g. the parallel module after review).
The charger is a separate object that receives synthetic terminal measurements.
"""
from dataclasses import dataclass
import math

from battery_sampled import Sample, SampledFeedback, SampledConfig
from battery_surrogate import BatteryModelConfig


@dataclass(frozen=True)
class Plant:
    peak_at_14200_ma: int = 3000
    current_limit_ma: int = 1800
    low_duty_offset: float = 0.055

    def response(self, target_mv, duty):
        d = duty/100
        fraction = min(1, d + self.low_duty_offset*math.sin(math.pi*d))
        # Simplified CC/CV terminal equilibrium with a resistive switched load.
        # It is not a model of the actual S72 regulator or heater temperature.
        mv = target_mv if not duty else min(target_mv, round(
            self.current_limit_ma*14200/(self.peak_at_14200_ma*fraction)))
        mv = max(8000, mv)
        full = round(self.peak_at_14200_ma*mv/14200)
        return mv, round(full*fraction), full


def experiment(stepper, *, seconds=180, period_ms=60, delay_ms=25,
               model_config=BatteryModelConfig(), config=SampledConfig(),
               plant=Plant(), profile=None, voltage=lambda t: 14200):
    """Return (controller, rows), all times synthetic.

    Capture 10ms at end of each period, receive before the next aperture.
    No synthetic phase input to the battery. Optional actual ChargeProfile
    is only the DUT; synthetic current_adc_sum encodes the synthetic mean.
    This is not a claim that legacy short current is valid physical mean.
    """
    if not (type(seconds) is int and 1 <= seconds <= 3600
            and type(period_ms) is int and 20 <= period_ms <= 200
            and type(delay_ms) is int and 0 <= delay_ms < period_ms-10):
        raise ValueError("invalid synthetic clock")
    fb = SampledFeedback(stepper, model_config=model_config, config=config)
    rows = []
    target = profile.start(12000,0) if profile else None
    for i, end in enumerate(range(period_ms, seconds*1000+1, period_ms)):
        now = end+delay_ms
        requested = target if profile else voltage(end)
        mv, mean, full = plant.response(requested, fb.duty)
        s = Sample(i & 65535,end-10,end,mv,mean,fb.duty,full,full,True,True)
        duty = fb.step(s,now)
        if profile and not fb.fault:
            target = profile.observe(dict(out_mv=mv,interval_min_mv=mv,
                interval_max_mv=mv,current_adc_sum=2048+round(mean*83.75/1000)),
                now,True,tail_allowed=True)
        rows.append(dict(end_ms=end,receipt_ms=now,voltage_mv=mv,
                         mean_ma=mean,demand_ma=fb.demand_ma,duty=duty,
                         soc=fb.model.soc,status=fb.status,fault=fb.fault,
                         charger_state=profile.state if profile else None,
                         measured_ms=fb.measured_ms,estimated_ms=fb.estimated_ms,
                         excluded_ms=fb.excluded_ms))
        if fb.fault:
            break
    fb.close()
    return fb,rows
