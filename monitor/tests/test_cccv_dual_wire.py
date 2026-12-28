"""Offline compatibility checks for experimental dual 12-bit observer frames."""
import os
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'opi'))
from uart_bridge import make_observer_parser
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from uart_tui import validate


def frame(dual=False, adc=False, cc=2500, duty=1237):
    fields = [100, 110, 500, 110, 470, 470, 460, 465, 471,
              502, 2048, 470, 456, 12000]
    if adc:
        fields += [54, 456, 456, 3648]
        for _ in range(8):
            fields += [456, 10]
    if dual:
        fields += [cc, duty]
    body = '@' + ','.join(map(str, fields))
    crc = 0
    for c in body.encode():
        crc ^= c
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return (body + ',' + str(crc) + '\n').encode()


class DualObserverWireTest(unittest.TestCase):
    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_legacy_and_dual_wire(self):
        parser = make_observer_parser()
        for dual in (False, True):
            for adc in (False, True):
                rows = list(parser(frame(dual, adc)))
                self.assertEqual(len(rows), 1, (dual, adc))
                self.assertEqual(rows[0].get('cccv_dual', False), dual)
                if dual:
                    self.assertEqual(rows[0]['cc_target_ma'], 2500)
                    self.assertEqual(rows[0]['cc_pwm_counts'], 1237)
                    self.assertEqual(validate(json.dumps(dict(rows[0],bridge_monotonic_s=1.0)))['cc_pwm_counts'], 1237)
                if adc:
                    self.assertTrue(rows[0]['cv_adc_capable'])

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_reject_corrupt_crc_and_out_of_range_current(self):
        parser = make_observer_parser()
        self.assertEqual(list(parser(frame(True).replace(b'2500,1237', b'2501,1237'))), [])
        self.assertEqual(list(parser(frame(True, cc=5001))), [])
        self.assertEqual(list(parser(frame(True, duty=4096))), [])
        self.assertEqual(len(list(parser(frame(True)))), 1)


if __name__ == '__main__':
    unittest.main()
