"""Offline extrema retention and chronology tests."""
import unittest
from pathlib import Path
from monitor.opi.independent_diag_plot import extrema_envelope


class EnvelopeTests(unittest.TestCase):
    def test_preserves_peak_and_dip(self):
        samples = [(i, 500) for i in range(10000)]
        samples[1200] = (1200, 1023)
        samples[8999] = (8999, 0)
        output = extrema_envelope(samples, 200)
        self.assertLessEqual(len(output), 200)
        self.assertIn((1200, 1023), output)
        self.assertIn((8999, 0), output)
        self.assertEqual([i for i, _ in output], sorted(i for i, _ in output))

    def test_small_input_and_limits(self):
        samples = [(0, 3), (1, 5)]
        self.assertEqual(extrema_envelope(samples, 2), samples)
        with self.assertRaises(ValueError):
            extrema_envelope(samples, 1)

    def test_scope_uses_envelope_y_values(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from PySide6 import QtWidgets
            from monitor.independent_scope import Scope
        except ImportError:
            self.skipTest('Qt dependencies not installed')
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        scope = Scope(port=0)
        scope.history[4].extend((i, 1023 if i == 1200 else 0 if i == 8999 else 500) for i in range(10000))
        scope.refresh()
        x, y = scope.curves[4].getData()
        self.assertEqual(len(x), len(y))
        self.assertLessEqual(len(x), 4000)
        self.assertIn(0.0, y)
        self.assertIn(1023 * 5.0 / 1024.0 * (12.2 / 2.2), y)
        scope.close()

    def test_scope_raw_capture_preserves_original_jsonl(self):
        import json
        import os
        import tempfile
        import zipfile
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from PySide6 import QtWidgets
            from monitor.independent_scope import Scope
        except ImportError:
            self.skipTest('Qt dependencies not installed')
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        scope = Scope(port=0)
        row = {'source': 'attiny404_cycle', 'tick': 12, 'sequence': 1, 'dropped': 0,
               'samples': [[4, 123]] * 14}
        payload = (json.dumps(row) + '\n').encode()
        class Data:
            def data(self):
                return payload
        class FakeSocket:
            def readAll(self):
                return Data()
        scope.socket = FakeSocket()
        scope.toggle_capture()
        scope.receive()
        scope.stop_capture()
        self.assertEqual(scope.capture_path.read_bytes(), payload)
        from monitor.opi.independent_diag_archive import archive_jsonl
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'capture.zip'
            archive_jsonl(scope.capture_path, dest)
            with zipfile.ZipFile(dest) as archive:
                self.assertEqual(archive.read('capture.jsonl'), payload)
        scope.close()


if __name__ == '__main__':
    unittest.main()
