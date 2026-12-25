import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(base),str(base/'opi')]
import uart_bridge, uart_tui

def frame(n):
    raw=('@%d,10,20,30,600,50,598,602,599'%n).encode()
    crc=0
    for byte in raw:
        crc ^= byte
        for _ in range(8):
            crc=((crc<<1)&255) ^ (7 if crc>=128 else 0)
    return raw+b','+str(crc).encode()+b'\n'

class Diagnostic(unittest.TestCase):
    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_stream(self):
        feed=uart_bridge.make_observer_parser()
        a=frame(65535)
        self.assertEqual(list(feed(a[:7])),[])
        rows=list(feed(a[7:]+frame(0)+frame(1).replace(b'600',b'601')+frame(2)))
        self.assertEqual([r['seq'] for r in rows],[65535,0,2])
        self.assertEqual(rows[-1]['diag_errors'],1)
        self.assertEqual(rows[-1]['diag_discontinuities'],1)
        with tempfile.TemporaryDirectory() as d:
            report=uart_tui.BurstReport(Path(d)/'x.jsonl')
            for n,r in enumerate(rows):
                report.add(uart_tui.validate(json.dumps(r)),n)
            data=json.loads((Path(d)/'x-diag.summary.json').read_text())
            self.assertEqual(data['frames'],3)
            self.assertEqual(data['received_psu_burst_samples_s'],64)
            self.assertGreater(data['worst_burst_pp_mv'],0)

    @unittest.skipUnless(os.getenv('CI') or os.getenv('CHARGE05_BUILD_TEST'), 'AVR build in CI')
    def test_avr_profiles(self):
        import subprocess
        subprocess.run([sys.executable,'-m','platformio','run','-e','adj-diag','-e','adj-observer'],cwd=base.parent,check=True)

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux termios2')
    def test_pty_rate(self):
        import pty
        master,slave=pty.openpty()
        try:
            fd=uart_bridge.open_uart(os.ttyname(slave))
            os.close(fd)
        finally:
            os.close(slave)
            os.close(master)

class CVFixtureTest(__import__('unittest').TestCase):
    def test_fixture_scale_and_crc(self):
        import runpy, os
        from pathlib import Path
        from unittest.mock import patch
        with patch.dict(os.environ,dict(CHARGE05_OBSERVER='1',CHARGE05_DIAG='1',CHARGE05_CV_REF_MV='2500')):
            parse=runpy.run_path(str(Path(__file__).resolve().parents[1]/'opi'/'uart_bridge.py'))['make_observer_parser']()
            body=b'@7,100,500,101,437,200,435,439,437,505,2914'
            crc=0
            for b in body:
                crc ^= b
                for _ in range(8):
                    crc=((crc<<1)^(7 if crc&128 else 0))&255
            frame=body+b','+str(crc).encode()+b'\n'
            self.assertEqual(list(parse(frame.replace(b'2914',b'2915')+frame[:10])),[])
            row,=parse(frame[10:])
            self.assertEqual(row['vdd_mv'],5069)
            self.assertEqual(row['psu_mv'],round(437*2500*61/(505*11)))
            self.assertEqual(row['diag_errors'],1)
            import json, uart_tui
            validated=uart_tui.validate(json.dumps(row))
            self.assertEqual(validated['pwm_counts'],2914)
            self.assertEqual(validated['vdd_mv'],5069)
            body=b'@8,100,500,101,185,200,180,189,185,505,2914,437,435,12000'
            crc=0
            for b in body:
                crc ^= b
                for _ in range(8):
                    crc=((crc<<1)^(7 if crc&128 else 0))&255
            frame=body+b','+str(crc).encode()+b'\n'
            row,=parse(frame)
            row['cv_check']={'step':1,'status':'running'}
            out=uart_tui.validate(json.dumps(row))
            self.assertEqual((out['echo_mv'],out['vset_mv'],out['neg_mv'],out['cv_check']['step']),(12000,2163,2153,1))
