import struct
import unittest
from monitor.opi.independent_diag_wire import Decoder, HEADER, SYNC, crc16


def packet(seq, values=(0, 512, 1023)):
    body = HEADER.pack(1, 1, seq, 1234, 1, len(values))
    body += struct.pack('<' + 'H' * len(values), *values)
    return SYNC + body + struct.pack('<H', crc16(body))


class TestDiagnosticWire(unittest.TestCase):
    def test_reference_crc(self):
        self.assertEqual(crc16(b'123456789'), 0x29b1)

    def test_fragmented_wrap(self):
        decoder = Decoder()
        out = []
        for value in b'garbage' + packet(65535) + packet(0):
            out.extend(decoder.feed(bytes([value])))
        self.assertEqual([p.sequence for p in out], [65535, 0])
        self.assertEqual(decoder.gaps, 0)

    def test_crc_and_loss(self):
        broken = bytearray(packet(2))
        broken[-3] ^= 1
        decoder = Decoder()
        out = decoder.feed(packet(1) + broken + packet(3))
        self.assertEqual([p.sequence for p in out], [1, 3])
        self.assertEqual(decoder.crc_errors, 1)
        self.assertEqual(decoder.gaps, 1)


if __name__ == '__main__':
    unittest.main()
