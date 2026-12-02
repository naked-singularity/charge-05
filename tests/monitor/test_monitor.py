import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'monitor'))
from monitor import Logger, parse_t1, MASK

class MonitorTest(unittest.TestCase):
    def test_parse(self):
        r = parse_t1('T1,123,7,8330,4860,12,13,1,9,2,3')
        self.assertAlmostEqual(r['voltage_v'], 13.794, places=2)
        self.assertAlmostEqual(r['sensor_current_a'], 3.479, places=1)
        self.assertEqual(r['mode'], 'RECOVERY')
        self.assertEqual((r['overcurrent'], r['pulse_up']), (1, 1))
        for bad in ('T1,0', 'T1,0,0,10231,0,0,0,0,0,0,0', 'T1,0,0,0,0,0,0,3,0,0,0'):
            with self.assertRaises(ValueError): parse_t1(bad)

    def test_logger(self):
        with tempfile.TemporaryDirectory() as d:
            l = Logger(d, -1)
            t = '2026-12-01T23:59:59.000+00:00'
            l.new_session('test', t)
            def row(ms, seq, stamp=t):
                l.line(f'T1,{ms},{seq},8330,4860,12,13,1,9,2,3', stamp, 100)
            row(MASK-100, MASK-1); row(99, 1); row(99, 1)
            row(20, 0); l.line('T1,bad', t)
            row(220, 1, '2026-12-02T00:00:00.000+00:00'); l.close()
            with open(Path(d)/'samples-2026-12-01.csv') as f: records=list(csv.DictReader(f))
            self.assertEqual(len(records), 3)
            self.assertEqual(records[1]['missing'], '2')
            self.assertNotEqual(records[1]['session'], records[2]['session'])
            self.assertEqual(records[0]['charge_current_a'], str(-float(records[0]['sensor_current_a'])))
            with open(Path(d)/'events-2026-12-01.jsonl') as f: events=[json.loads(x) for x in f]
            self.assertIn('invalid_sample', [x['kind'] for x in events])
            self.assertIn('duplicate', [x['kind'] for x in events])
            self.assertTrue((Path(d)/'samples-2026-12-02.csv').exists())

if __name__ == '__main__': unittest.main()
