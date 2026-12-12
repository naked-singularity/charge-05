import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from uart_grafana import encode, upload, metrics


def sample(**changes):
    row = dict(ts="2026-12-12T08:55:48.625971+00:00", seq=1, loop=5,
               mode="HOLD", fault="NONE", event=["PWM"], boot=False,
               frozen=False, out_mv=12333, target_mv=12300, error_mv=33,
               pwm_counts=2632, pwm_pct=64.258, effective_pwm_counts=2632,
               adc_sum=9632, gate_mv=None, adj_mv=3598,
               interval_min_mv=12330, interval_max_mv=12335, settled=3, seq_gap=0)
    row.update(changes)
    return row


class GrafanaTest(unittest.TestCase):
    def test_mapping(self):
        ms, v = metrics(sample())
        self.assertEqual(ms, 1797065748625)
        self.assertAlmostEqual(v["out_volts"], 12.333)
        self.assertNotIn("gate_volts", v)
        self.assertEqual(v["mode"], 2)
        self.assertEqual(v["event_mask"], 32)

    def test_batch(self):
        data, n = encode([json.dumps(sample()), b"bad",
                          json.dumps(sample(ts="2026-12-12T08:55:48.680323+00:00"))], "s72")
        rows = {r["metric"]["__name__"]: r for r in map(json.loads, data.splitlines())}
        self.assertEqual(n, 2)
        self.assertEqual(rows["charge05_out_volts"]["metric"]["bench"], "s72")
        self.assertEqual(len(rows["charge05_out_volts"]["timestamps"]), 2)
        self.assertNotIn("charge05_gate_volts", rows)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.jsonl"
            p.write_text(json.dumps(sample())+"\n")
            with patch("uart_grafana.send") as send:
                self.assertTrue(upload(p, "http://localhost:8428", "s72", threading.Event(), True))
                send.assert_called_once()
            with patch("uart_grafana.send", side_effect=OSError("unavailable")):
                self.assertFalse(upload(p, "http://localhost:8428", "s72", threading.Event(), True))


if __name__ == "__main__":
    unittest.main()
