"""Offline feedback regression; discovered by existing test_uart*.py CI."""
from dataclasses import replace
import io
import math
import unittest

from battery_feedback import (Feedback, FeedbackConfig, Window, read_windows,
                              run_offline, simulate_window)
from battery_surrogate import BatteryModelConfig


class FeedbackTest(unittest.TestCase):
    def tick(self, fb, v=14200, peak=3000):
        w = simulate_window(fb.last_ms, v, fb.duty, peak)
        fb.step(w, w.end_ms)
        return w

    def test_onset_and_voltage_change(self):
        fb = Feedback()
        self.tick(fb, 11999)
        self.assertEqual(fb.duty, 0)
        self.assertEqual(fb.model.soc, 0)
        self.tick(fb, 13000)
        self.assertGreater(fb.duty, 0)
        self.assertEqual(fb.model.soc, 0)
        self.tick(fb, 11000)
        self.assertEqual(fb.duty, 0)
        self.assertGreater(fb.model.soc, 0)
        self.tick(fb, 11000)
        self.assertEqual(fb.duty, 0)
        self.assertIsNone(fb.fault)

    def test_nonlinear_taper_and_integral(self):
        fb = Feedback()
        integral = 0
        errors = []
        for i in range(1500):
            w = self.tick(fb)
            integral += w.mean_ma * .1
            if 30 <= i < 100:
                errors.append(abs(fb.demand_ma-w.mean_ma))
            self.assertIsNone(fb.fault)
        self.assertAlmostEqual(fb.model.charge_mas, min(integral, 108000), places=6)
        self.assertLess(max(errors), 100)
        self.assertGreater(fb.model.soc, .95)
        self.assertLess(fb.demand_ma, 100)
        self.assertLess(fb.duty, 5)
        self.tick(fb, 13800)
        self.assertEqual(fb.duty, 0)

    def test_saturation_and_recovery(self):
        fb = Feedback(config=FeedbackConfig(max_duty=30))
        for _ in range(20):
            self.tick(fb, peak=1500)
        self.assertEqual(fb.duty, 30)
        self.assertTrue(fb.saturated)
        self.assertLess(fb.model.soc, .02)
        self.tick(fb, 11000, 1500)
        self.assertEqual(fb.duty, 0)
        self.assertFalse(fb.saturated)
        self.tick(fb, 13500, 1500)
        self.assertGreater(fb.duty, 0)

    def test_quantized_duty_and_slew(self):
        fb = Feedback(config=FeedbackConfig(slew_pp=3))
        for _ in range(200):
            before = fb.duty
            self.tick(fb)
            self.assertIs(type(fb.duty), int)
            self.assertLessEqual(abs(fb.duty-before), 3)
            self.assertIsNone(fb.fault)

    def test_watchdog_and_latched_fault(self):
        fb = Feedback()
        self.assertEqual(fb.poll(251), 0)
        self.assertIsNotNone(fb.fault)
        self.assertEqual(fb.model.soc, 0)
        fb = Feedback()
        self.tick(fb)
        self.assertGreater(fb.poll(350), 0)
        self.assertEqual(fb.poll(351), 0)
        self.assertEqual(fb.step(simulate_window(100, 14200, 0), 351), 0)
        self.assertEqual(fb.model.soc, 0)

    def test_bad_windows_fail_closed(self):
        for patch in (dict(qualified=False), dict(guard_ok=False),
                      dict(start_ms=101), dict(end_ms=100), dict(end_ms=401),
                      dict(applied_duty=0), dict(vout_mv=14201),
                      dict(mean_ma=math.nan), dict(mean_ma=math.inf),
                      dict(mean_ma=-1), dict(mean_ma=3001), dict(mean_ma=True),
                      dict(peak_bound_ma=10001), dict(peak_bound_ma=8000),
                      dict(peak_bound_ma=1), dict(qualified=1)):
            with self.subTest(patch=patch):
                fb = Feedback()
                self.tick(fb)
                w = replace(simulate_window(100,14200,fb.duty), **patch)
                self.assertEqual(fb.step(w, 200), 0)
                self.assertIsNotNone(fb.fault)
                self.assertEqual(fb.model.soc, 0)
                self.assertEqual(fb.last_ms, 100)

    def test_duplicate_and_future(self):
        fb = Feedback()
        w = self.tick(fb)
        self.assertEqual(fb.step(w, 100), 0)
        self.assertIsNotNone(fb.fault)
        fb = Feedback()
        self.assertEqual(fb.step(simulate_window(0,14200,0), 99), 0)
        self.assertIsNotNone(fb.fault)

    def test_peak_limit_at_low_duty(self):
        fb = Feedback(config=FeedbackConfig(max_peak_ma=2500))
        self.assertEqual(fb.step(Window(0,100,13000,0,0,3000,True,True),100),0)
        self.assertIsNotNone(fb.fault)

    def test_replay_and_divergence(self):
        source = io.StringIO("start_ms,end_ms,vout_mv,mean_ma,applied_duty,peak_bound_ma,qualified,guard_ok\n"
                             "0,100,13000,0,0,3000,1,1\n"
                             "100,200,13000,340,10,3000,1,1\n"
                             "200,300,13000,0,0,3000,1,1\n")
        fb = Feedback()
        rows = list(run_offline(fb, read_windows(source)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][4], 10)
        self.assertEqual(rows[1][4], 20)
        self.assertAlmostEqual(fb.model.charge_mas, 34)
        self.assertEqual(rows[2][4], 0)
        self.assertTrue(rows[2][-1])

    def test_initial_soc_and_charge_speed(self):
        fb = Feedback(initial_soc_permille=600)
        self.assertAlmostEqual(fb.model.soc, .6)
        self.tick(fb, 13000)
        self.assertEqual(fb.duty, 0)
        self.tick(fb, 13500)
        self.assertGreater(fb.duty, 0)
        with self.assertRaises(ValueError):
            Feedback(initial_soc_permille=1001)
        fast = Feedback(model_config=BatteryModelConfig(capacity_mah=10))
        slow = Feedback(model_config=BatteryModelConfig(capacity_mah=100))
        for _ in range(100):
            self.tick(fast)
            self.tick(slow)
        self.assertGreater(fast.model.soc, slow.model.soc * 5)

    def test_observed_replay_has_no_actuator(self):
        fb = Feedback(observe_only=True)
        windows = [Window(0,100,13000,0,0,3000,True,True),
                   Window(100,200,13000,1500,50,3000,True,True),
                   Window(200,300,13000,2400,80,3000,True,True)]
        rows = list(run_offline(fb, windows))
        self.assertIsNone(fb.fault)
        self.assertTrue(fb.closed)
        self.assertAlmostEqual(fb.model.charge_mas, 390)
        self.assertTrue(all(r[4] is None and r[8] == "observed-replay" for r in rows))
        self.assertEqual(fb.duty, 0)
        self.assertEqual(fb.step(simulate_window(300,14200,0),400),0)

    def test_record_and_exact_replay(self):
        from battery_feedback import WINDOW_FIELDS
        import csv
        fb = Feedback()
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(WINDOW_FIELDS)
        windows = (simulate_window(t*100,14200,fb.duty) for t in range(100))
        original = list(run_offline(fb, windows, record=writer))
        self.assertTrue(fb.closed)
        self.assertEqual(fb.duty, 0)
        stream.seek(0)
        repeated = list(run_offline(Feedback(), read_windows(stream)))
        self.assertEqual(original, repeated)

    def test_bad_or_empty_source_closes(self):
        fb = Feedback()
        with self.assertRaises(ValueError):
            list(run_offline(fb, read_windows(io.StringIO("current_ma\n300\n"))))
        self.assertTrue(fb.closed)
        self.assertTrue(fb.fault)
        self.assertEqual(fb.duty, 0)
        fb = Feedback()
        self.assertEqual(list(run_offline(fb, [])), [])
        self.assertTrue(fb.fault)
        self.assertTrue(fb.closed)
        self.assertEqual(fb.duty, 0)

    def test_changing_plant_and_voltage(self):
        fb = Feedback()
        for i in range(250):
            v = 13500 if i < 100 else 14200
            peak = 2200 if i < 150 else 2900
            self.tick(fb, v, peak)
            self.assertIsNone(fb.fault)
        self.assertGreater(fb.model.soc, .3)
        self.tick(fb, 10500)
        self.assertEqual(fb.duty, 0)

    def test_config_and_full_state(self):
        for params in (dict(max_duty=0), dict(max_peak_ma=10001),
                       dict(max_power_uw=105000001), dict(max_mv=14500),
                       dict(deadband_ma=0), dict(slew_pp=True)):
            with self.assertRaises(ValueError):
                FeedbackConfig(**params)
        fb = Feedback(model_config=BatteryModelConfig(capacity_mah=1))
        fb.model.charge_mas = 3600
        self.tick(fb, 14200)
        self.assertEqual(fb.model.soc, 1)
        self.assertEqual(fb.demand_ma, 0)
        self.assertEqual(fb.duty, 0)


if __name__ == "__main__":
    unittest.main()
