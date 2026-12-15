"""Offline single-channel mean-current feedback primitive.

No GPIO, UART, charger-state, or battery-model dependency. A caller must
qualify the current measurement and instantaneous full-on load envelope,
enforce leases/STOP, and explicitly authorize a new run after abort.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class DutyStep:
    duty: int
    status: str
    stop: bool = False


def feedback_step(*, target_ma, delivered_ma, full_on_ma, duty,
                  max_duty, qualified, deadband_ma=50, max_step=5):
    """One bounded correction using an already settled, zero-corrected mean.

    Call at most once per settled measurement window (candidate >=250ms).
    full_on_ma is a measured same-load reference, not a peak limit or
    predicted current at an unqualified voltage. max_duty is caller's
    authorized ceiling, not a substitute for instantaneous protection.
    No hidden integral, fixed duty correction, or repeated OFF/ON dither.
    """
    if type(target_ma) is int and target_ma == 0:
        return DutyStep(0, "OFF")
    args=(target_ma,delivered_ma,full_on_ma,duty,max_duty,deadband_ma,max_step)
    if (qualified is not True or any(type(v) is not int for v in args)
            or not 0 < target_ma <= 10000
            or not 0 < full_on_ma <= 10000
            or not 0 <= duty <= max_duty <= 100
            or not 1 <= deadband_ma <= 300
            or not 1 <= max_step <= 10
            or not -deadband_ma <= delivered_ma <= 10000):
        return DutyStep(0,"INVALID",True)
    error=target_ma-max(0,delivered_ma)
    if abs(error)<=deadband_ma:
        return DutyStep(duty,"HOLD")
    # If the smallest positive command is already too large, report
    # limitation; do not oscillate between zero and one percent.
    if duty==1 and error < -deadband_ma:
        return DutyStep(0,"BELOW_MINIMUM",True)
    if error>0 and duty==max_duty:
        return DutyStep(duty,"SATURATED")
    step=min(max_step,max(1,round(abs(error)*100/full_on_ma)))
    next_duty=max(0,min(max_duty,duty+(step if error>0 else -step)))
    # Approach minimum through 1% rather than crossing OFF and dithering.
    if duty>1 and error<0:
        next_duty=max(1,next_duty)
    return DutyStep(next_duty,"ADJUST")
