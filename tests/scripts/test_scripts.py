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
        ast.parse((ROOT / 'scripts/opi/charge05-check-hex').read_text())

    def test_upload_and_failure_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'ssh').write_text('#!/bin/sh\nprintf "ssh %s\\n" "$*" >> "$TRACE"\ncase "$*" in *mktemp*) echo /tmp/charge05.Abc12345;; *"charge05-uart write"*) exit "'+'$'+'{MOCK_RC:-0}";; esac\n')
            (p / 'scp').write_text('#!/bin/sh\nprintf "scp %s\\n" "$*" >> "$TRACE"\n')
            for name in ('ssh', 'scp'):
                (p / name).chmod(0o755)
            fw = p / 'test image.hex'
            fw.write_text(':0100000000FF\n:00000001FF\n')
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

    def test_probe_restores_logger_on_failure_and_refuses_busy_uart(self):
        """Isolated fake systemctl/avrdude/fuser, with real flock."""
        import fcntl
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            lock = p / 'locks'
            lock.mkdir()
            for name in ('operation.lock', 'uart.lock'):
                (lock / name).touch()
            config = p / 'conf.sh'
            config.write_text('export CHARGE_PORT=/dev/null CHARGE_GPIOCHIP=/dev/zero\n')
            fake = p / 'bin'
            fake.mkdir()
            commands = {
                'systemctl': '''#!/bin/sh
printf 'systemctl %s\\n' "$*" >> "$TRACE"
case "$*" in
  *"ActiveState"*) echo "${MOCK_STATE:-active}";;
  *"LoadState"*) echo loaded;;
  is-active*) exit 1;;
  start*) flock -n "$UART_LOCK" true;;
esac
''',
                'avrdude': '#!/bin/sh\nexit 99\n',
                'runuser': '#!/bin/sh\nexit 99\n',
                'fuser': '#!/bin/sh\nexit "${MOCK_FUSER:-1}"\n',
                'charge05-avrdude': '#!/bin/sh\nprintf "flash %s\\n" "$*" >> "$TRACE"\nexit "${MOCK_FLASH_RC:-0}"\n',
            }
            for name, body in commands.items():
                (fake / name).write_text(body)
                (fake / name).chmod(0o755)
            source = (ROOT / 'scripts/opi/charge05-uart').read_text()
            source = source.replace('[[ $EUID == 0 ]]', 'true', 1)
            source = source.replace('/etc/charge05/charge05.conf.sh', str(config))
            source = source.replace('/run/lock/charge05/', str(lock) + '/')
            source = source.replace('/usr/local/bin/charge05-avrdude', str(fake / 'charge05-avrdude'))
            script = p / 'coordinator'
            script.write_text(source)
            for label, code, overrides, expect_flash, expect_restore in (
                ('success', 0, {}, True, True),
                ('flash-error', 9, {'MOCK_FLASH_RC': '9'}, True, True),
                ('port-busy', 1, {'MOCK_FUSER': '0'}, False, True),
                ('inactive', 0, {'MOCK_STATE': 'inactive'}, True, False),
            ):
                trace = p / label
                env = dict(os.environ, PATH=f'{fake}:{os.environ["PATH"]}',
                           TRACE=str(trace), UART_LOCK=str(lock/'uart.lock'), SUDO_USER='operator', **overrides)
                proc = subprocess.run(['bash', str(script), 'probe'], env=env)
                self.assertEqual(proc.returncode, code, label)
                log = trace.read_text()
                self.assertEqual('flash -v -n' in log, expect_flash, label)
                self.assertEqual('systemctl start charge05-monitor@operator.service' in log, expect_restore, label)
            trace = p / 'operation-busy'
            with (lock/'operation.lock').open('r+') as held:
                fcntl.flock(held.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                env = dict(os.environ, PATH=f'{fake}:{os.environ["PATH"]}', TRACE=str(trace),
                           UART_LOCK=str(lock/'uart.lock'), SUDO_USER='operator')
                proc = subprocess.run(['bash', str(script), 'probe'], env=env)
                self.assertNotEqual(proc.returncode, 0)
                self.assertFalse(trace.exists(), 'must not stop service or reset with operation lock held')

    def test_hex_validation(self):
        import runpy
        validate = runpy.run_path(str(ROOT / 'scripts/opi/charge05-check-hex'))['validate']
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'sample.hex'
            for sample, good in (
                (':0100000000FF\n:00000001FF\n', True),
                (':0100000000FE\n:00000001FF\n', False),
                (':00000001FF\n', False),
                (':0100000000FF\n', False),
                (':01800000007F\n:00000001FF\n', False),
                (':0100000000FF\n:0100000000FF\n:00000001FF\n', False),
                (':0100000000FF\n:00000001FF\n:0100010000FE\n', False),
            ):
                path.write_text(sample)
                if good:
                    self.assertEqual(validate(path), 1)
                else:
                    with self.assertRaises(ValueError):
                        validate(path)

    def test_invalid_hex_never_calls_ssh(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/'ssh').write_text('#!/bin/sh\nexit 99\n')
            (p/'ssh').chmod(0o755)
            path = p/'bad.hex'
            path.write_text('not an Intel HEX\n')
            env = dict(os.environ, PATH=f'{p}:{os.environ["PATH"]}', CHARGE_HOST='glia')
            result = subprocess.run(['bash', str(ROOT/'scripts/remote.sh'), 'write', str(path)], env=env)
            self.assertEqual(result.returncode, 2)
