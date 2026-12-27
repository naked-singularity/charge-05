"""Regression: CV telemetry faults retain evidence and still abort."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "opi"))
from cv_closed_loop import ConnectedCVTrial, LOAD, NO_LOAD


def frame(seq=10, errors=0, gaps=0):
    return dict(seq=seq, diag_errors=errors, diag_discontinuities=gaps,
                cv_isolated=True, cv_adc_capable=True, echo_mv=12000,
                psu_mv=12000, psu_min_mv=11980, psu_max_mv=12020,
                vdd_mv=5039, load_pct=0)


class Fixture:
    failed = False
    closed = False

    def __init__(self):
        self.commands = []

    def set_virtual(self, value):
        self.commands.append(value)

    def set(self, value):
        self.commands.append(value)

    def set_virtual(self, value):
        self.commands.append(value)


class TestCVFaultDiagnostics(unittest.TestCase):
    def test_crc_and_seq_fault_after_load_command(self):
        fixture = Fixture()
        trial = ConnectedCVTrial(LOAD, object(), frame(), 100.0,
                                 lambda mv: True, fixture)
        trial.ready_next(100.0)
        trial.observe(frame(seq=11), 100.02)
        trial.observe(frame(seq=13, errors=1, gaps=1), 100.25)
        self.assertIsNotNone(trial.finished)
        self.assertEqual(trial.status, "telemetry/CRC/sequence discontinuity")
        event = next(x for x in trial.report(100.25)["commands"]
                     if x["event"] == "telemetry_failure_diagnostic")
        self.assertEqual(event["seq_delta"], 2)
        self.assertEqual(event["crc_errors_delta"], 1)
        self.assertEqual(event["discontinuities_delta"], 1)
        self.assertEqual(event["requested_load_pct"], 0)
        self.assertEqual(event["reported_load_pct"], 0)
        self.assertAlmostEqual(event["seconds_since_load_command"], .25)
        self.assertFalse(trial.report(100.25)["physical_off_verified"])
        self.assertEqual(fixture.commands[-1], 0)

    def test_sequence_only_fault_still_aborts(self):
        trial = ConnectedCVTrial(NO_LOAD, object(), frame(), 0.0,
                                 lambda mv: True)
        trial.observe(frame(seq=12), .01)
        self.assertEqual(trial.status, "telemetry/CRC/sequence discontinuity")
        event = next(x for x in trial.report(.01)["commands"]
                     if x["event"] == "telemetry_failure_diagnostic")
        self.assertEqual(event["crc_errors_delta"], 0)
        self.assertEqual(event["seq_delta"], 2)
        self.assertIsNone(event["seconds_since_load_command"])

    def test_valid_sequence_does_not_abort(self):
        trial = ConnectedCVTrial(NO_LOAD, object(), frame(), 0.0,
                                 lambda mv: True)
        trial.observe(frame(seq=11), .01)
        self.assertIsNone(trial.finished)


if __name__ == "__main__":
    unittest.main()
