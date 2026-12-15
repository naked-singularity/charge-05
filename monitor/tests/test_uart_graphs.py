import json
import math
from pathlib import Path
import tempfile
import unittest
from uart_graphs import History,Tail

def row(i,t,**kw):
    r=dict(ts=f"2026-12-13T11:00:{t:02d}+00:00",seq=i,loop=5*i,out_mv=12000,
           target_mv=12000,interval_min_mv=11990,interval_max_mv=12020,
           current_ma=3100,power_mw=37200,effective_pwm_counts=2680)
    r.update(kw)
    return r

class GraphTest(unittest.TestCase):
    def test_gaps_raw_and_smoothing(self):
        h=History()
        h.accept(row(1,0))
        h.accept(row(2,1,out_mv=13000,interval_max_mv=13377,current_ma=-100,temp_mc=42000))
        x,c=h.arrays()
        self.assertEqual(c[0][-1],13)
        self.assertEqual(c[3][-1],13.377)
        self.assertGreater(c[7][-1],12)
        self.assertLess(c[7][-1],13)
        self.assertEqual(c[4][-1],-.1)
        self.assertEqual(c[10][-1],42)
        h.accept(row(4,2,seq_gap=1,out_mv=12500))
        x,c=h.arrays()
        self.assertTrue(math.isnan(c[0][-2]))
        self.assertEqual(c[7][-1],12.5)
        h.accept(row(5,3,fault="LOW",frozen=True,effective_pwm_counts=0))
        self.assertTrue(math.isnan(h.arrays()[1][0][-1]))
        self.assertEqual(h.arrays()[1][6][-1],0)

    def test_regulation_error_missing_target_fault_and_gap(self):
        h=History()
        h.accept(row(1,0,out_mv=11925,target_mv=12000))
        h.accept(row(2,1,out_mv=12040,target_mv=12000))
        h.accept(row(3,2,out_mv=12000,target_mv=0))
        h.accept(row(5,3,out_mv=12100,target_mv=12000,seq_gap=1))
        h.accept(row(6,4,out_mv=12100,target_mv=12000,fault="LOW"))
        h.accept(row(7,5,out_mv=None,target_mv=12000))
        _,c=h.arrays()
        self.assertEqual(len(c),12)
        self.assertEqual(c[11][1:3],[-75,40])
        self.assertTrue(math.isnan(c[11][3]))
        self.assertTrue(math.isnan(c[11][4]))
        self.assertEqual(c[11][5],100)
        self.assertTrue(all(math.isnan(v) for v in c[11][6:]))

    def test_mean_window_never_falls_back_to_short(self):
        h=History()
        h.accept(row(1,0,current_acquisition="mean128-10ms-v1",
                     current_mean_valid=True,current_mean_ma=1530,power_mean_mw=18360))
        h.accept(row(2,1,current_acquisition="mean128-10ms-v1",
                     current_mean_valid=False,current_mean_ma=999,power_mean_mw=999))
        h.accept(row(3,2,current_acquisition="mean128-10ms-v1",
                     current_mean_valid=True,current_mean_ma=1550,power_mean_mw=18600))
        _,c=h.arrays()
        self.assertEqual(c[4][1],1.53)
        self.assertEqual(c[5][1],18.36)
        for index in (4,5,8,9):
            self.assertTrue(math.isnan(c[index][2]))
        self.assertEqual(c[4][-1],1.55)
        self.assertEqual(c[8][-1],1.55)

    def test_partial_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.jsonl"
            data=json.dumps(row(1,0)).encode()
            p.write_bytes(data[:20])
            h=History()
            t=Tail(p,h)
            try:
                t.poll()
                self.assertEqual(len(h.points),0)
                with p.open("ab") as f:
                    f.write(data[20:]+b"\n")
                t.poll()
                self.assertEqual(len(h.points),1)
            finally:
                t.close()
