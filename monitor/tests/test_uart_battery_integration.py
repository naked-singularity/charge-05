"""Host-only regression: passive integration, common regulator, no physical I/O."""
import unittest
from dataclasses import replace

from battery_receipt_feedback import Envelope, ReceiptFeedback, PassiveFeedbackTest, PASSIVE_A
from battery_surrogate import BatteryModelConfig, BatterySurrogate
from load_fixture import Fixture, OFF, A, B, BOTH
from uart_remote import Remote
from test_uart_load_fixture import sample


def measured(n, mv=8900, duty=0, *, short=None, offset=38, full=2750):
    # Nonlinear illustrative transfer; short can be any instantaneous sample.
    import math
    d=duty/100
    avg=round(full*(d+.055*math.sin(math.pi*d)))+offset
    peak=full+offset if duty else offset+10
    row=sample(mv, peak if short is None and duty else offset if short is None else short)
    row.update(seq=n&65535,loop=(5*n)&65535,current_acquisition="mean128-10ms-v1",
               current_mean_valid=True,current_mean_ma=avg,current_peak_ma=peak,
               current_mean_window_us=9997,current_mean_samples=128)
    return row


class PWM:
    hz=500
    def __init__(self):
        self.writes=[]
    def set(self,duty):
        self.writes.append(duty)


class SingleFixtureTest(unittest.TestCase):
    def setUp(self):
        self.pwm=PWM()
        self.fx=Fixture(lambda *_:None,pwm=self.pwm,single=True)
        self.r=Remote(lambda _:True,fixture=self.fx)
        self.owner=object()

    def test_shared_load_quantization_and_legacy_guards(self):
        self.assertTrue(self.r.observe(measured(0),0)['fixture_single'])
        for command in (b'FIXTURE A 100 0',b'FIXTURE BOTH 100 0',b'FIXTURE LOAD 25 0',
                        b'PROFILE GPIO',b'FEEDBACKTEST',b'PWMTEST'):
            self.r.command(self.owner,command,0)
            self.assertFalse(self.pwm.writes,command)
            self.assertIsNone(self.r.owner,command)
            self.assertIsNone(self.r.feedback_test,command)
            self.assertIsNone(self.r.pwm_scan,command)
        for duty in range(10,101,10):
            self.r.command(self.owner,f'FIXTURE LOAD {duty} 0'.encode(),0)
            self.assertEqual((self.fx.mask,self.fx.duty),(BOTH,duty))
        self.r.disconnect(self.owner,.01)
        self.assertEqual((self.fx.mask,self.pwm.writes[-1]),(OFF,0))

    def test_raw_current_guard_stops_combined_load(self):
        self.r.observe(measured(0,mv=8900),0)
        self.r.command(self.owner,b'FIXTURE LOAD 10 10',0)
        self.assertEqual(self.fx.duty,10)
        self.r.observe(measured(1,duty=10,full=11000),.06)
        self.assertEqual((self.fx.mask,self.pwm.writes[-1]),(OFF,0))

    def test_zero_is_explicit_stable_and_does_not_change_raw(self):
        for n in range(35):
            row=self.r.observe(measured(n,offset=191),n*.06)
        self.assertTrue(row['current_zero_ready'])
        self.assertIsNone(row['current_zero_ma'])
        self.r.command(self.owner,b'ZERO CURRENT',2.04)
        row=self.r.observe(measured(35,offset=191),2.1)
        self.assertEqual((row['current_mean_ma'],row['current_ma'],row['current_peak_ma']),(191,191,201))
        self.assertEqual((row['current_zero_ma'],row['current_mean_zeroed_ma']),(191,0))
        self.r.command(self.owner,b'FIXTURE LOAD 10 0',2.1)
        self.r.command(self.owner,b'ZERO CURRENT',2.1)
        row=self.r.observe(measured(36,duty=10),2.16)
        self.assertIn('rejected',row['current_zero_note'])
        self.assertFalse(row['current_zero_ready'])
        self.assertEqual(row['current_mean_zeroed_ma'],row['current_mean_ma']-191)
        boot=dict(measured(37),boot=True)
        self.assertIsNone(self.r.observe(boot,2.22)['current_zero_ma'])

    def test_zero_rejects_current_outside_existing_off_window(self):
        for n in range(35):
            row=self.r.observe(measured(n,offset=301),n*.06)
        self.assertFalse(row['current_zero_ready'])
        self.r.command(self.owner,b'ZERO CURRENT',2.04)
        self.assertIsNone(self.r.current_zero_ma)


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.envelope=PASSIVE_A
        self.pwm=PWM()
        self.fx=Fixture(lambda *v:None,pwm=self.pwm)
        self.tx=[]
        self.r=Remote(lambda packet:self.tx.append(packet) or True,
                      fixture=self.fx)
        self.owner,self.other=object(),object()
        self.r.observe(measured(0),0)

    def start(self):
        self.r.command(self.owner,b"FEEDBACKTEST",0)
        self.assertIsNotNone(self.r.feedback_test)
        self.assertEqual(self.fx.mask,OFF)

    def advance(self,n):
        now=n*.06
        self.r.command(self.owner,b"PING",now)
        row=measured(n,duty=self.fx.duty,short=(2788 if self.fx.duty and n%2 else 38))
        return self.r.observe(row,now)

    def load(self):
        self.start()
        for n in range(1,100):
            self.advance(n)
            if self.fx.duty:
                return n
        self.fail("never enabled")

    def test_default_ready_without_config_and_rejects_old_or_active(self):
        self.assertTrue(self.r.feedback_ready(0))
        self.assertFalse(self.r.feedback_ready(.251))
        self.pwm.hz=100
        self.assertFalse(self.r.feedback_ready(0))
        self.pwm.hz=500
        for patch in (dict(current_mean_valid=False),dict(current_acquisition=None),
                      dict(remote_armed=True),dict(target_mv=10000),dict(out_mv=9100),
                      dict(current_mean_ma=500,current_peak_ma=600)):
            self.r.observe(dict(measured(0),**patch),.1)
            self.r.command(self.owner,b"FEEDBACKTEST",.1)
            self.assertIsNone(self.r.feedback_test)
            self.assertEqual(self.fx.mask,OFF)

    def test_off_short_outlier_does_not_block_mean_feedback(self):
        self.r.observe(measured(0,short=-334),0)
        self.start()
        for n in range(1,40):
            self.r.command(self.owner,b"PING",n*.06)
            self.r.observe(measured(n,duty=self.fx.duty,short=-334),n*.06)
            self.assertIsNotNone(self.r.feedback_test,self.r.note)
        self.assertEqual(self.r.feedback_test.control.offset_ma,38)

    def test_complete_stages_and_exclusive_owner(self):
        self.start()
        stages=set()
        for n in range(1,1400):
            now=n*.06
            if n==10:
                for cmd in (b"SET 10000",b"PROFILE GPIO",b"PWMTEST",b"FIXTURE BOTH",b"FEEDBACKTEST"):
                    self.r.command(self.other,cmd,now)
                self.assertIsNone(self.r.owner)
                self.assertIsNone(self.r.pwm_scan)
                self.assertIs(self.r.feedback_owner,self.owner)
            row=self.advance(n)
            stages.add(row.get("feedback_stage"))
            self.assertLessEqual(self.fx.duty,50)
            self.assertIn(self.fx.mask,(OFF,A))
            if self.r.feedback_test is None:
                break
        self.assertEqual(self.r.auto_state,"DONE",self.r.note)
        self.assertTrue({0,1,2,3,4}<=stages)
        self.assertEqual(self.fx.mask,OFF)
        self.assertEqual(self.fx.duty,0)
        self.assertEqual(self.tx,[])
        self.assertTrue(row["feedback_done"])
        self.assertEqual(row["feedback_channel"],"A")
        self.assertEqual(row["feedback_peak_bound_ma"],4000)
        self.assertEqual(row["feedback_max_duty"],50)
        self.assertEqual(row["feedback_zero_ma"],38)
        self.assertIn("TEST_END",row["event"])

    def test_guard_failures(self):
        for patch in (dict(current_mean_valid=False),dict(current_mean_ma=None),
                      dict(current_peak_ma=4001),dict(current_ma=4001),
                      dict(interval_max_mv=9001),dict(seq_gap=1),dict(boot=True),
                      dict(remote_armed=True),dict(mode="LIMIT"),dict(event=["TOUCH_SHORT"]),
                      dict(loop=5),dict(seq=0),dict(current_acquisition=None)):
            with self.subTest(patch=patch):
                self.setUp()
                n=self.load()
                self.r.observe(dict(measured(n+1,duty=self.fx.duty),**patch),(n+1)*.06)
                self.assertEqual(self.fx.mask,OFF)
                self.assertEqual(self.r.auto_state,"FAILED")
                self.assertIsNone(self.r.feedback_test)

    def test_stop_disconnect_timeout(self):
        for action in ("STOP","OFF","disconnect","data","client"):
            with self.subTest(action=action):
                self.setUp()
                n=self.load()
                now=n*.06
                if action=="STOP":
                    self.r.command(self.other,b"STOP",now)
                elif action=="OFF":
                    self.r.command(self.other,b"FIXTURE OFF",now)
                elif action=="disconnect":
                    self.r.disconnect(self.owner,now)
                elif action=="data":
                    self.r.poll(now+.251)
                else:
                    for j in range(n+1,n+28):
                        self.r.observe(measured(j,duty=self.fx.duty),j*.06)
                        self.r.poll(j*.06)
                        if self.r.feedback_test is None:
                            break
                self.assertEqual(self.fx.mask,OFF)
                self.assertIsNone(self.r.feedback_test)
                self.assertEqual(self.r.auto_state,"FAILED")

    def test_gpio_failure(self):
        self.start()
        def fail(duty):
            if duty:
                raise OSError("simulated PWM failure")
        self.pwm.set=fail
        for n in range(1,100):
            self.advance(n)
            if self.r.feedback_test is None:
                break
        self.assertEqual(self.r.auto_state,"FAILED")
        self.assertTrue(self.fx.failed)
        self.assertEqual(self.fx.mask,OFF)

    def test_config_envelope(self):
        for kw in (dict(channel="BOTH"),dict(max_mv=9100),dict(max_duty=51),
                   dict(peak_bound_ma=4001),dict(full_on_ma=4001)):
            with self.assertRaises(ValueError):
                replace(self.envelope,**kw).passive_checked()

    def test_zero_baseline_drift_and_burst(self):
        for patch in (dict(current_mean_ma=160,current_peak_ma=170),
                      dict(current_mean_ma=100,current_peak_ma=110)):
            self.setUp()
            self.start()
            self.advance(1)
            self.r.observe(dict(measured(2),**patch),.12)
            self.assertEqual(self.r.auto_state,"FAILED")
        self.setUp()
        self.start()
        self.advance(1)
        self.r.observe(measured(2),.061)
        self.assertEqual(self.r.auto_state,"FAILED")

    def test_model_receipt_accounting_and_independence(self):
        e=Envelope("A",8000,14200,3000,4000,100)
        m=BatterySurrogate(BatteryModelConfig())
        f=ReceiptFeedback(e,0,model=m)
        # Identical measured inputs with arbitrary charger-state fields must
        # produce identical model behavior.
        other=ReceiptFeedback(e,0,model=BatterySurrogate())
        for n in range(1,1501):
            v=11000 if n<50 else 14200 if n<1200 else 11000
            row=measured(n,mv=v,duty=f.duty,full=3000)
            a=f.update(dict(row,charge_state="BULK"),n*60)
            b=other.update(dict(row,charge_state="FLOAT"),n*60)
            self.assertEqual(a,b)
            self.assertEqual(m.soc,other.model.soc)
            self.assertIsNone(f.fault)
            if n<50:
                self.assertEqual(a,0)
        self.assertGreater(m.soc,.5)
        self.assertEqual(f.duty,0)
        self.assertEqual(f.estimated_ms+f.excluded_ms,1500*60)
        self.assertGreater(f.excluded_ms,0)
        self.assertGreater(f.estimated_ms,0)

    def test_receipt_estimate_includes_transition_charge(self):
        model=BatterySurrogate(BatteryModelConfig(capacity_mah=100))
        f=ReceiptFeedback(Envelope("A",8000,14200,3000,4000,100),0,model=model)
        truth_mas=0.
        for n in range(1,1001):
            row=measured(n,mv=14200,duty=f.duty,full=3000)
            truth_mas+=(row["current_mean_ma"]-38)*.06
            f.update(row,n*60)
            self.assertIsNone(f.fault)
        self.assertGreater(f.transition_estimated_ms,0)
        self.assertGreater(truth_mas,0)
        self.assertLess(abs(model.charge_mas-truth_mas)/truth_mas,.02)
        self.assertEqual(f.estimated_ms+f.excluded_ms,60000)
        self.assertLessEqual(f.transition_estimated_ms,f.estimated_ms)
        before=model.charge_mas
        f.update(dict(measured(1001,mv=14200,duty=f.duty,full=3000),
                      current_mean_valid=False),60060)
        self.assertTrue(f.fault)
        self.assertEqual(model.charge_mas,before)
        self.assertEqual(f.duty,0)

    def test_minimum_duty_is_not_success(self):
        e=Envelope("A",8000,14200,3000,4000,50)
        f=ReceiptFeedback(e,0)
        for n in range(1,100):
            row=measured(n,mv=13000,duty=f.duty)
            if f.duty:
                row["current_mean_ma"]=250
            f.update(row,n*60,fixed_target_ma=100)
            if f.fault:
                break
        self.assertEqual(f.fault,"feedback BELOW_MINIMUM")
        self.assertEqual(f.duty,0)
        self.assertEqual(f.poll(6000),0)


if __name__=="__main__":
    unittest.main()
