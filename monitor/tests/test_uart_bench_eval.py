import unittest
from bench_eval import hold_summary, calibrate, timeline, correction_candidates

class BenchEval(unittest.TestCase):
    def test_fit_checks_and_thermal_strata(self):
        rows=[]
        for start,raw,current,temp,mode,pwm in (
            (0,2048,0,25000,"IDLE",0),
            (10,2216,2000,25000,"HOLD",2638),
            (20,2132,1000,45000,"HOLD",2552)):
            for i in range(40):
                rows.append((start+i*.1,dict(fault="NONE",mode=mode,target_mv=12000,
                    out_mv=12000,vdd_mv=5080,pwm_counts=pwm,current_adc_sum=raw,
                    current_ma=current,temp_mc=temp)))
        c=calibrate(rows,[(0,4,0),(10,14,2)],[(20,24,1)])
        self.assertEqual(c["zero_sum"],2048)
        self.assertEqual(c["counts_per_amp"],84)
        self.assertEqual(c["independent_checks"][0]["error_ma"],0)
        self.assertEqual([g["pwm_residual_median"] for g in hold_summary(rows)],[0,-86])
        with self.assertRaises(ValueError):
            calibrate(rows,[(0,4,0),(10,14,2)],[(10,14,2)])
        with self.assertRaises(ValueError):
            calibrate(rows,[(10,14,2)],[])
        groups=[dict(target_mv=10000,temp_bin_c=25,current_bin_ma=0,samples=40,pwm_residual_median=1),
                dict(target_mv=10100,temp_bin_c=25,current_bin_ma=0,samples=40,pwm_residual_median=1),
                dict(target_mv=10200,temp_bin_c=45,current_bin_ma=0,samples=40,pwm_residual_median=-85)]
        fit=correction_candidates(groups)
        self.assertEqual(fit[-1]["pairs"],1)
        self.assertEqual(fit[-1]["mean_abs_counts"],0)
        self.assertEqual(timeline([{"ts":"2026-12-14T00:00:00+00:00"}])[0][0],0)
