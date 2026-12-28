import struct
import unittest
from monitor.opi.independent_diag_wire import Decoder, HEADER, SYNC, crc16


def packet(seq, values=(0, 512, 1023), tick=1234):
    body = HEADER.pack(1, 1, seq, tick, 1, len(values))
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

    def test_sample_gap_and_tick_wrap(self):
        decoder = Decoder()
        decoder.feed(packet(1, (7, 8), tick=0xfffffffe))
        decoder.feed(packet(2, (9,), tick=2))
        self.assertEqual(decoder.sample_gaps, 2)
        self.assertEqual(decoder.tick_discontinuities, 1)

    def test_interleaved_channel_clocks(self):
        decoder = Decoder()
        def channel_frame(channel, seq, tick):
            body = HEADER.pack(1, channel, seq, tick, 2, 2) + struct.pack('<HH', 11, 12)
            return SYNC + body + struct.pack('<H', crc16(body))
        frames = (channel_frame(1, 0, 1) + channel_frame(2, 1, 2) +
                  channel_frame(1, 2, 5) + channel_frame(2, 3, 6))
        self.assertEqual(len(decoder.feed(frames)), 4)
        self.assertEqual(decoder.tick_discontinuities, 0)
        self.assertEqual(decoder.sample_gaps, 0)

    def test_contiguous_frames(self):
        decoder = Decoder()
        decoder.feed(packet(1, (7, 8), tick=100))
        decoder.feed(packet(2, (9,), tick=102))
        self.assertEqual(decoder.sample_gaps, 0)
        self.assertEqual(decoder.tick_discontinuities, 0)


if __name__ == '__main__':
    unittest.main()
