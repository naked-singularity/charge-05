import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from uart_grafana import encode, upload, metrics, send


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
        _, v = metrics(sample(vdd_mv=5075,intref_sum=8063,adc_calibrated=False))
        self.assertAlmostEqual(v['vdd_volts'],5.075)
        self.assertEqual(v['intref_sum'],8063)
        self.assertEqual(v['adc_calibrated'],0)

    def test_batch(self):
        data, n = encode([json.dumps(sample()), b"bad",
                          json.dumps(sample(ts="2026-12-12T08:55:48.680323+00:00"))], "s72")
        rows = {r["metric"]["__name__"]: r for r in map(json.loads, data.splitlines())}
        self.assertEqual(n, 2)
        self.assertEqual(rows["charge05_out_volts"]["metric"]["bench"], "s72")
        self.assertEqual(len(rows["charge05_out_volts"]["timestamps"]), 2)
        self.assertNotIn("charge05_gate_volts", rows)

    def test_dashboard_metrics(self):
        dashboard = json.loads((Path(__file__).parent/"grafana/dashboard.json").read_text())
        _, available = metrics(sample(gate_mv=2500))
        for panel in dashboard["panels"]:
            for target in panel["targets"]:
                name = re.search(r"charge05_(\w+)\{", target["expr"]).group(1)
                self.assertIn(name, available)

    def test_http_import(self):
        received = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append((self.path, self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(204)
                self.end_headers()
            def log_message(self, *args):
                pass
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.handle_request)
            worker.start()
            try:
                data, _ = encode([json.dumps(sample())], "s72")
                send("http://127.0.0.1:"+str(server.server_port), data)
                self.assertEqual(received, [("/api/v1/import", data)])
            finally:
                worker.join(5)
                self.assertFalse(worker.is_alive())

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
