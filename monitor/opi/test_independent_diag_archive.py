import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from monitor.opi.independent_diag_archive import archive_jsonl


class ArchiveTests(unittest.TestCase):
    def test_lossless_raw_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'data.jsonl'
            dest = Path(tmp) / 'data.zip'
            rows = [
                {'source': 'attiny404_cycle', 'tick': 0xfffffffc, 'sequence': 2,
                 'dropped': 1, 'samples': [[4, 512]] * 14},
                {'source': 'ads1015', 'channel': 1, 'code': -16, 'host_monotonic_ns': 100},
                {'source': 'ads1015_loss'},
            ]
            original = ''.join(json.dumps(r) + '\n' for r in rows).encode() + b'not-json\n'
            src.write_bytes(original)
            self.assertEqual(archive_jsonl(src, dest), (3, 15, 2, 1))
            with zipfile.ZipFile(dest) as archive:
                self.assertEqual(archive.read('capture.jsonl'), original)
                self.assertEqual(json.loads(archive.read('metadata.json'))['samples'], 15)
                csv = archive.read('samples.csv').decode()
                self.assertIn('attiny404_cycle,4,0,512,2', csv)
                self.assertIn('ads1015,1,100,-16,', csv)


if __name__ == '__main__':
    unittest.main()
