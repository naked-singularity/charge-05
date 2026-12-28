"""Offline extrema retention and chronology tests."""
import unittest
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


if __name__ == '__main__':
    unittest.main()
