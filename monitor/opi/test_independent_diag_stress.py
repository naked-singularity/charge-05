"""Deterministic synthetic sustained-rate regression; no hardware or sleeps."""
import struct
import unittest
from monitor.opi.independent_diag_wire import Decoder, crc16


def packet(sequence):
    body = struct.pack('<BHIH14H', 2, sequence & 65535,
                       (sequence * 14) & 0xffffffff, 0, *range(14))
    return b'\xa5\x5a' + body + struct.pack('<H', crc16(body))


class StreamStressTests(unittest.TestCase):
    def test_five_seconds_at_nominal_cycle_rate(self):
        decoder = Decoder()
        payload = b''.join(packet(i) for i in range(10000))
        result = []
        for i in range(0, len(payload), 173):
            result.extend(decoder.feed(payload[i:i + 173]))
        self.assertEqual(len(result), 10000)
        self.assertEqual((decoder.crc_errors, decoder.invalid, decoder.gaps), (0, 0, 0))
        self.assertEqual(result[-1].tick, 9999 * 14)

    def test_corruption_recovers_at_next_sync(self):
        decoder = Decoder()
        damaged = bytearray(packet(5))
        damaged[12] ^= 0x80
        result = decoder.feed(packet(4) + bytes(damaged) + packet(6))
        self.assertEqual([frame.sequence for frame in result], [4, 6])
        self.assertEqual(decoder.crc_errors, 1)
        self.assertEqual(decoder.gaps, 1)


if __name__ == '__main__':
    unittest.main()
