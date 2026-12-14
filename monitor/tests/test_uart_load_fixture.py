import unittest
from load_fixture import Fixture, A, B, BOTH, OFF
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
