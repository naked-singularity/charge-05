import unittest
from remote_control import Supervisor, packet, target_code

class RemoteTest(unittest.TestCase):
    def setUp(self):
        self.sent=[]
        self.s=Supervisor(self.sent.append)
        self.client=object()
        self.now=0.0
        self.row()

    def row(self, **kw):
        base=dict(remote_capable=True,remote_active=False,adc_calibrated=True,boot=False,
                  fault="NONE",out_mv=9920,target_mv=0,effective_pwm_counts=0,
                  mode="IDLE",event=[],seq_gap=0,error_mv=None,test_state=None)
        base.update(kw)
        return self.s.observe(base,self.now)

    def command(self,line):
        self.s.command(self.client,line,self.now)

    def step(self,seconds,**kw):
        self.now+=seconds
        self.command(b"PING")
        row=self.row(**kw)
        self.s.tick(self.now)
        return row

    def test_set_lease_button_and_no_retry(self):
        self.command(b"SET 14500")
        self.assertEqual(self.sent,[packet(26)])
        self.step(.1,remote_active=True,target_mv=14500,mode="ADJUST")
        self.step(.5,remote_active=True,target_mv=14500,mode="ADJUST")
        self.assertEqual(self.sent[-1],packet(127))
        self.step(.1,target_mv=14500,mode="HOLD",event=["TOUCH_SHORT"])
        self.assertIsNone(self.s.owner)
        self.command(b"PING")
        self.now+=3
        self.s.tick(self.now)
        self.assertEqual(len(self.sent),2)

    def test_timeout_and_ownership(self):
        self.command(b"SET 12000")
        self.s.command(object(),b"SET 14000",self.now)
        self.assertEqual(self.sent,[packet(1)])
        self.now=2.1
        self.s.tick(self.now)
        self.assertEqual(self.sent[-1],packet(0))
        self.assertIsNone(self.s.owner)
        self.assertTrue(self.s.stop_pending)
        self.row()
        self.assertFalse(self.s.stop_pending)

    def test_auto_complete(self):
        self.command(b"AUTO 12100")
        stages=[12000,0,12000,0,12000,12100,0]
        for i,mv in enumerate(stages):
            self.assertEqual(self.sent[-1],packet(target_code(mv)))
            kw=dict(remote_active=bool(mv),target_mv=mv,mode="HOLD" if mv else "IDLE",
                    error_mv=0 if mv else None)
            first=self.step(.1,**kw)
            if i==0:
                self.assertIn("TEST_START",first["event"])
            for _ in range(100 if mv else 30):
                last=self.step(.1,**kw)
                if self.s.expected!=mv or self.s.owner is None:
                    break
            if i==len(stages)-1:
                self.assertEqual(last["test_state"],"DONE")
                self.assertIn("TEST_END",last["event"])
                self.assertIsNone(self.s.owner)

    def test_gap_and_reject_old(self):
        self.row(remote_capable=False)
        self.command(b"SET 12000")
        self.assertFalse(self.sent)
        self.row()
        self.command(b"AUTO 14500")
        self.step(.1,remote_active=True,target_mv=12000,mode="HOLD",error_mv=0)
        last=self.step(.1,remote_active=True,target_mv=12000,mode="HOLD",seq_gap=1)
        self.assertEqual(last["test_state"],"FAILED")
        self.assertEqual(self.sent[-1],packet(0))
        self.assertIsNone(self.s.owner)
