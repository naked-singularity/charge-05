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
