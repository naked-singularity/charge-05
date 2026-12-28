"""Offline CV dynamics analyzer does not send commands or infer plant stability."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/analyze_cv_dynamics.py'
spec = importlib.util.spec_from_file_location('cv_dynamics_offline', SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TestDynamics(unittest.TestCase):
    def setUp(self):
        self.report = dict(kind='cv_closed_loaded_setpoint', status='complete', run_id=1,
                           steps=[dict(index=1, target_mv=12000, load_duty_pct=50,
                                       final_window_median_mv=11990, frames=20),
                                  dict(index=2, target_mv=11000, load_duty_pct=50,
                                       final_window_median_mv=11020, frames=20,
                                       settling_to_observed_final_envelope_s=0.4)])

    def test_gain_and_no_open_loop_claim(self):
        result = module.analyze(self.report)
        self.assertAlmostEqual(result['steps'][1]['observed_static_gain_vout_per_target'], .97)
        self.assertEqual(result['steps'][1]['observed_settling_s'], .4)
        self.assertIn('not open-loop', result['limitations'][2])

    def test_jsonl_and_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'session.jsonl'
            source.write_text(json.dumps({'cv_closed_check':self.report})+'\n')
            self.assertEqual(len(list(module.records(source))), 1)
            archive = Path(tmp)/'capture.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                z.write(source, arcname='session.jsonl')
                z.writestr('../escape.summary.json', json.dumps(self.report))
            self.assertEqual(len(list(module.records(archive))), 1)

    def test_missing_step_data(self):
        self.report['steps'].append(dict(index=3, frames=0))
        self.assertEqual(len(module.analyze(self.report)['steps']), 2)


if __name__ == '__main__':
    unittest.main()
