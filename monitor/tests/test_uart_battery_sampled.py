"""Sampled adapter contract tests. The stepper below is a test double only."""
from dataclasses import dataclass, replace
import unittest

from battery_sampled import Sample, SampledConfig, SampledFeedback
from battery_sampled_sim import Plant, experiment
from battery_surrogate import BatteryModelConfig
from charge_profile import ChargeProfile, ProfileConfig


@dataclass
class Decision:
    duty: int
    status: str
    stop: bool = False


def stepper(*, target_ma, delivered_ma, full_on_ma, duty, max_duty,
            qualified, deadband_ma, max_step):
    # Synthetic deterministic double of the keyword contract. No hardware use.
    assert qualified
    error = target_ma-delivered_ma
    if abs(error) <= deadband_ma:
        return Decision(duty,"HOLD")
    if duty == 1 and error < -deadband_ma:
        return Decision(0,"BELOW_MINIMUM",True)
    if duty == max_duty and error > 0:
        return Decision(duty,"SATURATED")
    delta = min(max_step,max(1,round(abs(error)*100/full_on_ma)))
    return Decision(max(1 if duty > 1 and error < 0 else 0,
                        min(max_duty,duty+(delta if error>0 else -delta))),"ADJUST")


def sample(seq, end, duty, mean=0, v=13000):
    return Sample(seq,end-10,end,v,mean,duty,3000,2800,True,True)


class SampledTest(unittest.TestCase):
    def test_delay_and_accounting(self):
        fb = SampledFeedback(stepper, config=SampledConfig(settle_ms=0,max_step=5))
        self.assertEqual(fb.step(sample(65535,60,0),80),5)
        # An older frame still in flight after command; exclude, don't change.
        self.assertEqual(fb.step(sample(0,75,0),90),5)
        self.assertEqual(fb.step(sample(1,120,5,150),145),5)
        self.assertEqual(fb.step(sample(2,180,5,180),205),5)
        self.assertEqual((fb.measured_ms,fb.estimated_ms,fb.excluded_ms),(30,50,100))
        self.assertAlmostEqual(fb.model.charge_mas, .01*(150+180)+.05*165)
        self.assertEqual(fb.measured_ms+fb.estimated_ms+fb.excluded_ms,180)
        self.assertIsNone(fb.fault)

    def test_settling_and_decision_cadence(self):
        fb = SampledFeedback(stepper)
        for seq,end in enumerate(range(60,601,60)):
            before=fb.duty
            fb.step(sample(seq,end,before,20*before),end+25)
            if end in (60,180,240,300,360):
                self.assertEqual(before,fb.duty)
            self.assertIsNone(fb.fault)
        self.assertGreater(fb.measured_ms,0)
        self.assertGreater(fb.estimated_ms,0)
        self.assertGreater(fb.excluded_ms,0)
        self.assertEqual(fb.measured_ms+fb.estimated_ms+fb.excluded_ms,600)

    def test_zero_demand_overrides_cadence(self):
        fb=SampledFeedback(stepper,config=SampledConfig(settle_ms=0,max_step=5))
        fb.step(sample(0,60,0),85)
        self.assertEqual(fb.duty,5)
        self.assertEqual(fb.step(sample(1,120,5,150,11000),145),0)
        self.assertIsNone(fb.fault)

    def test_wrong_command_or_crossing_fault(self):
        for s in (sample(1,120,0),sample(1,90,5,150)):
            fb=SampledFeedback(stepper,config=SampledConfig(settle_ms=0,max_step=5))
            fb.step(sample(0,60,0),85)
            self.assertEqual(fb.step(s,145),0)
            self.assertTrue(fb.fault)

    def test_invalid_samples(self):
        for patch in (dict(seq=2),dict(start_ms=50),dict(end_ms=400),
                      dict(mean_ma=-1),dict(mean_ma=3001),dict(mean_ma=True),
                      dict(qualified=False),dict(guard_ok=False),
                      dict(peak_bound_ma=9000),dict(full_on_ma=0),
                      dict(vout_mv=14201),dict(applied_duty=0)):
            with self.subTest(patch=patch):
                fb=SampledFeedback(stepper,config=SampledConfig(settle_ms=0,max_step=5))
                fb.step(sample(0,60,0),85)
                self.assertEqual(fb.step(replace(sample(1,120,5,150),**patch),145),0)
                self.assertTrue(fb.fault)
                self.assertEqual(fb.model.soc,0)

    def test_watchdog_and_closed(self):
        fb=SampledFeedback(stepper,config=SampledConfig(settle_ms=0,max_step=5))
        self.assertEqual(fb.poll(251),0)
        self.assertTrue(fb.fault)
        self.assertEqual(fb.step(sample(0,260,0),265),0)
        fb=SampledFeedback(stepper,config=SampledConfig(settle_ms=0,max_step=5))
        fb.step(sample(0,60,0),85)
        self.assertEqual(fb.poll(310),5)
        self.assertEqual(fb.poll(311),0)
        fb.close()
        self.assertEqual(fb.poll(320),0)

    def test_stepper_errors_and_low_floor(self):
        for bad in (lambda **kw: Decision(100,"bad"),
                    lambda **kw: Decision(0,"BELOW_MINIMUM",True),
                    lambda **kw: None):
            fb=SampledFeedback(bad,config=SampledConfig(settle_ms=0,max_step=5))
            self.assertEqual(fb.step(sample(0,60,0),85),0)
            self.assertTrue(fb.fault)
            self.assertEqual(fb.poll(100),0)

    def test_skip_does_not_credit_charge(self):
        fb=SampledFeedback(stepper)
        fb.step(sample(0,60,0),85)
        self.assertEqual(fb.excluded_ms,60)
        self.assertEqual(fb.model.charge_mas,0)
        with self.assertRaises(ValueError):
            fb.model.skip_to(59)

    def test_interaction_with_current_limited_plant(self):
        fb,rows=experiment(stepper,seconds=180)
        self.assertIsNone(fb.fault)
        self.assertTrue(any(r["voltage_mv"]<14200 and r["duty"]>0 for r in rows))
        self.assertGreater(fb.model.soc,.8)
        self.assertTrue(all(r["mean_ma"]<=1801 for r in rows))
        self.assertEqual(fb.measured_ms+fb.estimated_ms+fb.excluded_ms,rows[-1]["end_ms"])
        self.assertGreater(fb.excluded_ms,0)
        self.assertEqual(fb.duty,0)

    def test_saturation_does_not_fake_charge(self):
        fb,rows=experiment(stepper,seconds=20,config=SampledConfig(max_duty=10))
        self.assertIsNone(fb.fault)
        self.assertTrue(any(r["status"]=="SATURATED" for r in rows))
        self.assertLess(fb.model.soc,.1)
        self.assertGreater(rows[-1]["demand_ma"],rows[-1]["mean_ma"])

    def test_real_profile_is_dut_not_controller_input(self):
        profile=ChargeProfile(ProfileConfig.bench(),bench=True)
        fb,rows=experiment(stepper,seconds=210,profile=profile)
        self.assertIsNone(fb.fault)
        states={r["charger_state"] for r in rows}
        self.assertIn("BULK",states)
        self.assertIn("ABSORPTION",states)
        self.assertIn("FLOAT",states)
        # If charger lowers voltage, zero demand follows voltage/SOC, not state.
        self.assertEqual(rows[-1]["duty"],0)
        self.assertGreater(fb.model.soc,.7)

    def test_conservative_step_under_source_current_limit(self):
        slow,rs=experiment(stepper,seconds=180,plant=Plant(current_limit_ma=1000))
        fast,rf=experiment(stepper,seconds=180,
                           plant=Plant(current_limit_ma=1000),
                           config=SampledConfig(max_step=5))
        self.assertIsNone(slow.fault)
        self.assertIsNone(fast.fault)
        self.assertGreater(slow.model.soc,fast.model.soc+.2)
        self.assertLess(slow.excluded_ms,fast.excluded_ms)
        self.assertGreater(max(r["mean_ma"] for r in rs),900)

    def test_clock_and_config(self):
        for kw in (dict(decision_ms=249),dict(max_peak_ma=10001),
                   dict(max_power_uw=105000001),dict(settle_ms=-1)):
            with self.assertRaises(ValueError):
                SampledConfig(**kw)
        with self.assertRaises(ValueError):
            experiment(stepper,period_ms=60,delay_ms=50)


if __name__=="__main__":
    unittest.main()
