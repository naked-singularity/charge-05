"""Offline regression of the opt-in CV-A2 connected acquisition coordinator."""
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

base=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(base),str(base/'opi')]
from cv_closed_loop import ConnectedCVTrial, NO_LOAD, LOAD, TRANSIENT, LOADED_SETPOINT, PASSIVE_LOAD, PASSIVE_TRANSIENT, analyze_cv_headroom, describe_step
from test_uart_diag import extended_frame
import uart_bridge
import uart_tui
from report_zip import export_session


def telemetry(seq, timestamp, echo=12000, **extra):
    d=dict(cv_isolated=True,cv_adc_capable=True,diag_errors=0,diag_discontinuities=0,
           seq=seq,echo_mv=echo,bridge_monotonic_s=timestamp,
           psu_mv=echo+3,psu_min_mv=echo-10,psu_max_mv=echo+14,
           psu_adc=402,psu_min_adc=401,psu_max_adc=403,
           vset_mv=2170,neg_mv=2166,cmd_mv=750,gate_mv=2010,adj_mv=710,
           vdd_mv=5000,acs_mv=2500)
    d.update(extra)
    return d


class Fixture:
    def __init__(self, fail=False):
        self.mask=0
        self.duty=0
        self.closed=self.failed=False
        self.commands=[]
        self.fail=fail
    def set_virtual(self,duty):
        self.set(3 if duty else 0, duty)
    def set(self,mask,duty=100):
        self.commands.append((mask,duty))
        if self.fail:
            raise OSError('fixture failed')
        self.mask,self.duty=mask if mask and duty else 0,duty if mask and duty else 0


class CVAnalysis(unittest.TestCase):
    def test_sampled_metrics_not_arbitrary_acceptance(self):
        rows=[telemetry(i,i*.1,psu_mv=v,psu_min_mv=v-30,psu_max_mv=v+40)
              for i,v in enumerate((12200,11900,12010,12003,12002,12001),1)]
        m=describe_step(rows,12000,.0)
        self.assertEqual(m['adc_window_min_mv'],11870)
        self.assertEqual(m['adc_window_max_mv'],12240)
        self.assertGreater(m['sampled_positive_duration_ms'],0)
        self.assertGreater(m['sampled_negative_duration_ms'],0)
        self.assertGreater(m['sampled_baseline_crossings'],0)
        self.assertEqual(m['raw_adc_window_min'],401)
        self.assertIn('heuristic',m['oscillation_classification'])
        self.assertIn('vset_mv',m['observed_channels_mv'])
        self.assertEqual(m['observed_channels_mv']['vset_mv']['final_2s_median'],2170)
        self.assertEqual(m['observed_channels_mv']['vset_mv']['final_2s_range'],[2170,2170])

    def test_cv_pos_estimate_distinguishes_upper_range_error(self):
        def step(target, psu, neg, vset, cmd, adj):
            return dict(target_mv=target, measured_median_mv=psu,
                        final_window_median_mv=psu, frames=80,
                        observed_channels_mv={
                            key: dict(final_2s_median=value)
                            for key,value in (("neg_mv",neg),("vset_mv",vset),
                                              ("cmd_mv",cmd),("adj_mv",adj))})
        report=analyze_cv_headroom([
            step(12000,11989,2162,2162,641,646),
            step(13000,12541,2341,2341,532,537)])
        lower,upper=report['plateaus']
        self.assertAlmostEqual(lower['cv_pos_est_mv'],2161.95,places=1)
        self.assertAlmostEqual(upper['cv_pos_est_mv'],2261.49,places=1)
        self.assertAlmostEqual(upper['cv_input_diff_est_mv'],-79.51,places=1)
        self.assertEqual(upper['cv_neg_minus_vset_mv'],0)
        self.assertEqual(upper['adj_minus_cmd_mv'],5)
        self.assertFalse(upper['actuator_saturation_proven'])
        self.assertIn('not measured separately',upper['cv_pos_est_source'])
        missing=analyze_cv_headroom([dict(target_mv=13000,
                                         measured_median_mv=12541,
                                         observed_channels_mv={})])['plateaus'][0]
        self.assertIsNone(missing['cv_pos_est_mv'])
        self.assertIsNone(missing['cv_input_diff_est_mv'])

    def test_no_load_sequence_all_setpoints_and_acks(self):
        sent=[]
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,
                               lambda mv: sent.append(mv) or True)
        now=0
        n=0
        for _ in range(500):
            now+=.1
            n+=1
            trial.ping=now
            row=telemetry(n,now,echo=sent[-1])
            trial.observe(row,now)
            if trial.finished is not None:
                break
        self.assertEqual(trial.status,'complete')
        self.assertEqual(sent,[12000,11000,13000,12000])
        self.assertEqual(len(trial.history),4)
        self.assertEqual(trial.history[-1]['target_mv'],12000)
        self.assertEqual(len([e for e in trial.commands if e['event']=='echo_confirmed']),4)
        report=trial.report(now)
        self.assertFalse(report['psu_power_disconnected'])
        self.assertFalse(report['physical_off_verified'])
        self.assertIs(report,trial.report(now+.1))

    def test_load_off_steps_and_manual_review_precondition_outside_engine(self):
        fixture=Fixture()
        sent=[]
        trial=ConnectedCVTrial(LOAD,object(),telemetry(1,0),0,
                               lambda mv: sent.append(mv) or True,fixture)
        self.assertEqual(sent,[])
        now=0
        for n in range(2,500):
            now+=.1
            trial.ping=now
            trial.observe(telemetry(n,now),now)
            if trial.finished is not None:
                break
        self.assertEqual(trial.status,'complete')
        self.assertEqual(len(trial.history),6)
        self.assertEqual([s['load_duty_pct'] for s in trial.history],[0,20,50,75,100,0])
        self.assertIn((3,20),fixture.commands)
        self.assertIn((3,50),fixture.commands)
        self.assertIn((3,75),fixture.commands)
        self.assertIn((3,100),fixture.commands)
        self.assertEqual(fixture.mask,0)
        self.assertIn('load_off_command',[x['event'] for x in trial.commands])

    def test_window_peak_recorded_and_sustained_mean_stops(self):
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,lambda _:True)
        trial.observe(telemetry(1,.1,psu_max_mv=14710,psu_mv=12035),.1)
        self.assertIsNone(trial.finished)
        self.assertEqual(trial.commands[-1]['event'],'adc_window_peak')
        for n in range(2,9):
            now=n/10
            trial.observe(telemetry(n,now,psu_mv=14800,psu_max_mv=14820),now)
        self.assertIn('sustained',trial.status)

    def test_crc_seq_gap_timeout_stop_and_fixture_failure(self):
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,lambda _:True)
        trial.observe(telemetry(2,.1),.1)
        self.assertIn('discontinuity',trial.status)
        self.assertEqual(trial.report(.1)['step'],1)
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,lambda _:True)
        trial.observe(telemetry(1,.1,diag_errors=1,diag_discontinuities=1),.1)
        self.assertEqual(trial.report(.1)['crc_errors_final'],1)
        self.assertEqual(trial.report(.1)['seq_gaps_final'],1)
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,lambda _:True)
        trial.poll(1.6)
        self.assertIn('heartbeat',trial.status)
        fixture=Fixture(fail=True)
        trial=ConnectedCVTrial(LOAD,object(),telemetry(0,0),0,lambda _:True,fixture)
        trial.finish('STOP',.1)
        self.assertIn('fixture OFF failed',trial.status)
        self.assertFalse(trial.report(.1)['physical_off_verified'])
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(0,0),0,lambda _:False)
        self.assertEqual(trial.status,'command write failed')

    def test_repeated_load_switching_and_report_validation(self):
        fixture=Fixture()
        trial=ConnectedCVTrial(TRANSIENT,object(),telemetry(1,0),0,lambda _:True,fixture)
        now=0.0
        for n in range(2,600):
            now=round(now+.1,6)
            trial.ping=now
            trial.observe(telemetry(n,now),now)
            if trial.finished is not None:
                break
        self.assertEqual(trial.status,'complete')
        self.assertEqual([s['load_duty_pct'] for s in trial.history],
                         [0,50,0,50,0,100,0])
        self.assertEqual(fixture.mask,0)
        report=trial.report(now)
        self.assertEqual(report['kind'],TRANSIENT)
        self.assertFalse(report['physical_off_verified'])
        self.assertEqual(len(report['steps']),7)
        self.assertEqual(sum(x['event']=='load_command' for x in report['commands']),6)

    def test_loaded_setpoint_echo_and_pwm_sequence(self):
        fixture=Fixture()
        sent=[]
        trial=ConnectedCVTrial(LOADED_SETPOINT,object(),telemetry(1,0),0,
                               lambda mv: sent.append(mv) or True,fixture)
        now=0.0
        for n in range(2,650):
            now=round(now+.1,6)
            trial.ping=now
            echo=sent[-1] if sent else 12000
            trial.observe(telemetry(n,now,echo=echo),now)
            if trial.finished is not None:
                break
        self.assertEqual(trial.status,'complete')
        self.assertEqual(sent,[11000,12000])
        self.assertEqual([s['target_mv'] for s in trial.history],
                         [12000,12000,11000,12000,12000])
        self.assertEqual([s['load_duty_pct'] for s in trial.history],
                         [0,50,50,50,0])
        self.assertEqual(fixture.mask,0)
        self.assertEqual(trial.report(now)['kind'],LOADED_SETPOINT)

    def test_loaded_setpoint_echo_timeout_and_stop(self):
        fixture=Fixture()
        trial=ConnectedCVTrial(LOADED_SETPOINT,object(),telemetry(1,0),0,
                               lambda _:True,fixture)
        now=0.0
        for n in range(2,200):
            now=round(now+.1,6)
            trial.ping=now
            trial.observe(telemetry(n,now,echo=12000),now)
            if trial.expected==11000:
                break
        self.assertEqual(trial.expected,11000)
        for n in range(n+1,n+40):
            now=round(now+.1,6)
            trial.ping=now
            trial.observe(telemetry(n,now,echo=12000),now)
            if trial.finished is not None:
                break
        self.assertIn('echo timeout',trial.status)
        self.assertEqual(fixture.mask,0)
        trial=ConnectedCVTrial(TRANSIENT,object(),telemetry(1,0),0,lambda _:True,Fixture())
        trial.finish('operator STOP',.1)
        self.assertIn('STOP',trial.status)
        self.assertFalse(trial.report(.1)['physical_off_verified'])

    def test_new_cv_report_kinds_validate_and_archive(self):
        for kind in (TRANSIENT,LOADED_SETPOINT):
            fixture=Fixture()
            trial=ConnectedCVTrial(kind,object(),telemetry(1,0),0,lambda _:True,fixture)
            with patch.dict(os.environ,CHARGE05_OBSERVER='1',CHARGE05_DIAG='1'):
                parse=uart_bridge.make_observer_parser()
                row,=parse(extended_frame(1,0))
            row.update(cv_closed_check=trial.report(.1),test_kind=kind,
                       test_state='RUNNING',event=['TEST_START'],bridge_monotonic_s=.1)
            self.assertEqual(uart_tui.validate(json.dumps(row))['test_kind'],kind)
            with tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)/'session'
                folder.mkdir()
                path=folder/'run.jsonl'
                state=uart_tui.State(path=path)
                with path.open('wb') as handle:
                    state.ingest((json.dumps(row)+'\n').encode(),.1,handle)
                    trial.finish('operator STOP',.2)
                    row.update(cv_closed_check=trial.report(.2),test_state='FAILED',
                               event=['TEST_END'])
                    state.ingest((json.dumps(row)+'\n').encode(),.2,handle)
                archive=export_session(path,Path(tmp)/'capture.zip')
                with zipfile.ZipFile(archive) as z:
                    self.assertIsNone(z.testzip())
                    names=[name for name in z.namelist() if '-cv-closed-' in name]
                    self.assertEqual(len(names),1)
                    self.assertEqual(len(z.read(names[0]).splitlines()),2)

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1')
    def test_bridge_capability_default_locked_and_json_zip(self):
        parse=uart_bridge.make_observer_parser()
        row,=parse(extended_frame(1,0))
        row['cv_closed_capable']=False
        row['cv_closed_load_capable']=False
        row['bridge_monotonic_s']=0.0
        self.assertFalse(uart_tui.validate(json.dumps(row))['cv_closed_capable'])
        row.update(cv_closed_capable=True,cv_closed_load_capable=False,
                   bridge_monotonic_s=1.0)
        trial=ConnectedCVTrial(NO_LOAD,object(),telemetry(1,1),1,lambda _:True)
        trial.observe(telemetry(2,1.1),1.1)
        row.update(cv_closed_check=trial.report(1.1),test_kind=NO_LOAD,
                   test_state='RUNNING',event=['TEST_START'])
        self.assertEqual(uart_tui.validate(json.dumps(row))['test_kind'],NO_LOAD)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'session'
            folder.mkdir()
            path=folder/'run.jsonl'
            state=uart_tui.State(path=path)
            with path.open('wb') as handle:
                state.ingest((json.dumps(row)+'\n').encode(),1.1,handle)
                trial.finish('operator STOP',1.2)
                row.update(cv_closed_check=trial.report(1.2),test_state='FAILED',event=['TEST_END'])
                state.ingest((json.dumps(row)+'\n').encode(),1.2,handle)
            summary=folder/'cv-closed.summary.json'
            summary.write_text(json.dumps(trial.report(1.2)))
            archive=export_session(path,Path(tmp)/'capture.zip')
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertIn('cv-closed.summary.json',z.namelist())
                names=[n for n in z.namelist() if '-cv-closed-' in n]
                self.assertEqual(len(names),1)
                self.assertEqual(len(z.read(names[0]).splitlines()),2)

    @patch.dict(os.environ, CHARGE05_OBSERVER='1', CHARGE05_DIAG='1',
                CHARGE05_CV_CONNECTED_APPROVED='1')
    def test_tcp_bridge_exclusive_cv_and_stop(self):
        bridge,mcu=socket.socketpair()
        with bridge,mcu,socket.socket() as srv:
            srv.bind(('127.0.0.1',0))
            srv.listen()
            srv.setblocking(False)
            bridge.setblocking(False)
            mcu.settimeout(1)
            stop=threading.Event()
            thread=threading.Thread(target=uart_bridge.serve,
                                    args=(bridge.fileno(),srv,stop),daemon=True)
            thread.start()
            try:
                with socket.create_connection(srv.getsockname(),timeout=2) as client,client.makefile('rb') as stream:
                    time.sleep(.05)
                    def feed(seq):
                        mcu.sendall(extended_frame(seq,seq%70))
                        return json.loads(stream.readline())
                    feed(1)
                    row=feed(2)
                    self.assertTrue(row['cv_closed_capable'])
                    self.assertFalse(row['cv_closed_load_capable'])
                    client.sendall(b'CVCLOSEDLOAD\n')
                    time.sleep(.05)
                    mcu.settimeout(.05)
                    with self.assertRaises(socket.timeout):
                        mcu.recv(4)
                    client.sendall(b'CVCLOSEDNOLOAD\n')
                    time.sleep(.05)
                    mcu.settimeout(1)
                    self.assertEqual(mcu.recv(4,socket.MSG_WAITALL)[:3],bytes((165,12000>>8,12000&255)))
                    row=feed(3)
                    self.assertEqual(row['test_kind'],NO_LOAD)
                    self.assertEqual(row['test_state'],'RUNNING')
                    client.sendall(b'CV 14000\n')
                    time.sleep(.05)
                    mcu.settimeout(.05)
                    with self.assertRaises(socket.timeout):
                        mcu.recv(4)
                    client.sendall(b'STOP\n')
                    time.sleep(.05)
                    row=feed(4)
                    self.assertEqual(row['test_state'],'FAILED')
                    self.assertIn('STOP',row['cv_closed_check']['status'])
            finally:
                stop.set()
                thread.join(2)


if __name__=='__main__':
    unittest.main()



class CVPassiveAndHeadroom(unittest.TestCase):
    def test_passive_sweeps_keep_same_steps_and_stop(self):
        for kind,expected in ((PASSIVE_LOAD,[0,20,50,75,100,0]),
                              (PASSIVE_TRANSIENT,[0,50,0,50,0,100,0])):
            with self.subTest(kind=kind):
                fixture=Fixture()
                trial=ConnectedCVTrial(kind,object(),telemetry(1,0),0,
                                       lambda _:True,fixture)
                now=0
                for seq in range(2,650):
                    now=round(now+.1,6)
                    trial.ping=now
                    trial.observe(telemetry(seq,now),now)
                    if trial.finished is not None:
                        break
                self.assertEqual(trial.status,'complete')
                self.assertEqual([s['load_duty_pct'] for s in trial.history],expected)
                report=trial.report(now)
                self.assertIn('OPEN',report['j2_position'])
                self.assertFalse(report['j2_electrically_verified'])
                self.assertFalse(report['physical_off_verified'])
                self.assertEqual(fixture.mask,0)

    def test_headroom_is_descriptive_not_a_saturation_verdict(self):
        steps=[dict(target_mv=12000,measured_median_mv=12030,frames=10),
               dict(target_mv=13000,measured_median_mv=12578,frames=12,
                    observed_channels_mv={'gate_mv':{'median':2300}})]
        analysis=analyze_cv_headroom(steps)
        self.assertEqual(analysis['upper_setpoint_tracking_shortfall_mv'],422)
        self.assertFalse(analysis['physical_actuator_limit_verified'])
        self.assertFalse(analysis['plateaus'][1]['actuator_saturation_proven'])
