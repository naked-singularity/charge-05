"""Exercise the real Remote command and profile with a synthetic PWM plant."""
import unittest

from load_fixture import Fixture, OFF
from test_uart_battery_integration import PWM, measured
from uart_remote import Remote, STOP, packet


class Bench:
    def __init__(self):
        self.pwm = PWM()
        self.fixture = Fixture(lambda *_: None,pwm=self.pwm,single=True)
        self.tx = []
        self.remote = Remote(lambda data: self.tx.append(data) or True,fixture=self.fixture)
        self.owner,self.other = object(),object()
        self.n = 0
        self.armed,self.target = False,0
        self.row = self.frame()

    @property
    def now(self):
        return round(self.n*.06,3)

    def command(self, line, owner=None):
        self.remote.command(self.owner if owner is None else owner,line,self.now)

    def frame(self, *, full=4800, ping=True, **changes):
        if self.tx:
            code = self.tx[-1][1]
            if code == 240:
                self.armed = True
            elif code == 241:
                self.armed,self.target = False,0
            elif 100 <= code <= 145:
                self.target = 100*code
        mv = self.target or 8920
        row = measured(self.n,mv,self.fixture.duty,offset=191,full=full)
        row.update(target_mv=self.target,remote_armed=self.armed,pwm_counts=3000 if self.target else 0,
                   mode='HOLD' if self.target else 'IDLE')
        row.update(changes)
        if ping and self.n%8 == 0:
            self.command(b'PING')
        result = self.remote.observe(row,self.now)
        self.remote.poll(self.now)
        self.n += 1
        return result

    def start(self):
        self.command(b'VBATTEST 4800 5500')

    def advance_to_load(self):
        self.start()
        for _ in range(100):
            self.frame()
            if self.fixture.duty:
                return
        raise AssertionError(self.remote.note)


class VirtualBatteryTest(unittest.TestCase):
    def test_no_arm_without_measured_values_and_valid_fixture(self):
        b = Bench()
        self.assertTrue(b.row['virtual_battery_capable'])
        for cmd in (b'VBATTEST',b'VBATTEST 0 5000',b'VBATTEST 5500 5000',
                    b'VBATTEST 3000 7300',b'VBATTEST 3000 4000 extra'):
            b.command(cmd)
            self.assertIsNone(b.remote.virtual)
            self.assertFalse(b.tx or b.pwm.writes)
        self.assertFalse(b.frame(current_mean_valid=False)['virtual_battery_capable'])
        b.start()
        self.assertIsNone(b.remote.virtual)

    def test_full_cycle_is_abs_tail_not_shutdown_or_timeout(self):
        b = Bench()
        b.start()
        states,events,tail_duties = set(),[],[]
        for _ in range(6250):
            row = b.frame()
            states.add(row.get('virtual_charge_stage'))
            events.extend(row['event'])
            if (row.get('charge_tail_s') or 0) > 0:
                tail_duties.append(row['fixture_duty'])
            if row.get('test_state') in ('DONE','FAILED'):
                break
        self.assertEqual(row.get('test_state'),'DONE',row)
        self.assertEqual(row['virtual_charge_reason'],'ABS_TAIL')
        self.assertTrue({'BULK','ABSORPTION','FLOAT'} <= states)
        self.assertTrue(row['virtual_tracking_seen'])
        self.assertTrue(row['virtual_off_observed'])
        self.assertTrue(tail_duties and min(tail_duties)>0,tail_duties)
        self.assertGreater(row['feedback_charge_mah'],0)
        self.assertEqual(events.count('TEST_START'),1)
        self.assertEqual(events.count('TEST_END'),1)
        self.assertEqual((b.fixture.mask,b.pwm.writes[-1],b.tx[-1]),(OFF,0,packet(STOP,4)))
        later=b.frame()
        self.assertEqual(later['charge_state'],'OFF')
        self.assertTrue(later['virtual_battery_capable'])

    def test_no_delivered_current_never_passes_tail(self):
        b = Bench()
        b.start()
        for _ in range(6250):
            row = b.frame(full=0)
            if row.get('test_state') in ('DONE','FAILED'):
                break
        self.assertEqual(row['test_state'],'FAILED')
        self.assertEqual(row['virtual_charge_reason'],'ABS_TIMEOUT')
        self.assertFalse(row['virtual_off_observed'])
        self.assertFalse(row['virtual_tracking_seen'])
        self.assertEqual(row['feedback_charge_mah'],0)
        self.assertEqual(b.pwm.writes[-1],0)

    def test_abort_under_load(self):
        def changed(**fields):
            return lambda b: b.frame(**fields)
        for action in (lambda b: b.command(b'STOP',b.other),
                       lambda b: b.remote.disconnect(b.owner,b.now),
                       lambda b: b.remote.poll(b.now+.3),
                       changed(event=['TOUCH_LONG']),changed(current_mean_valid=False),
                       changed(seq_gap=1),changed(current_peak_ma=5501),changed(remote_armed=False),
                       changed(interval_max_mv=14501),changed(remote_rx_error=True)):
            with self.subTest(action=action):
                b = Bench()
                b.advance_to_load()
                action(b)
                self.assertEqual((b.remote.auto_state,b.fixture.duty,b.tx[-1]),('FAILED',0,packet(STOP,4)),b.remote.note)
                self.assertFalse(b.remote.virtual_fields['virtual_off_observed'])

    def test_owner_and_expired_heartbeat(self):
        b = Bench()
        b.advance_to_load()
        tx = list(b.tx)
        for command in (b'SET 10000',b'VBATTEST 4500 5500',b'FIXTURE LOAD 100 0',b'PROFILE'):
            b.command(command,b.other)
        self.assertEqual(b.tx,tx)
        for _ in range(32):
            b.command(b'PING',b.other)
            b.frame(ping=False)
        self.assertEqual((b.remote.auto_state,b.fixture.duty),('FAILED',0))
        self.assertIn('lease',b.remote.note)

    def test_manual_load_and_set_in_either_order_with_guard(self):
        for set_first in (True,False):
            with self.subTest(set_first=set_first):
                b = Bench()
                if not set_first:
                    b.command(b'FIXTURE LOAD 10 0')
                b.command(b'SET 14500')
                for _ in range(3):
                    b.frame()
                if set_first:
                    b.command(b'FIXTURE LOAD 10 0')
                self.assertEqual((b.remote.desired,b.fixture.duty),(14500,10))
                b.frame(interval_max_mv=14700)
                self.assertEqual(b.fixture.duty,0)

    def test_actuator_failure_cannot_report_success(self):
        b = Bench()
        b.advance_to_load()
        def broken(_):
            raise OSError('synthetic PWM write error')
        b.pwm.set = broken
        b.command(b'STOP')
        self.assertEqual(b.remote.auto_state,'FAILED')
        self.assertIn('verify physical cutoff',b.remote.note)
        self.assertFalse(b.remote.virtual_fields['virtual_off_observed'])
