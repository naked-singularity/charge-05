import csv
import io
import struct
import tempfile
import unittest
from pathlib import Path

from monitor.opi.independent_diag_capture import capture
from monitor.opi.independent_diag_wire import HEADER, SYNC, crc16


def frame(seq, tick, values):
    body = HEADER.pack(1, 2, seq, tick, 1, len(values))
    body += struct.pack('<' + 'H' * len(values), *values)
    return SYNC + body + struct.pack('<H', crc16(body))


class CaptureTests(unittest.TestCase):
    def test_streaming_csv_and_gap(self):
        raw = frame(5, 0xfffffffe, (100, 200)) + frame(6, 2, (300,))
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'raw.csv'
            result = capture(io.BytesIO(raw), output, chunk_size=3)
            with output.open(newline='') as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual([int(row['slot']) for row in rows], [4294967294, 4294967295, 2])
        self.assertEqual(result.samples, 3)
        self.assertEqual(result.frames, 2)
        self.assertEqual(result.missing_slots, 2)

    def test_bounded_capture(self):
        raw = frame(0, 10, (1,)) + frame(1, 11, (2,))
        with tempfile.TemporaryDirectory() as temp:
            result = capture(io.BytesIO(raw), Path(temp) / 'raw.csv', max_bytes=len(frame(0, 10, (1,))))
        self.assertEqual(result.frames, 1)

    def test_bad_limit(self):
        with self.assertRaises(ValueError):
            capture(io.BytesIO(b''), 'unused.csv', chunk_size=0)


if __name__ == '__main__':
    unittest.main()
