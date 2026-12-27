"""Offline CV headroom ZIP analysis without repeating hardware tests."""
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "scripts" / "analyze_cv_capture.py"
spec = importlib.util.spec_from_file_location("analyze_cv_capture", MODULE)
analyzer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyzer)


class TestOfflineHeadroom(unittest.TestCase):
    def test_jsonl_and_zip(self):
        report = {"kind": "cv_closed_no_load", "status": "complete",
                  "seconds": 33, "steps": [
                      {"target_mv": 12000, "measured_median_mv": 12030, "frames": 50},
                      {"target_mv": 13000, "measured_median_mv": 12578, "frames": 60}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "cv.jsonl"
            raw.write_text(json.dumps({"cv_closed_check": report}) + "\n")
            self.assertEqual(analyzer.analyze(raw)["analysis"]["upper_setpoint_tracking_shortfall_mv"], 422)
            archive = root / "capture.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.write(raw, "session/cv.jsonl")
            self.assertEqual(analyzer.analyze(archive)["step_count"], 2)

    def test_missing_cv_report_is_explicit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.jsonl"
            path.write_text('{"observer":true}\n')
            with self.assertRaisesRegex(ValueError, "No CV no-load report"):
                analyzer.analyze(path)


if __name__ == "__main__":
    unittest.main()
