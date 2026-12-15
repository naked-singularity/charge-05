import unittest
import tempfile
from pathlib import Path
from charge_profile import BatteryReading, ChargeProfile, ProfileConfig

def sample(mv=14200, raw=2132, lo=None, hi=None):
    return dict(out_mv=mv,current_adc_sum=raw,
                interval_min_mv=mv if lo is None else lo,
                interval_max_mv=mv if hi is None else hi)

class ProfileTest(unittest.TestCase):
    def test_guided_start_rejects_early_load_and_two_at_once(self):
        p=ChargeProfile(ProfileConfig.bench(),bench=True,guided_start=True)
        self.assertEqual(p.start(8933,0),10000)
        with self.assertRaisesRegex(ValueError,"unexpected current with loads OFF"):
            p.observe(sample(9000,raw=2450),100,False)
        p=ChargeProfile(ProfileConfig.bench(),bench=True,guided_start=True)
        p.start(8933,0)
        for t in range(100,1200,100): p.observe(sample(10000,raw=2048),t,True)
        self.assertEqual(p.start_phase,"ONE")
        with self.assertRaisesRegex(ValueError,"unexpected single-channel current"):
            p.observe(sample(10000,raw=2517),1200,True)

    def test_guided_start_timeout_and_voltage_guard(self):
        p=ChargeProfile(ProfileConfig.bench(),bench=True,guided_start=True)
        p.start(8933,0)
        with self.assertRaisesRegex(ValueError,"voltage excursion"):
            p.observe(sample(10400,raw=2048),100,True)
        for t in range(200,45000,200): p.observe(sample(9500,raw=2048),t,True)
        with self.assertRaisesRegex(ValueError,"START timeout"):
            p.observe(sample(9500,raw=2048),45000,True)

    def test_future_battery_policy_requires_net_current_and_voltage(self):
        cfg=ProfileConfig(bulk_ms=200,abs_min_ms=200,tail_ma=500,tail_ms=200,
                          abs_valid_ms=3000,abs_wall_ms=4000)
        p=ChargeProfile(cfg,battery=True)
        def battery(v=14200,ma=1000,valid=True,permitted=True):
            return BatteryReading(v,v,v,ma,valid,permitted)
        with self.assertRaises(ValueError): p.start(8933,0)
        p.start(8933,0,battery_sample=battery(12000))
        for t in (100,200,300):
            p.observe(sample(14300,raw=2350),t,True,battery_sample=battery())
        self.assertEqual(p.state,"ABSORPTION")
        for t in (400,500,600):
            p.observe(sample(14300,raw=2350),t,True,battery_sample=battery())
        self.assertEqual(p.qualified_ms,200)
        # Local branch current falls, but another charger supplies the bank.
        for t in (700,800,900,1000):
            p.observe(sample(14300,raw=2048),t,True,battery_sample=battery(ma=3000))
        self.assertEqual((p.state,p.tail_elapsed_ms),("ABSORPTION",0))
        with self.assertRaises(ValueError):
            p.observe(sample(),1100,True)
        with self.assertRaises(ValueError):
            p.observe(sample(),1100,True,battery_sample=battery(permitted=False))
        with self.assertRaises(ValueError):
            p.observe(sample(),1100,True,battery_sample=battery(valid=False))
        p.observe(sample(14300,raw=2048),1100,True,battery_sample=battery(ma=-1))
        self.assertEqual(p.tail_elapsed_ms,0)
        for t in (1200,1300,1400):
            p.observe(sample(14300,raw=2048),t,True,battery_sample=battery(ma=300))
        self.assertEqual((p.state,p.reason),("FLOAT","ABS_TAIL"))

    def test_bench_default_timing_with_two_one_zero_strips(self):
        p=ChargeProfile(ProfileConfig.bench(),bench=True)
        p.start(8933,0)
        for t in range(200,20001,200):
            p.observe(sample(13400,raw=2600),t,True)
        self.assertEqual((p.state,p.qualified_ms),("BULK",0))
        for t in range(20200,30401,200):
            p.observe(sample(raw=2350),t,True)
        self.assertEqual(p.state,"ABSORPTION")
        start=p.entered_ms
        for t in range(start+200,start+20201,200):
            p.observe(sample(raw=2350),t,True)
        self.assertEqual(p.qualified_ms,20000)
        for t in range(start+20400,start+30401,200):
            p.observe(sample(raw=2048),t,True)
        self.assertEqual((p.state,p.reason),("FLOAT","ABS_TAIL"))

    def test_bench_tail_requires_minimum_and_continuous_low_current(self):
        p=ChargeProfile(ProfileConfig.bench(bulk_ms=200,abs_min_ms=300,
                         tail_ms=300,abs_valid_ms=3000,abs_wall_ms=4000),bench=True)
        p.start(8933,0)
        for t in (100,200,300): p.observe(sample(13300,raw=2600),t,True)
        self.assertEqual(p.state,"BULK")
        for t in (400,500,600): p.observe(sample(raw=2350),t,True)
        self.assertEqual(p.state,"ABSORPTION")
        for t in (700,800,900,1000,1100): p.observe(sample(raw=2048),t,True)
        self.assertEqual(p.qualified_ms,0)
        self.assertEqual(p.tail_elapsed_ms,0)
        for t in (1200,1300,1400,1500): p.observe(sample(raw=2350),t,True)
        self.assertEqual(p.qualified_ms,300)
        self.assertEqual(p.tail_elapsed_ms,0)
        for t in (1600,1700,1800): p.observe(sample(raw=2048),t,True)
        self.assertEqual(p.tail_elapsed_ms,200)
        p.observe(sample(raw=2350),1900,True)
        self.assertEqual(p.tail_elapsed_ms,0)
        p.observe(sample(raw=2048),2000,True)
        p.observe(sample(raw=2048,lo=14149),2100,True)
        self.assertEqual(p.tail_elapsed_ms,0)
        for t in (2200,2300,2400,2500): p.observe(sample(raw=2048),t,True)
        self.assertEqual((p.state,p.reason,p.target_mv),("FLOAT","ABS_TAIL",13600))
        self.assertFalse(p.fields()["charge_timeout"])

    def test_bench_timeout_and_no_unqualified_tail_source(self):
        cfg=ProfileConfig.bench(bulk_ms=200,abs_min_ms=100,tail_ms=200,
                                abs_valid_ms=600,abs_wall_ms=800,bulk_wall_ms=1000)
        with self.assertRaises(ValueError): ChargeProfile(cfg)
        p=ChargeProfile(cfg,bench=True)
        p.start(8933,0)
        for t in range(100,1000,100): p.observe(sample(13000),t,True)
        with self.assertRaisesRegex(ValueError,"Bulk timeout"): p.observe(sample(13000),1000,True)
        p=ChargeProfile(cfg,bench=True)
        p.start(8933,0)
        for t in (100,200,300): p.observe(sample(raw=2350),t,True)
        for t in (400,500,600,700,800,900,1000): p.observe(sample(raw=2350),t,True)
        self.assertEqual((p.state,p.reason),("FLOAT","ABS_TIMEOUT"))
        self.assertTrue(p.fields()["charge_timeout"])

    def test_display_counters_and_pause_reasons(self):
        p=ChargeProfile(ProfileConfig(bulk_ms=200,abs_valid_ms=500,abs_wall_ms=1000))
        p.start(8933,0)
        p.observe(sample(13000),100,True)
        self.assertEqual(p.fields()['charge_goal_s'],.2)
        self.assertEqual(p.fields()['charge_condition'],'voltage outside absorption band')
        for t in (200,300,400): p.observe(sample(),t,True)
        self.assertEqual(p.state,'ABSORPTION')
        self.assertEqual(p.fields()['charge_wall_limit_s'],1)
        p.observe(sample(),500,True)
        p.observe(sample(),600,True)
        self.assertEqual(p.fields()['charge_condition'],'counting')
        self.assertEqual(p.fields()['charge_valid_s'],.1)
        p.observe(sample(raw=2048),700,True)
        self.assertEqual(p.fields()['charge_valid_s'],.1)
        self.assertEqual(p.fields()['charge_condition'],'own current below qualification threshold')
        self.assertEqual(p.fields()['charge_wall_s'],.3)

    def test_local_configuration_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'profile.json'
            p.write_text('{"float_mv": 13800, "abs_valid_ms": 600000, "abs_wall_ms": 720000}')
            cfg=ProfileConfig.from_json(p)
            self.assertEqual((cfg.float_mv,cfg.abs_valid_ms),(13800,600000))
            for bad in ('{"unknown":1}', '{"abs_mv":14500}', '{"rebulk_ms":true}', '{"abs_wall_ms":1}', '[]', '{"float_mv": 13600.0}'):
                p.write_text(bad)
                with self.assertRaises(ValueError): ProfileConfig.from_json(p)

    def test_timing_qualification_and_rebulk(self):
        p=ChargeProfile(ProfileConfig(bulk_ms=300,abs_valid_ms=400,
                                      abs_wall_ms=1600,rebulk_ms=300))
        self.assertEqual(p.start(8933,0),14200)
        for t in (100,200,300): p.observe(sample(),t,True)
        self.assertEqual(p.state,"BULK")
        p.observe(sample(lo=14149),400,True)
        for t in (500,600,700,800): p.observe(sample(),t,True)
        self.assertEqual(p.state,"ABSORPTION")
        for t in (900,1000,1100): p.observe(sample(),t,True)
        self.assertEqual(p.qualified_ms,200)
        for t in (1200,1300): p.observe(sample(raw=2048),t,True)
        self.assertEqual(p.qualified_ms,200)
        for t in (1400,1500,1600): p.observe(sample(),t,True)
        self.assertEqual((p.state,p.target_mv,p.reason),("FLOAT",13600,"ABS_COMPLETE"))
        for t in (1700,1800,1900): p.observe(sample(12800),t,True)
        p.observe(sample(12800,hi=12801),2000,True)
        for t in (2100,2200,2300,2400): p.observe(sample(12800),t,True)
        self.assertEqual((p.state,p.target_mv),("BULK",14200))

    def test_timeout_not_completion_and_no_credit_without_ack(self):
        p=ChargeProfile(ProfileConfig(bulk_ms=200,abs_valid_ms=200,abs_wall_ms=500))
        p.start(12000,0)
        for t in (100,200,300): p.observe(sample(),t,False)
        self.assertEqual(p.qualified_ms,0)
        for t in (400,500,600): p.observe(sample(raw=2048),t,True)
        self.assertEqual(p.state,"ABSORPTION")
        for t in (700,800,900,1000,1100): p.observe(sample(raw=2048),t,True)
        self.assertEqual((p.state,p.reason),("FLOAT","ABS_TIMEOUT"))
        self.assertTrue(p.fields()["charge_timeout"])

    def test_reset_start_and_invalid_timing(self):
        p=ChargeProfile()
        self.assertEqual(p.start(13400,0),13600)
        with self.assertRaises(ValueError): p.start(12000,1)
        with self.assertRaises(ValueError): p.observe(sample(13600),251,True)
        with self.assertRaises(ValueError): p.observe(sample(13600),-1,True)
        with self.assertRaises(ValueError): p.observe(sample(raw=65535),100,True)
        with self.assertRaises(ValueError): ProfileConfig(abs_mv=14500)
        with self.assertRaises(ValueError): ProfileConfig(abs_wall_ms=1)

    def test_real_default_intervals(self):
        p=ChargeProfile()
        p.start(8933,0)
        for t in range(200,10201,200): p.observe(sample(),t,True)
        self.assertEqual(p.state,"ABSORPTION")
        start=p.entered_ms
        for t in range(start+200,start+7200201,200): p.observe(sample(),t,True)
        self.assertEqual((p.state,p.reason),("FLOAT","ABS_COMPLETE"))
        start=p.entered_ms
        for t in range(start+200,start+60201,200): p.observe(sample(12800),t,True)
        self.assertEqual(p.state,"BULK")
