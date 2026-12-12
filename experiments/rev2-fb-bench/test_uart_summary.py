import datetime
import importlib.util
import json
from pathlib import Path
import unittest

path = Path(__file__).parent / "monitor" / "filter_s72_summary.py"
spec = importlib.util.spec_from_file_location("s72_summary_test", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def row(i, **changes):
    ts = datetime.datetime(2026, 12, 12, tzinfo=datetime.timezone.utc)
    r = dict(ts=(ts + datetime.timedelta(milliseconds=50*i)).isoformat(),
             seq=i, mode="HOLD", fault="NONE", boot=False, event=[],
             out_mv=12333, target_mv=12300, error_mv=33, pwm_counts=2632,
             pwm_pct=64.258, gate_mv=3600, adj_mv=3400,
             interval_min_mv=12320, interval_max_mv=12340, seq_gap=0)
    r.update(changes)
    return json.dumps(r) + "\n"


class SummaryTest(unittest.TestCase):
    def test_split_and_aggregate(self):
        s = mod.Summary()
        text = "".join(row(i, gate_mv=3600+i, adj_mv=3400-i) for i in range(41))
        result = "".join(s.feed(text[i:i+17]) for i in range(0, len(text), 17))
        self.assertEqual(result.count("EVENT"), 1)
        self.assertEqual(result.count("PP=20mV"), 2)
        self.assertIn("VGS=3.600-3.620V", result)
        self.assertIn("ADJ=3.380-3.400V", result)
        self.assertIn("ERR=+33mV", result)
        self.assertEqual(s.partial, "")

    def test_events_and_null(self):
        s = mod.Summary()
        s.feed(row(0))
        result = s.feed(row(1, mode="OVERVOLT", fault="OVERVOLT",
                            event=["FAULT"], seq_gap=2, out_mv=None,
                            error_mv=None, gate_mv=None))
        self.assertIn("FAULT=OVERVOLT", result)
        self.assertIn("SEQ_GAP=2", result)
        self.assertIn("OUT=--V", result)
        self.assertIn("WARN", s.feed("bad\n"))
        self.assertIn("PWM", s.feed(row(2, pwm_counts=0, pwm_pct=0)))

    def test_reconnect(self):
        s = mod.Summary()
        s.feed(row(0))
        s.feed(row(1)[:10])
        self.assertIn("CONNECTED", mod.Summary().feed(row(2)))


if __name__ == "__main__":
    unittest.main()
