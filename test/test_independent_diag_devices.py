import os
import struct
import unittest
from unittest.mock import patch

from monitor.opi.independent_diag_device import DiagnosticUART
from monitor.opi.independent_ads1015 import ADS1015


class DeviceTests(unittest.TestCase):
    def test_uart_is_isolated_from_control_port(self):
        with self.assertRaises(ValueError):
            DiagnosticUART('/dev/ttyS3')
        self.assertEqual(DiagnosticUART().path, '/dev/ttyS2')

    def test_ads_config_and_signed_result(self):
        adc = ADS1015()
        adc.fd = 42
        config = []
        def fake_write(fd, data):
            config.append(data)
            return len(data)
        reads = iter((b'\x80\x00', b'\xff\xf0'))
        with patch('os.write', side_effect=fake_write), patch('os.read', side_effect=lambda *_: next(reads)):
            stamp, raw, volts = adc.sample(2)
        self.assertGreater(stamp, 0)
        self.assertEqual(raw, -1)
        self.assertEqual(volts, -0.002)
        self.assertEqual(config[0], struct.pack('>BH', 1, 0x8000 | (6 << 12) | 0x0200 | 0x0100 | 0x00e0 | 3))

    def test_ads_address_validation(self):
        with self.assertRaises(ValueError):
            ADS1015(address=0x50)
        with self.assertRaises(ValueError):
            ADS1015(path='/dev/i2c-1')


if __name__ == '__main__':
    unittest.main()
