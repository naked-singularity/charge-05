import unittest
import tempfile
from pathlib import Path
from load_fixture import HardwarePWM, Fixture, A, B, BOTH, OFF
from uart_remote import Remote
from charge_profile import ChargeProfile, ProfileConfig


def sample(mv=8933, ma=0, target=0, armed=False):
    return dict(remote_capable=True, remote_armed=armed, adc_calibrated=True,
        boot=False, fault="NONE", seq_gap=0, event=[], target_mv=target,
        pwm_counts=100 if target else 0, mode="HOLD" if target else "IDLE",
        out_mv=mv, interval_min_mv=mv, interval_max_mv=mv, wire_version=4,
        current_calibrated=True, current_ma=ma, current_adc_sum=2048+round(ma*83.75/1000),
        profile_external=True, profile_capable=True, limiting_capable=True,
        charge_state="OFF")


class FixtureTest(unittest.TestCase):
    def setUp(self):
        self.writes=[]
        self.fx=Fixture(lambda *v:self.writes.append(v))
        self.r=Remote(lambda packet:True,fixture=self.fx)
        self.a=object()

    def test_enable_order_and_close(self):
        self.fx.set(A)
        self.assertEqual(self.writes,[(0,0,0),(1,0,0),(1,0,1)])
        self.fx.set(B)
        self.assertEqual(self.writes[-3:],[(0,0,0),(0,1,0),(0,1,1)])
        self.fx.close()
        self.assertEqual(self.writes[-1],(0,0,0))

    def test_manual_off_on_disconnect_and_busy(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"FIXTURE A",0)
        self.assertEqual(self.fx.mask,A)
        self.r.command(self.a,b"PROFILE",.1)
        self.assertIsNone(self.r.owner)
        self.r.disconnect(self.a,.2)
        self.assertEqual(self.fx.mask,OFF)

    def test_manual_refuses_high_and_times_out(self):
        self.r.observe(sample(12000),0)
        self.r.command(self.a,b"FIXTURE B",0)
        self.assertEqual(self.fx.mask,OFF)
        self.r.observe(sample(),.1)
        self.r.command(self.a,b"FIXTURE B",.1)
        self.assertEqual(self.fx.mask,B)
        self.r.poll(1.)
        self.assertEqual(self.fx.mask,OFF)

    def test_automatic_sheds_before_ramp_and_stops(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"PROFILE GPIO",0)
        self.r.observe(sample(armed=True),.1)
        self.assertEqual(self.fx.mask,OFF)
        for n in range(2,65):
            now=n/10
            self.r.command(self.a,b"PING",now)
            mask=self.fx.mask
            if self.r.desired==14200:
                break
            ma={OFF:0,A:2800,BOTH:5600}[mask]
            self.r.observe(sample(10000,ma,10000,True),now)
        self.assertEqual(self.r.desired,14200)
        self.assertEqual(self.fx.mask,A)
        self.assertIn((1,1,1),self.writes)
        self.r.command(self.a,b"STOP",now)
        self.assertEqual(self.fx.mask,OFF)

    def test_manual_overvoltage_off(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"FIXTURE A",0)
        self.r.observe(sample(10400,2800),.1)
        self.assertEqual(self.fx.mask,OFF)

    def test_gpio_write_failure_latches_and_releases(self):
        released=[]
        writes=[]
        def write(*v):
            writes.append(v)
            if v[2]:
                raise OSError("simulated fault")
        fx=Fixture(write,lambda:released.append(True))
        with self.assertRaises(OSError):
            fx.set(A)
        self.assertTrue(fx.failed and fx.closed)
        self.assertEqual(writes[-1],(0,0,0))
        self.assertEqual(released,[True])
        with self.assertRaises(RuntimeError):
            fx.set(B)

    def test_manual_stop_does_not_require_fresh_telemetry(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"FIXTURE A",0)
        self.r.command(self.a,b"STOP",2.)
        self.assertEqual(self.fx.mask,OFF)

    def test_pwm_directions_and_duty(self):
        pulses=[]
        class PWM:
            def set(self, duty):
                pulses.append(duty)
        fx=Fixture(lambda *v:self.writes.append(v),pwm=PWM())
        fx.set(A,75)
        self.assertEqual(self.writes,[(0,0,0),(1,0,0)])
        self.assertEqual(pulses,[0,75])
        fx.set(A,25)
        self.assertEqual(pulses[-1],25)
        self.assertEqual(fx.duty,25)
        fx.set(BOTH,50)
        self.assertEqual(fx.mask,BOTH)
        self.assertEqual(pulses[-1],50)
        fx.set(OFF)
        self.assertEqual(self.writes[-1],(0,0,0))
        self.assertEqual(pulses[-1],0)
        fx.close()

    def test_passive_adc_diag_fixture_guard(self):
        class PWM:
            hz=500
            def set(self,duty): pass
        self.r.fixture=Fixture(lambda *v:None,pwm=PWM())
        row=sample()
        row.update(wire_version=5,remote_capable=False,profile_capable=False,
                   adc_diagnostic=True,adc_diag_valid=True,adc_diag_mean_ma=0,
                   adc_diag_min_ma=0,adc_diag_max_ma=0)
        self.r.observe(row,0)
        for cmd in (b"SET 12000",b"PROFILE",b"FIXTURE BOTH 50 10",b"FIXTURE A 50 0",b"FIXTURE A 50 11"):
            self.r.command(self.a,cmd,0)
            self.assertIsNone(self.r.owner)
            self.assertEqual(self.r.fixture.mask,OFF)
        self.r.command(self.a,b"FIXTURE A 50 10",0)
        self.assertEqual(self.r.fixture.mask,A)
        self.r.observe(dict(row,adc_diag_valid=False),.1)
        self.assertEqual(self.r.fixture.mask,OFF)

    def test_adc_frequency_diagnostic_only(self):
        class PWM:
            hz=100
            def set(self,duty): pass
        self.r.fixture=Fixture(lambda *v:None,pwm=PWM())
        row=sample()
        row.update(wire_version=6,remote_capable=False,profile_capable=False,
                   adc_diagnostic=True,adc_diag_valid=True,adc_diag_mean_ma=0,
                   adc_diag_min_ma=0,adc_diag_max_ma=0)
        self.r.observe(row,0)
        self.r.command(self.a,b"FIXTURE A 50 10",0)
        self.assertEqual(self.r.fixture.mask,OFF)
        row.update(wire_version=7)
        for hz in (100,500,1000):
            self.r.fixture.pwm.hz=hz
            self.r.observe(row,0)
            for cmd in (b"SET 12000",b"PROFILE",b"FIXTURE BOTH 50 10",b"FIXTURE A 50 0",b"FIXTURE A 50 11"):
                self.r.command(self.a,cmd,0)
                self.assertIsNone(self.r.owner)
                self.assertEqual(self.r.fixture.mask,OFF)
            self.r.command(self.a,b"FIXTURE A 50 10",0)
            self.assertEqual(self.r.fixture.mask,A)
            self.r.observe(dict(row,adc_diag_valid=False),.1)
            self.assertEqual(self.r.fixture.mask,OFF)
        self.r.fixture.pwm.hz=200
        self.r.observe(row,0)
        self.r.command(self.a,b"FIXTURE A 50 10",0)
        self.assertEqual(self.r.fixture.mask,OFF)

    def test_passive_pwm_scan_sequence(self):
        class PWM:
            hz=500
            def set(self,duty): pass
        self.r.fixture=Fixture(lambda *v:None,pwm=PWM())
        self.r.observe(sample(),0)
        self.r.command(self.a,b"PWMTEST",0)
        self.assertIsNotNone(self.r.pwm_scan)
        self.assertIsNone(self.r.owner)
        seen=[]
        for n in range(1,2901):
            now=n/10
            self.r.command(self.a,b"PING",now)
            mask=self.r.fixture.mask
            duty=self.r.fixture.duty
            row=self.r.observe(sample(ma=round(2800*duty/100) if mask else 0),now)
            if 'TEST_START' in row['event']:
                self.assertEqual(row['test_kind'],'pwm')
            self.r.poll(now)
            if self.r.fixture.mask and (self.r.fixture.mask,self.r.fixture.duty) not in seen:
                seen.append((self.r.fixture.mask,self.r.fixture.duty))
            self.assertIsNone(self.r.owner)
            if self.r.pwm_scan is None:
                break
        self.assertEqual(self.r.auto_state,'DONE')
        self.assertEqual(self.r.fixture.mask,OFF)
        self.assertEqual(seen,[(m,d) for m in (A,B) for d in (100,75,50,25,10,5,1)])
        end=self.r.observe(sample(),now+.01)
        self.assertIn('TEST_END',end['event'])

    def test_pwm_scan_stop_and_loss(self):
        class PWM:
            hz=500
            def set(self,duty): pass
        for cause in ('stop','off','disconnect','gap','fault','timeout','button','voltage'):
            self.r=Remote(lambda _:True,fixture=Fixture(lambda *v:None,pwm=PWM()))
            self.r.observe(sample(),0)
            self.r.command(self.a,b"PWMTEST",0)
            for n in range(1,52):
                now=n/10
                self.r.command(self.a,b"PING",now)
                self.r.observe(sample(),now)
                self.r.poll(now)
            self.assertEqual(self.r.fixture.mask,A)
            self.r.command(object(),b"SET 12000",now)
            self.assertIsNone(self.r.owner)
            if cause=='stop': self.r.command(object(),b"STOP",now)
            elif cause=='off': self.r.command(object(),b"FIXTURE OFF",now)
            elif cause=='disconnect': self.r.disconnect(self.a,now)
            elif cause=='gap': self.r.observe(dict(sample(),seq_gap=1),now+.1)
            elif cause=='fault': self.r.observe(dict(sample(),fault='ADC'),now+.1)
            elif cause=='timeout': self.r.poll(now+2)
            elif cause=='button': self.r.observe(dict(sample(),event=['TOUCH_LONG']),now+.1)
            else: self.r.observe(sample(10400),now+.1)
            self.assertEqual(self.r.fixture.mask,OFF,cause)
            self.assertIsNone(self.r.pwm_scan,cause)
            self.assertEqual(self.r.auto_state,'FAILED',cause)

    def test_manual_pwm_command(self):
        class PWM:
            def set(self,duty): pass
        self.r.fixture=Fixture(lambda *v:None,pwm=PWM())
        self.r.observe(sample(),0)
        self.r.command(self.a,b"FIXTURE A 25",0)
        self.assertEqual(self.r.fixture.duty,25)
        self.r.command(self.a,b"STOP",.1)
        self.assertEqual(self.r.fixture.duty,0)

    def test_tail_cannot_count_during_pwm(self):
        c=ProfileConfig.bench(abs_min_ms=200,tail_ms=200,abs_valid_ms=2000,abs_wall_ms=3000)
        e=ChargeProfile(c,bench=True)
        e._enter("ABSORPTION",0)
        e.qualified_ms=c.abs_min_ms
        for now in (100,200,300,400):
            e.observe(sample(14200,100,14200,True),now,True,tail_allowed=False)
        self.assertEqual(e.state,"ABSORPTION")
        self.assertEqual(e.tail_elapsed_ms,0)
        for now in (500,600,700):
            e.observe(sample(14200,0,14200,True),now,True,tail_allowed=True)
        self.assertEqual(e.state,"FLOAT")

    def test_automatic_pwm_taper_and_tail(self):
        pulses=[]
        class PWM:
            def set(self,duty):
                pulses.append(duty)
        self.r.fixture=Fixture(lambda *v:None,pwm=PWM())
        self.r.profile_config=ProfileConfig.bench(bulk_ms=200,abs_min_ms=200,
            tail_ms=200,abs_valid_ms=20000,abs_wall_ms=30000)
        self.r.observe(sample(),0)
        self.r.command(self.a,b"PROFILE GPIO",0)
        self.r.observe(sample(armed=True),.1)
        for n in range(2,150):
            now=n/10
            self.r.command(self.a,b"PING",now)
            target=self.r.desired
            mask=self.r.fixture.mask
            ma=({OFF:0,A:2800,BOTH:5600}[mask] if target==10000
                else 0 if mask==OFF else 3000)
            self.r.observe(sample(target,ma,target,True),now)
            if self.r.profile_engine.state=="FLOAT":
                break
        self.assertEqual(self.r.profile_engine.state,"FLOAT")
        self.assertEqual(self.r.fixture.mask,OFF)
        self.assertIn(75,pulses)
        self.assertIn(50,pulses)
        self.assertIn(25,pulses)
        self.assertEqual(pulses[-1],0)

    def test_manual_with_set_both_and_indefinite(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"SET 12000",0)
        self.r.observe(sample(armed=True),.1)
        self.r.observe(sample(12000,0,12000,True),.2)
        self.r.command(self.a,b"FIXTURE BOTH 100 0",.2)
        self.assertEqual(self.fx.mask,BOTH)
        for n in range(3,130):
            now=n/10
            self.r.command(self.a,b"PING",now)
            self.r.observe(sample(12000,6500,12000,True),now)
            self.r.poll(now)
        self.assertEqual(self.fx.mask,BOTH)
        self.r.command(self.a,b"SET 13000",13)
        self.assertEqual(self.r.desired,12000)
        self.r.command(self.a,b"FIXTURE OFF",13)
        self.assertEqual(self.fx.mask,OFF)
        self.assertEqual(self.r.desired,12000)

    def test_manual_timed_with_set_and_guard(self):
        self.r.observe(sample(),0)
        self.r.command(self.a,b"FIXTURE A 100 2",0)
        self.r.command(self.a,b"SET 12000",.1)
        self.r.observe(sample(armed=True,ma=2500),.2)
        self.r.observe(sample(12000,3500,12000,True),.3)
        self.assertEqual(self.fx.mask,A)
        for n in range(4,22):
            now=n/10
            self.r.command(self.a,b"PING",now)
            self.r.observe(sample(12000,3500,12000,True),now)
            self.r.poll(now)
        self.assertEqual(self.fx.mask,OFF)
        self.assertEqual(self.r.desired,12000)


class GPIOProfileMeanTest(unittest.TestCase):
    def setUp(self):
        class PWM:
            hz=500
            def set(self,duty): pass
        self.fx=Fixture(lambda *v:None,pwm=PWM())
        self.r=Remote(lambda packet:True,fixture=self.fx)
        self.owner=object()

    def row(self,mv=8933,short=48,mean=36,peak=143,target=0,armed=False):
        r=sample(mv,short,target,armed)
        r.update(current_acquisition="mean128-10ms-v1",current_mean_valid=True,
                 current_mean_ma=mean,current_mean_adc_sum=2048+round(mean*83.75/1000),
                 current_peak_ma=peak,current_mean_window_us=9997,current_mean_samples=128)
        return r

    def start(self):
        self.r.observe(self.row(short=-334),0)
        self.r.command(self.owner,b"PROFILE GPIO",0)
        self.assertEqual(self.r.phase,"ARMING")
        self.r.observe(self.row(short=-334,armed=True),.06)
        self.assertEqual(self.r.phase,"ACTIVE")

    def test_reported_false_off_abort_and_gpio_start(self):
        self.start()
        # Real failure frame: START target 10V, 9.739V, SHORT -334, AVG 36.
        row=self.row(9739,-334,36,143,10000,True)
        self.r.observe(row,.12)
        self.assertEqual(self.r.auto_state,"RUNNING",self.r.note)
        self.assertEqual(self.fx.mask,OFF)
        for n in range(3,85):
            mask=self.fx.mask
            mean={OFF:36,A:2800,BOTH:5600}[mask]
            self.r.command(self.owner,b"PING",n*.06)
            self.r.observe(self.row(10000,-334,mean,max(143,mean+100),10000,True),n*.06)
            if self.r.desired==14200:
                break
        self.assertEqual(self.r.desired,14200,self.r.note)
        self.assertEqual(self.fx.mask,A)

    def test_real_off_current_and_safety_still_stop(self):
        for patch in (dict(current_mean_ma=500,current_mean_adc_sum=2090,current_peak_ma=600),
                      dict(current_mean_valid=False),dict(current_acquisition=None),
                      dict(current_ma=-501),dict(current_peak_ma=10001)):
            with self.subTest(patch=patch):
                self.setUp()
                self.start()
                self.r.observe(dict(self.row(9739,-334,36,143,10000,True),**patch),.12)
                self.assertEqual(self.r.auto_state,"FAILED")
                self.assertEqual(self.fx.mask,OFF)


class InvertedHardwarePWMTest(unittest.TestCase):
    def test_inverted_duty_and_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for name, value in dict(period=2000000, polarity="inversed", enable=1, duty_cycle=0).items():
                (p / name).write_text(str(value))
            pwm = HardwarePWM(p)
            fx = Fixture(lambda *_: None, pwm=pwm, single=True)
            for duty in (0, 10, 50, 100):
                fx.set(BOTH, duty)
                self.assertEqual(int((p / "duty_cycle").read_text()), 20000*duty)
            fx.close()
            self.assertEqual(int((p / "duty_cycle").read_text()), 0)
            (p / "polarity").write_text("normal")
            with self.assertRaises(ValueError):
                HardwarePWM(p)
