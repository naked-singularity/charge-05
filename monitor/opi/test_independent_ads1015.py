"""ADS1015 offline register protocol regression, no I2C hardware opened."""
import struct
import unittest
from unittest.mock import patch
from monitor.opi.independent_ads1015 import ADS1015


class ADSOfflineTests(unittest.TestCase):
    def test_four_channels_and_signed_code(self):
        for channel in range(4):
            ads = ADS1015()
            ads.fd = 77
            config = []
            reads = iter((struct.pack('>H', 0x8000), struct.pack('>H', 0xFF00)))
            with patch('monitor.opi.independent_ads1015.os.write', side_effect=lambda fd, value: config.append(value)), \
                 patch('monitor.opi.independent_ads1015.os.read', side_effect=lambda fd, count: next(reads)):
                stamp, code, volts = ads.sample(channel)
            self.assertEqual(code, -16)
            self.assertAlmostEqual(volts, -0.032)
            self.assertGreater(stamp, 0)
            self.assertEqual(config[0][0], 1)
            self.assertEqual((struct.unpack('>H', config[0][1:])[0] >> 12) & 7, channel + 4)

    def test_invalid_channel(self):
        ads = ADS1015()
        ads.fd = 77
        with self.assertRaises(ValueError):
            ads.sample(4)


if __name__ == '__main__':
    unittest.main()
