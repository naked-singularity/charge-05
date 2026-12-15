"""Independent accelerated charge-only virtual battery, offline until PWM qualification.

No dependencies on ChargeProfile, GPIO, UART or charger phase. Effective
acceptance voltage is a simplified state, NOT a measured battery OCV.
Never integrate requested duty or instantaneous ACS samples as delivered charge.
"""
from dataclasses import dataclass
import argparse
import csv
import math
import sys


@dataclass(frozen=True)
class BatteryModelConfig:
    start_mv: int = 12000
    full_mv: int = 14200
    resistance_mohm: int = 550
    capacity_mah: int = 30
    max_ma: int = 3000

    def __post_init__(self):
        if any(type(v) is not int for v in vars(self).values()):
            raise ValueError("model configuration requires integers")
        if not (10000 <= self.start_mv < self.full_mv <= 14200
                and 100 <= self.resistance_mohm <= 5000
                and 1 <= self.capacity_mah <= 1000
                and 1 <= self.max_ma <= 3000):
            raise ValueError("model outside one-channel bench candidate bounds")


class BatterySurrogate:
    def __init__(self, config=BatteryModelConfig()):
        self.config = config
        self.charge_mas = 0.0  # mA*s, not Ah
        self.last_ms = None

    @property
    def soc(self):
        return self.charge_mas / (self.config.capacity_mah * 3600)

    @property
    def effective_mv(self):
        c = self.config
        return c.start_mv + (c.full_mv-c.start_mv)*self.soc

    def demand_ma(self, vout_mv):
        if type(vout_mv) is not int or not 8000 <= vout_mv <= 14500:
            raise ValueError("invalid surrogate voltage")
        c = self.config
        return min(c.max_ma, max(0, round((vout_mv-self.effective_mv)*1000/c.resistance_mohm)))

    def skip_to(self, now_ms):
        """Explicitly discard unobserved time without asserting zero current.
        The sampled adapter reports excluded duration separately.
        """
        if (type(now_ms) is not int or now_ms < 0
                or self.last_ms is not None and now_ms < self.last_ms):
            raise ValueError("invalid surrogate time anchor")
        self.last_ms = now_ms

    def advance(self, now_ms, delivered_mean_ma, *, qualified=False):
        """Integrate only an explicitly qualified interval mean from external
        measurement, or an ideal simulated plant in the offline preview.
        First observation establishes time origin. Missing/late/invalid input
        raises, and never advances charge or silently credits the interval.
        """
        if (qualified is not True or type(now_ms) is not int or now_ms < 0
                or type(delivered_mean_ma) not in (int,float)
                or not math.isfinite(delivered_mean_ma)
                or not 0 <= delivered_mean_ma <= self.config.max_ma):
            raise ValueError("qualified interval mean current required")
        if self.last_ms is not None:
            dt = now_ms-self.last_ms
            if not 0 < dt <= 250:
                raise ValueError("surrogate sample gap")
            self.charge_mas = min(self.config.capacity_mah*3600,
                                  self.charge_mas + delivered_mean_ma*dt/1000)
        self.last_ms = now_ms


def preview(vout_mv=14200, seconds=120, config=BatteryModelConfig()):
    """Ideal-current offline simulation; no physical I/O or charger policy."""
    if type(seconds) is not int or not 1 <= seconds <= 3600:
        raise ValueError("preview duration must be 1..3600 s")
    model = BatterySurrogate(config)
    model.advance(0, 0, qualified=True)
    for tick in range(seconds*10+1):
        if tick:
            model.advance(tick*100, current, qualified=True)
        current = model.demand_ma(vout_mv)
        if tick%10 == 0:
            yield (tick//10, vout_mv, round(model.effective_mv),
                   round(model.soc*100,3), current, round(model.charge_mas/3600,5))


def main():
    ap=argparse.ArgumentParser(description="Offline ideal battery-surrogate preview (no GPIO/UART)")
    ap.add_argument("--voltage-mv", type=int, default=14200)
    ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--capacity-mah", type=int, default=30)
    args=ap.parse_args()
    try:
        config=BatteryModelConfig(capacity_mah=args.capacity_mah)
        config_model=BatterySurrogate(config)
        config_model.demand_ma(args.voltage_mv)
        if not 1 <= args.seconds <= 3600:
            raise ValueError("preview duration must be 1..3600 s")
    except ValueError as exc:
        ap.error(str(exc))
    writer=csv.writer(sys.stdout)
    writer.writerow(("time_s","vout_mv","effective_mv","virtual_soc_pct","ideal_demand_ma","virtual_charge_mah"))
    writer.writerows(preview(args.voltage_mv,args.seconds,config))


if __name__ == "__main__":
    main()
