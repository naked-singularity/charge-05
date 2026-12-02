"""Syntax and mocked SSH tests. No actual hardware or remote commands."""
import ast
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

class ScriptTest(unittest.TestCase):
    def test_syntax(self):
        for path in (ROOT / 'scripts').rglob('*'):
            if path.is_file() and (path.suffix == '.sh' or path.name in (
                'charge05-uart', 'charge05-monitor-run', 'charge05-manual-monitor', 'charge05-check')):
                subprocess.run(['bash', '-n', str(path)], check=True)
        ast.parse((ROOT / 'scripts/opi/charge05-avrdude').read_text())

    def test_upload_and_failure_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'ssh').write_text('#!/bin/sh\nprintf "ssh %s\\n" "$*" >> "$TRACE"\ncase "$*" in *mktemp*) echo /tmp/charge05.Abc12345;; *"charge05-uart write"*) exit "'+'$'+'{MOCK_RC:-0}";; esac\n')
            (p / 'scp').write_text('#!/bin/sh\nprintf "scp %s\\n" "$*" >> "$TRACE"\n')
            for name in ('ssh', 'scp'):
                (p / name).chmod(0o755)
            fw = p / 'test image.hex'
            fw.write_text(':00000001FF\n')
            for code in (0, 7):
                trace = p / f'trace-{code}'
                env = dict(os.environ, PATH=f'{p}:{os.environ["PATH"]}', TRACE=str(trace), MOCK_RC=str(code), CHARGE_HOST='glia')
                result = subprocess.run(['bash', str(ROOT / 'scripts/remote.sh'), 'write', str(fw)], env=env)
                self.assertEqual(result.returncode, code)
                log = trace.read_text()
                self.assertIn('scp -- ', log)
                self.assertIn('charge05-uart write', log)
                self.assertIn("rm -rf -- '/tmp/charge05.Abc12345'", log)

    def test_backup_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'backup.hex'
            path.write_text('existing')
            result = subprocess.run(['bash', str(ROOT / 'scripts/remote.sh'), 'backup', str(path)], env=dict(os.environ, CHARGE_HOST='glia'))
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_text(), 'existing')
