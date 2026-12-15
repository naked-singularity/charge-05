import unittest
from pwm_current_feedback import feedback_step


class CurrentFeedbackTest(unittest.TestCase):
    def step(self, **kw):
        args=dict(target_ma=1500,delivered_ma=0,full_on_ma=2800,
                  duty=0,max_duty=100,qualified=True)
        args.update(kw)
        return feedback_step(**args)

    def test_nonlinear_fixture_converges_without_fixed_correction(self):
        for offset in (0,5,10):
            duty=0
            for _ in range(100):
                measured=round(2800*min(100,duty+offset)/100) if duty else 0
                result=self.step(delivered_ma=measured,duty=duty)
                self.assertFalse(result.stop)
                self.assertLessEqual(abs(result.duty-duty),5)
                duty=result.duty
                if result.status=="HOLD":
                    break
            self.assertLessEqual(abs(measured-1500),50)
            self.assertEqual(result.status,"HOLD")

    def test_reject_unqualified_and_invalid(self):
        for kwargs in (dict(qualified=False),dict(delivered_ma=None),
                       dict(full_on_ma=0),dict(duty=80,max_duty=20),
                       dict(delivered_ma=-100)):
            result=self.step(**kwargs)
            self.assertEqual(result.duty,0)
            self.assertTrue(result.stop)

    def test_off_floor_saturation(self):
        self.assertEqual(self.step(target_ma=0,duty=100).duty,0)
        result=self.step(target_ma=60,delivered_ma=180,duty=1)
        self.assertEqual((result.duty,result.status,result.stop),(0,"BELOW_MINIMUM",True))
        result=self.step(duty=20,max_duty=20,delivered_ma=400)
        self.assertEqual((result.duty,result.status),(20,"SATURATED"))
        self.assertEqual(self.step(duty=2,delivered_ma=1800).duty,1)

    def test_bound_at_small_authorized_ceiling(self):
        self.assertEqual(self.step(max_duty=2).duty,2)
