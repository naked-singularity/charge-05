"""Offline feasibility bounds for the proposed ACS712 analog CC path.

Not a controller, safety protection, or proof of analog-loop stability.
Run: python3 -m unittest discover -s monitor/tests -p 'test_cccv_analog_limits.py'
"""
import unittest

ACS_MV_PER_A = 100.0
CC_DIVIDER = 2.0
CC_MV_PER_A = ACS_MV_PER_A / CC_DIVIDER


def cc_sensor_mv(current_a, zero_mv):
    """Nominal comparator input after an isolated 1:2 ACS branch."""
    return zero_mv / CC_DIVIDER + CC_MV_PER_A * current_a


def cc_threshold_mv(limit_a, measured_zero_mv):
    """Comparator threshold, NOT a ground-referenced DAC voltage."""
    return measured_zero_mv / CC_DIVIDER + CC_MV_PER_A * limit_a


def cc_trip(current_a, limit_a, sensor_zero_mv, reference_zero_mv):
    """Ideal comparator only: measured > threshold."""
    return cc_sensor_mv(current_a, sensor_zero_mv) > cc_threshold_mv(limit_a, reference_zero_mv)


def minimum_load_voltage(passive_psu_v, current_a, series_ohm):
    """Best-case load voltage without ADJ authority, excluding nonlinear drops."""
    if current_a < 0 or series_ohm < 0:
        raise ValueError("negative current or resistance")
    return passive_psu_v - current_a * series_ohm


class AnalogCCFeasibilityTests(unittest.TestCase):
    def test_zero_tracking_is_rail_ratiometric(self):
        for zero_mv in (2300.0, 2500.0, 2700.0):
            self.assertAlmostEqual(cc_sensor_mv(0, zero_mv), cc_threshold_mv(0, zero_mv))
            self.assertFalse(cc_trip(5, 5, zero_mv, zero_mv))
            self.assertTrue(cc_trip(5.01, 5, zero_mv, zero_mv))

    def test_reference_mismatch_is_current_error(self):
        # 10 mV raw zero mismatch -> 5 mV comparator mismatch -> 0.1 A.
        self.assertAlmostEqual((cc_threshold_mv(5, 2510) - cc_threshold_mv(5, 2500)) / CC_MV_PER_A, 0.1)
        self.assertTrue(cc_trip(4.91, 5, 2510, 2500))

    def test_opamp_input_offset(self):
        self.assertAlmostEqual(5.0 / CC_MV_PER_A, 0.1)

    def test_current_voltage_examples(self):
        self.assertAlmostEqual(cc_sensor_mv(0, 2500), 1250)
        self.assertAlmostEqual(cc_sensor_mv(3, 2500), 1400)
        self.assertAlmostEqual(cc_sensor_mv(5, 2500), 1500)
        self.assertAlmostEqual(cc_sensor_mv(10, 2500), 1750)

    def test_passive_floor_headroom(self):
        self.assertAlmostEqual(minimum_load_voltage(10.0, 5, 0.1), 9.5)
        self.assertLess(minimum_load_voltage(10.0, 5, 0.1), 10.5)

    def test_invalid_series_values(self):
        with self.assertRaises(ValueError):
            minimum_load_voltage(10, -1, 0.1)
        with self.assertRaises(ValueError):
            minimum_load_voltage(10, 1, -0.1)


if __name__ == "__main__":
    unittest.main()
