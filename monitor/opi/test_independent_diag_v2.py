"""Offline regression for 14-slot diagnostic UART v2 cycles."""
import struct
import unittest
import io
import csv
import tempfile
from pathlib import Path
from monitor.opi.independent_diag_capture import capture

from monitor.opi.independent_diag_wire import CYCLE_MUX, Cycle, Decoder, crc16


def encode(seq, tick, dropped=0, values=tuple(range(14))):
    body = struct.pack('<BHIH', 2, seq, tick, dropped) + struct.pack('<14H', *values)
    return b'\xa5\x5a' + body + struct.pack('<H', crc16(body))


class DiagnosticV2Tests(unittest.TestCase):
    def test_partial_and_complete_cycle(self):
        decoder = Decoder()
        packet = encode(42, 28011, 3)
        self.assertEqual(decoder.feed(packet[:9]), [])
        result = decoder.feed(packet[9:])
        self.assertEqual(result, [Cycle(42, 28011, 3, tuple(zip(CYCLE_MUX, range(14))))])
        self.assertEqual(decoder.gaps, 0)

    def test_crc_resync_and_gap(self):
        decoder = Decoder()
        broken = bytearray(encode(3, 14))
        broken[15] ^= 1
        result = decoder.feed(bytes(broken) + encode(4, 28) + encode(6, 56))
        self.assertEqual([item.sequence for item in result], [4, 6])
        self.assertEqual(decoder.crc_errors, 1)
        self.assertEqual(decoder.gaps, 1)

    def test_capture_v2_raw_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'capture.csv'
            stats = capture(io.BytesIO(encode(5, 140, 2)), target, chunk_size=7)
            self.assertEqual((stats.frames, stats.samples, stats.missing_slots), (1, 14, 28))
            with target.open(newline='') as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(rows[0], {'channel':'4', 'sequence':'5', 'slot':'140', 'adc_code':'0'})
            self.assertEqual(rows[-1]['slot'], '153')

    def test_invalid_adc_code(self):
        decoder = Decoder()
        self.assertEqual(decoder.feed(encode(1, 0, values=(1024,) + tuple(range(13)))), [])
        self.assertEqual(decoder.invalid, 1)


if __name__ == '__main__':
    unittest.main()
