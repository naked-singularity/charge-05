"""Run the real pyserial read loop on a Linux pseudo-terminal, never on GPIO."""
import csv
import json
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]

class SerialLoopTest(unittest.TestCase):
    def test_fragment_silence_resume_oversize_and_shutdown(self):
        import serial  # fail clearly if test dependencies are missing
        master, slave = pty.openpty()
        process = None
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            def events():
                found = []
                for path in out.glob('events-*.jsonl'):
                    for line in path.read_text().splitlines():
                        try:
                            found.append(json.loads(line))
                        except ValueError:
                            pass  # file can be read during a flush
                return found
            def rows():
                result = []
                for path in out.glob('samples-*.csv'):
                    with path.open(newline='') as stream:
                        result.extend(csv.DictReader(stream))
                return result
            def wait_for(predicate):
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    if predicate():
                        return
                    if process.poll() is not None:
                        self.fail(f'logger exited: {process.returncode}')
                    time.sleep(0.05)
                self.fail(f'timed out; events={events()}; rows={rows()}')
            with (out/'process.log').open('w+') as log:
                try:
                    process = subprocess.Popen([sys.executable, str(ROOT/'monitor/monitor.py'),
                        '--port', os.ttyname(slave), '--out', d, '--idle-seconds', '0.3',
                        '--charge-sign', '-1'], stdout=log, stderr=log)
                    wait_for(lambda: any(e['kind']=='telemetry_silent' for e in events()))
                    os.write(master, b'T1,100,1,8330,4860,12,13,1,9,2')
                    time.sleep(0.1)
                    os.write(master, b',3\n')
                    wait_for(lambda: any(e['kind']=='telemetry_resumed' for e in events()))
                    # A giant unterminated line must not let a valid-looking suffix
                    # masquerade as a fresh T1 frame.
                    os.write(master, b'X'*600)
                    wait_for(lambda: any(e['kind']=='oversize_fragment' for e in events()))
                    os.write(master, b'T1,200,2,8330,4860,12,13,1,9,2,3\n')
                    os.write(master, b'T1,300,3,8330,4860,12,13,1,9,2,3\n')
                    wait_for(lambda: any(r.get('seq')=='3' for r in rows()))
                    self.assertEqual([r['seq'] for r in rows()], ['1','3'])
                    self.assertEqual(rows()[1]['missing'], '1')
                    self.assertAlmostEqual(float(rows()[0]['charge_current_a']),
                        -float(rows()[0]['sensor_current_a']))
                    process.terminate()
                    self.assertEqual(process.wait(timeout=8), 0)
                    self.assertTrue(any(e['kind']=='logger_stop' for e in events()))
                finally:
                    if process is not None and process.poll() is None:
                        process.kill()
                        process.wait()
                    os.close(master)
                    os.close(slave)
