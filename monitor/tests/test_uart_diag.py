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
        subprocess.run([sys.executable,'-m','platformio','run','-e','adj-diag','-e','adj-observer','-e','cv-isolated'],cwd=base.parent,check=True)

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

    def test_cvtest_socket_loop(self):
        import json, socket, threading, os, runpy, time
        from pathlib import Path
        from unittest.mock import patch
        def checksum(body,c=0):
            for b in body:
                c^=b
                for _ in range(8):
                    c=((c<<1)^(7 if c&128 else 0))&255
            return c
        with patch.dict(os.environ,dict(CHARGE05_OBSERVER='1',CHARGE05_DIAG='1')):
            serve=runpy.run_path(str(Path(__file__).resolve().parents[1]/'opi'/'uart_bridge.py'))['serve']
            bridge,mcu=socket.socketpair()
            with bridge,mcu,socket.socket() as srv:
                srv.bind(('127.0.0.1',0))
                srv.listen()
                srv.setblocking(False)
                bridge.setblocking(False)
                mcu.settimeout(2)
                stop=threading.Event()
                thread=threading.Thread(target=serve,args=(bridge.fileno(),srv,stop),daemon=True)
                thread.start()
                try:
                    with socket.create_connection(srv.getsockname(),timeout=3) as client,client.makefile('rb') as stream:
                        time.sleep(.15)
                        seq=0
                        def feed(mv):
                            nonlocal seq
                            seq+=1
                            code=round(mv*11/61/5)
                            cmd=680 if mv<10453 else 5
                            body=f'@{seq},{cmd},500,101,377,200,375,379,377,500,2914,{code},{code},{mv}'.encode()
                            mcu.sendall(body+b','+str(checksum(body)).encode()+b'\n')
                            return json.loads(stream.readline())
                        feed(12000)
                        client.sendall(b'CVJ2TEST\n')
                        for step,mv in enumerate((12000,10000,14400,8953,11953,12000),1):
                            raw=mcu.recv(4,socket.MSG_WAITALL)
                            self.assertEqual(raw[:3],bytes([165,mv>>8,mv&255]))
                            self.assertEqual(raw[3],checksum(raw[1:3],165))
                            for _ in range(30):
                                out=feed(mv)['cv_check']
                                if out['status']!='running' or out['step']>step:
                                    break
                                time.sleep(.1)

                        self.assertEqual(out['status'],'direction confirmed')
                        self.assertEqual(len(out['results']),6)
                finally:
                    stop.set()
                    thread.join(2)

def extended_frame(seq, mode, echo=12000):
    base=f'@{seq},100,500,101,367,200,365,369,367,508,2914,435,434,{echo}'
    codes=list(range(430,438))
    ticks=[((mode-54)%8)*512+10+i for i in range(8)] if mode>=54 else list(range(100,900,100))
    tail=[mode,min(codes),max(codes),sum(codes)]
    for a,b in zip(codes,ticks):
        tail.extend((a,b))
    body=(base+','+','.join(map(str,tail))).encode()
    crc=0
    for b in body:
        crc^=b
        for _ in range(8):
            crc=((crc<<1)^(7 if crc&128 else 0))&255
    return body+b','+str(crc).encode()+b'\n'


class CVADCAcquisition(unittest.TestCase):
    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_sweep_crc_raw_and_summary(self):
        parse=uart_bridge.make_observer_parser()
        first=extended_frame(65535,0)
        self.assertEqual(list(parse(first[:110])),[])
        row,=parse(first[110:])
        self.assertEqual(row['cv_adc']['codes'],list(range(430,438)))
        self.assertEqual(row['cv_adc']['mean_adc'],433.5)
        row['bridge_monotonic_s']=0
        validated=uart_tui.validate(json.dumps(row))
        self.assertEqual(validated['cv_adc'],row['cv_adc'])
        self.assertEqual(validated['wire'],first.decode().strip())
        self.assertEqual(list(parse(extended_frame(0,1).replace(b',430,',b',431,',1))),[])
        row,=parse(extended_frame(1,69))
        self.assertEqual((row['diag_errors'],row['diag_discontinuities']),(1,1))
        self.assertEqual((row['cv_adc']['phase_bin'],row['cv_adc']['sample_cycles']),(7,12))
        trial=uart_bridge.CVADCTrial(object(),row,0)
        for i in range(210):
            row,=parse(extended_frame(i+2,i%70))
            trial.observe(row,2+i/10)
        row,=parse(extended_frame(212,0))
        trial.observe(row,32)
        report=trial.report(32)
        self.assertEqual(report['status'],'complete')
        self.assertEqual(len(report['modes']),70)
        self.assertEqual(report['modes'][0]['samples'],32)
        self.assertLess(len(json.dumps(report)),uart_tui.MAX_LINE)
        self.assertEqual(report['modes'][53]['discard'],3)
        self.assertEqual(report['modes'][53]['sample_cycles'],31)
        self.assertEqual(report['modes'][54]['phase_bin'],0)
        self.assertEqual(len(report['phase_profiles']),2)
        self.assertTrue(all(p['complete'] for p in report['phase_profiles']))
        self.assertEqual(len(report['mux_contrasts']),36)
        trial=uart_bridge.CVADCTrial(object(),row,0)
        row['diag_errors']+=1
        trial.observe(row,3)
        self.assertEqual(trial.report(3)['status'],'UART/configuration interrupted')

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_adc_trial_socket_stop_and_exclusive(self):
        import socket, threading, time
        bridge,mcu=socket.socketpair()
        with bridge,mcu,socket.socket() as srv:
            srv.bind(('127.0.0.1',0))
            srv.listen()
            srv.setblocking(False)
            bridge.setblocking(False)
            stop=threading.Event()
            thread=threading.Thread(target=uart_bridge.serve,args=(bridge.fileno(),srv,stop),daemon=True)
            thread.start()
            try:
                with socket.create_connection(srv.getsockname(),timeout=3) as client,client.makefile('rb') as stream:
                    time.sleep(.1)
                    def feed(seq):
                        mcu.sendall(extended_frame(seq,seq%70))
                        return json.loads(stream.readline())
                    feed(1)
                    feed(2)
                    client.sendall(b'CVADCTEST\n')
                    time.sleep(.05)
                    row=feed(3)
                    self.assertEqual(row['test_state'],'RUNNING')
                    self.assertEqual(row['cv_adc_check']['kind'],'CVADCTEST')
                    self.assertEqual(uart_tui.validate(json.dumps(row))['test_state'],'RUNNING')
                    client.sendall(b'CV 10000\nPING\n')
                    time.sleep(.05)
                    mcu.settimeout(.1)
                    with self.assertRaises(socket.timeout):
                        mcu.recv(4)
                    client.sendall(b'STOP\n')
                    time.sleep(.05)
                    row=feed(4)
                    self.assertEqual(row['test_state'],'FAILED')
                    self.assertEqual(row['cv_adc_check']['status'],'stopped')
            finally:
                stop.set()
                thread.join(2)

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_adc_raw_sidecar_and_zip(self):
        import zipfile
        from report_zip import export_session
        parse=uart_bridge.make_observer_parser()
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/'session'
            folder.mkdir()
            path=folder/'raw.jsonl'
            state=uart_tui.State(path=path)
            with path.open('wb') as raw:
                for n,status in enumerate(('running','complete','complete')):
                    row,=parse(extended_frame(n,n))
                    row.update(bridge_monotonic_s=n,cv_adc_check=dict(kind='CVADCTEST',
                               run_id=1,status=status),test_kind='cv_adc',
                               test_state='RUNNING' if n==0 else 'DONE',event=[])
                    state.ingest((json.dumps(row)+'\n').encode(),n,raw)
            summary=folder/'cv.summary.json'
            summary.write_text(json.dumps(dict(status='complete')))
            archive=export_session(path,Path(d)/'test.zip')
            with zipfile.ZipFile(archive) as z:
                self.assertIn('cv.summary.json',z.namelist())
                sidecar,=[name for name in z.namelist() if '-cv-adc-' in name]
                rows=[json.loads(line) for line in z.read(sidecar).splitlines()]
                self.assertEqual(len(rows),2)
                self.assertEqual(rows[0]['cv_adc']['codes'],list(range(430,438)))
                self.assertEqual(rows[-1]['test_state'],'DONE')
