import io
import json
import socket
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PySide6 import QtCore, QtGui, QtWidgets, QtTest

import pyqtgraph as pg
from uart_gui import Dashboard, LiveState, Receiver, profile_timer_text
from test_uart_tui import row

class GUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=pg.mkQApp("test")

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=QtCore.QSettings(str(Path(tmp.name)/"layout.ini"),QtCore.QSettings.Format.IniFormat)

    def test_layout_round_trip_and_reset_zoom(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        w=Dashboard(args,LiveState(),None,settings=self.settings)
        try:
            w.resize(1040,700)
            w.show()
            self.app.processEvents()
            w.top_splitter.setSizes([420,620])
            w.vertical_splitter.setSizes([340,180])
            self.app.processEvents()
            size=w.size()
            def ratio(splitter):
                a,b=splitter.sizes()
                return a/(a+b)
            horizontal=ratio(w.top_splitter)
            vertical=ratio(w.vertical_splitter)
            pwm=w.traces[6].getViewBox()
            default_pwm=pwm.viewRange()[1][:]
            w.follow.setChecked(False)
            w.smooth.setChecked(False)
            w.window.setCurrentIndex(w.window.findData(120))
            w.axis.setXRange(100,110,padding=0)
            pwm.setYRange(20,30,padding=0)
            w.traces[11].getViewBox().setYRange(-100,-50,padding=0)
            w.reset_zoom_button.click()
            self.assertTrue(w.follow.isChecked() and w.smooth.isChecked())
            self.assertEqual(w.window.currentData(),30)
            self.assertAlmostEqual(w.axis.viewRange()[0][0],0)
            self.assertAlmostEqual(w.axis.viewRange()[0][1],30)
            for actual,expected in zip(pwm.viewRange()[1],default_pwm):
                self.assertAlmostEqual(actual,expected)
            self.assertTrue(w.traces[11].getViewBox().autoRangeEnabled()[1])
            w.follow.setChecked(False)
            w.window.setCurrentIndex(w.window.findData(120))
            w.axis.setXRange(100,110,padding=0)
            w.close()
        finally:
            w.archive_pool.shutdown()
            w.close()
        # A fresh QSettings instance verifies actual disk persistence.
        settings=QtCore.QSettings(self.settings.fileName(),QtCore.QSettings.Format.IniFormat)
        self.assertFalse(settings.value("layout/geometry").isEmpty())
        restored=Dashboard(args,LiveState(),None,settings=settings)
        try:
            restored.show()
            self.app.processEvents()
            self.assertEqual(restored.height(),size.height())
            if restored.screen().availableGeometry().width()>=size.width():
                self.assertEqual(restored.width(),size.width())
            self.assertAlmostEqual(ratio(restored.top_splitter),horizontal,delta=.10)
            self.assertAlmostEqual(ratio(restored.vertical_splitter),vertical,delta=.10)
            self.assertTrue(restored.follow.isChecked() and restored.smooth.isChecked())
            self.assertEqual(restored.window.currentData(),30)
            self.assertAlmostEqual(restored.axis.viewRange()[0][0],0)
            self.assertAlmostEqual(restored.axis.viewRange()[0][1],30)
        finally:
            restored.archive_pool.shutdown()
            restored.close()

    def test_visible_menus_and_compact_toolbar(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        w=Dashboard(args,LiveState(),Path(self.settings.fileName()).parent/"record.jsonl",
                    settings=self.settings)
        try:
            w.resize(1366,740)
            w.show()
            self.app.processEvents()
            self.assertFalse(w.menu_bar.isNativeMenuBar())
            self.assertTrue(w.menu_bar.isVisible())
            self.assertGreaterEqual(w.menu_bar.height(),24)
            for action,menu in zip(w.menu_bar.actions(),(w.session_menu,w.tests_menu,w.settings_menu)):
                rect=w.menu_bar.actionGeometry(action)
                self.assertFalse(rect.isEmpty())
                QtTest.QTest.mouseClick(w.menu_bar,QtCore.Qt.MouseButton.LeftButton,pos=rect.center())
                self.app.processEvents()
                self.assertTrue(menu.isVisible(),action.text())
                menu.hide()
                self.app.processEvents()
            self.assertTrue(w.folder.isEnabled())
            self.assertTrue(w.archive.isEnabled())
            self.assertEqual(w.toolbar_layout.direction(),QtWidgets.QBoxLayout.Direction.LeftToRight)
            self.assertLess(w.fixture_duty.mapTo(w,QtCore.QPoint()).x(),
                            w.fixture_start.mapTo(w,QtCore.QPoint()).x())
            self.assertLess(w.fixture_off.mapTo(w,QtCore.QPoint()).x(),
                            w.fixture_seconds.mapTo(w,QtCore.QPoint()).x())
            widths=[f.width() for f in (w.setpoint,w.fixture_duty,w.fixture_seconds)]
            self.assertLess(max(widths),150)
            w.fixture_seconds.setValue(86400)
            self.assertGreaterEqual(w.fixture_seconds.width(),
                                    w.fixture_seconds.fontMetrics().horizontalAdvance("86400 s")+30)
            w.resize(1500,740)
            self.app.processEvents()
            self.assertEqual(widths,[f.width() for f in (w.setpoint,w.fixture_duty,w.fixture_seconds)])
            w.resize(940,740)
            self.app.processEvents()
            self.assertLessEqual(w.graph_box.mapTo(w,QtCore.QPoint()).x()+w.graph_box.width(),w.width())
            self.assertTrue(w.menu_bar.isVisible())
            for name in ("chevron-up.svg","chevron-down.svg"):
                icon=Path(__file__).resolve().parents[1]/"icons"/name
                self.assertFalse(QtGui.QPixmap(str(icon)).isNull())
            self.assertIn("QScrollBar::handle:vertical",w.styleSheet())
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_control_preferences_and_test_menu(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        w=Dashboard(args,LiveState(),None,settings=self.settings)
        try:
            self.assertEqual(w.setpoint.value(),10.0)
            self.assertEqual(w.fixture_seconds.value(),0)
            self.assertEqual(w.fixture_duty.value(),0)
            self.assertFalse(w.stop_button.isEnabled())
            self.assertFalse(w.fixture_off.isEnabled())
            self.assertFalse(w.feedback_test.isEnabled())
            self.assertEqual([a.text() for a in w.menu_bar.actions()],["Session","Tests","Settings"])
            self.assertEqual(w.fixture_duty.minimum(),0)
            self.assertEqual(w.fixture_duty.singleStep(),10)
            w.setpoint.setValue(12.3)
            w.fixture_seconds.setValue(45)
            w.fixture_duty.setValue(70)
            w.snapshots.setChecked(True)
            w.jfollow.setChecked(False)
            w.theme["background"]="#2c3037"
            w.apply_theme()
            w.close()
        finally:
            w.archive_pool.shutdown()
            w.close()
        restored=Dashboard(args,LiveState(),None,settings=self.settings)
        try:
            self.assertEqual(restored.setpoint.value(),12.3)
            self.assertEqual(restored.fixture_seconds.value(),45)
            self.assertEqual(restored.fixture_duty.value(),70)
            self.assertTrue(restored.snapshots.isChecked())
            self.assertTrue(restored.state.show_samples)
            self.assertFalse(restored.jfollow.isChecked())
            self.assertEqual(restored.theme["background"],"#2c3037")
            self.assertFalse(restored.stop_button.isEnabled())
            self.assertFalse(restored.fixture_off.isEnabled())
            def accept(dialog):
                self.assertEqual(dialog.windowTitle(),"Passive current feedback")
                check=dialog.findChildren(QtWidgets.QCheckBox)[0]
                self.assertFalse(check.isChecked())
                check.setChecked(True)
                return QtWidgets.QDialog.DialogCode.Accepted
            with patch.object(QtWidgets.QDialog,"exec",accept):
                self.assertEqual(restored.confirm_test("FEEDBACKTEST",10000),("FEEDBACKTEST",True))
            with patch.object(QtWidgets.QDialog,"exec",return_value=QtWidgets.QDialog.DialogCode.Rejected):
                self.assertIsNone(restored.confirm_test("AUTO",10000))
        finally:
            restored.archive_pool.shutdown()
            restored.close()

    def test_stop_gates_and_feedback_readiness(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        w=Dashboard(args,s,Path(self.settings.fileName()).parent/"record.jsonl",settings=self.settings)
        try:
            s.link(True,"connected")
            base=dict(wire_version=4,remote_capable=True,adc_calibrated=True,remote_armed=False,
                      remote_host="IDLE",mode="IDLE",target_mv=0,pwm_counts=0,
                      out_mv=8800,current_calibrated=True,current_ma=0,
                      fixture_capable=True,fixture_pwm=True,fixture_hz=500,
                      fixture_mask=0,fixture_duty=0,feedback_test_capable=True)
            def update(seq,**kw):
                s.ingest(row(seq,**dict(base,**kw)),time.monotonic(),None)
                w.render()
            update(1)
            self.assertTrue(w.feedback_test.isEnabled())
            self.assertFalse(w.fixture_start.isEnabled())
            w.fixture_duty.setValue(20)
            update(2,fixture_single=True,feedback_test_capable=False,current_zero_ready=True)
            self.assertTrue(w.fixture_start.isEnabled())
            self.assertTrue(w.zero_current.isEnabled())
            self.assertFalse(w.feedback_test.isVisible())
            w.fixture_duty.setValue(25)
            w.render()
            self.assertFalse(w.fixture_start.isEnabled())
            w.fixture_duty.setValue(20)
            self.assertFalse(w.stop_button.isEnabled())
            self.assertFalse(w.fixture_off.isEnabled())
            update(3,fixture_single=True,feedback_test_capable=False,fixture_mask=3,fixture_duty=20,fixture_manual=True)
            self.assertFalse(w.feedback_test.isEnabled())
            self.assertTrue(w.fixture_off.isEnabled())
            self.assertFalse(w.fixture_start.isEnabled())
            self.assertIn("ON",w.load_status.text())
            update(4,test_kind="feedback",test_state="RUNNING")
            self.assertTrue(w.test_stop.isEnabled())
            self.assertFalse(w.fixture_off.isEnabled())
            self.assertFalse(w.feedback_test.isEnabled())
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_profile_timer_display_even_when_paused(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        w=Dashboard(args,s,None,settings=self.settings)
        try:
            s.link(True,"connected")
            w.pause.setChecked(True)
            s.ingest(row(remote_profile=True,charge_state="ABSORPTION",
                         charge_valid_s=35,charge_goal_s=60,charge_wall_s=50,
                         charge_wall_limit_s=180,charge_condition="voltage outside absorption band"),
                     time.monotonic(),None)
            w.render()
            self.assertFalse(w.profile_timer.isHidden())
            self.assertIn("00:00:35 / 00:01:00",w.profile_timer.text())
            self.assertIn("remaining 00:00:25",w.profile_timer.text())
            self.assertIn("00:00:50 / 00:03:00 max",w.profile_timer.text())
            self.assertIn("voltage outside absorption band",w.profile_timer.text())
            self.assertIn("STALE",profile_timer_text(s.row,False))
            s.ingest(row(2,remote_profile=False),time.monotonic(),None)
            w.render()
            self.assertTrue(w.profile_timer.isHidden())
            self.assertIn("--",profile_timer_text(dict(remote_profile=True),True))
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_default_setpoint_10v_and_legacy_range(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        w=Dashboard(args,s,None,settings=self.settings)
        try:
            self.assertEqual(w.setpoint.value(),10.0)
            w.render()
            self.assertEqual(w.setpoint.value(),10.0)
            self.assertFalse(w.set_button.isEnabled())
            s.link(True,"connected")
            s.ingest(row(1,wire_version=4,remote_capable=True,
                         adc_calibrated=True,target_mv=0,pwm_counts=0),
                     time.monotonic(),None)
            w.render()
            self.assertEqual(w.setpoint.minimum(),10.0)
            self.assertEqual(w.setpoint.value(),10.0)
            w.setpoint.setValue(11.3)
            w.render()
            self.assertEqual(w.setpoint.value(),11.3)
            s.ingest(row(2,wire_version=3,remote_capable=True,
                         adc_calibrated=True,target_mv=0,pwm_counts=0),
                     time.monotonic(),None)
            w.render()
            self.assertEqual(w.setpoint.minimum(),12.0)
            self.assertEqual(w.setpoint.value(),12.0)
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_v4_client_heartbeat(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1",0))
            server.listen()
            server.setblocking(False)
            args=SimpleNamespace(host="127.0.0.1",port=server.getsockname()[1])
            s=LiveState()
            recv=Receiver(args,s,None)
            conn=None
            try:
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and not s.connected:
                    recv.tick()
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertTrue(s.connected)
                conn,_=server.accept()
                conn.setblocking(False)
                received=b""
                start=time.monotonic()
                seq=0
                while time.monotonic()-start<3.7:
                    seq+=1
                    conn.sendall(row(seq,wire_version=4,remote_capable=True,
                                     remote_armed=True,adc_calibrated=True,
                                     remote_host="ACTIVE",target_mv=10000,
                                     mode="ADJUST" if seq==1 else ("CC/CP","CP","CC")[seq%3],pwm_counts=100))
                    self.app.processEvents()
                    recv.tick()
                    self.app.processEvents()
                    try:
                        received+=conn.recv(4096)
                    except BlockingIOError:
                        pass
                    time.sleep(.05)
                self.assertGreaterEqual(received.count(b"PING\n"),10)
                self.assertGreater(s.total,50)
                self.assertEqual(s.invalid,0)
                self.assertEqual(s.health(time.monotonic()),"LIVE")
            finally:
                if conn:
                    conn.close()
                recv.close()

    def test_single_connection_recording_pause_and_reports(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket() as server:
            server.bind(("127.0.0.1",0))
            server.listen()
            server.setblocking(False)
            args=SimpleNamespace(host="127.0.0.1",port=server.getsockname()[1],snapshots=True)
            path=Path(tmp)/"session.jsonl"
            with path.open("wb",buffering=0) as raw:
                hold=io.BytesIO()
                s=LiveState(hold,path)
                w=Dashboard(args,s,path,settings=self.settings)
                w.resize(1000,600)
                w.show()
                self.app.processEvents()
                self.assertLessEqual(w.width(),1000)
                self.assertLessEqual(w.height(),600)
                recv=Receiver(args,s,raw)
                def wait(predicate):
                    deadline=time.monotonic()+3
                    while time.monotonic()<deadline:
                        self.app.processEvents()
                        recv.tick()
                        w.render()
                        if predicate():
                            return
                        time.sleep(.01)
                    self.fail("timeout")
                conn=None
                try:
                    wait(lambda:s.connected)
                    conn,_=server.accept()
                    start=row(1,mode="ADJUST",target_mv=12000,test_state="RUNNING",event=["TEST_START","TARGET"],current_ma=3100,power_mw=37200,current_calibrated=False,current_adc_sum=2299,ntc_present=True,ntc_adc_sum=2046,temp_mc=25000)
                    conn.sendall(start[:20])
                    conn.sendall(start[20:])
                    wait(lambda:s.total==1)
                    self.assertEqual(w.values["current"].text(),"3.100 A EST")
                    self.assertEqual(w.values["power"].text(),"37.20 W EST")
                    self.assertEqual(w.values["gate"].text(),"25.0 C EST")
                    self.assertEqual(len(s.history.points),1)
                    self.assertFalse(w.set_button.isEnabled())
                    self.assertFalse(w.archive.isEnabled())
                    w.pause.setChecked(True)
                    conn.sendall(row(2,ts="2026-12-12T08:55:49.625971+00:00",mode="HOLD",target_mv=12000,test_state="RUNNING",current_ma=2000))
                    wait(lambda:s.total==2)
                    self.assertEqual(w.values["current"].text(),"3.100 A EST")
                    self.assertEqual(s.hold.primary,1)
                    conn.sendall(row(3,ts="2026-12-12T08:55:50.625971+00:00",mode="IDLE",target_mv=0,test_state="DONE",event=["TEST_END"]))
                    wait(lambda:s.total==3)
                    self.assertEqual(json.loads(next(Path(tmp).glob("*.summary.json")).read_text())["status"],"done")
                    self.assertEqual(len(path.read_bytes().splitlines()),3)
                    w.pause.setChecked(False)
                    w.render()
                    self.assertEqual(w.values["mode"].text(),"IDLE / DONE")
                    self.assertEqual(w.values["current"].text(),"--")
                    self.assertIn("TEST REPORT",w.journal.toPlainText())
                    conn.close()
                    conn=None
                    wait(lambda:not s.connected)
                    self.assertIn("DISCONNECTED",w.status.text())
                    self.assertIsNone(s.history.previous)
                finally:
                    if conn:
                        conn.close()
                    recv.close()
                    w.close()

    def test_new_session_keeps_connection_and_finishes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"initial"
            folder.mkdir()
            path=folder/"session.jsonl"
            args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=True,log=root/"session.jsonl")
            raw=path.open("wb",buffering=0)
            hold=path.with_name("session-hold.jsonl").open("wb",buffering=0)
            s=LiveState(hold,path)
            w=Dashboard(args,s,path,settings=self.settings)
            recv=Receiver(args,s,raw)
            try:
                s.ingest(row(1,mode="ADJUST",target_mv=12000,test_state="RUNNING",event=["TEST_START","TARGET"]),1,raw)
                s.connected=True
                recv.lines.buf.extend(row(2)[:10])
                old_socket=recv.socket
                new,new_path=recv.new_session()
                self.assertIs(recv.socket,old_socket)
                self.assertEqual(bytes(recv.lines.buf),row(2)[:10])
                self.assertTrue(raw.closed and hold.closed)
                self.assertTrue(new.connected)
                self.assertEqual(new.total,0)
                self.assertEqual(len(new.history.points),0)
                self.assertEqual(json.loads(next(folder.glob("*.summary.json")).read_text())["status"],"session reset")
                self.assertEqual(new_path.parent.parent,root)
                w.replace_session(new,new_path)
                self.assertEqual(w.values["out"].text(),"--")
                self.assertEqual(w.path,new_path)
                for line in recv.lines.feed(row(2)[10:]):
                    new.ingest(line,2,recv.raw)
                self.assertEqual(new.total,1)
                self.assertEqual(new_path.read_bytes(),row(2))
                self.assertEqual(len(path.read_bytes().splitlines()),1)
                self.assertEqual(list(new_path.parent.glob("*.summary.json")),[])
            finally:
                recv.close()
                w.close()

    def test_live_controls_export_and_confirmation_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"session"
            folder.mkdir()
            path=folder/"run.jsonl"
            path.write_text("{}\n")
            args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
            s=LiveState(path=path)
            s.link(True,"connected")
            w=Dashboard(args,s,path,settings=self.settings)
            try:
                def update(seq,phase,armed,target,pwm,test=None):
                    s.ingest(row(seq,remote_capable=True,remote_armed=armed,adc_calibrated=True,
                                 remote_host=phase,target_mv=target,pwm_counts=pwm,
                                 test_state=test),time.monotonic(),None)
                    w.render()
                update(1,"ACTIVE",True,13000,2800)
                self.assertTrue(w.set_button.isEnabled())
                self.assertTrue(w.archive.isEnabled())
                with patch.object(QtWidgets.QMessageBox,"information"):
                    w.save_archive()
                    w.archive_job.result(timeout=5)
                    w.check_archive()
                self.assertEqual(len(list(root.glob("*.zip"))),1)
                update(2,"IDLE",False,12000,2600)
                self.assertFalse(w.set_button.isEnabled())
                self.assertIn("STOP",w.set_button.toolTip())
                self.assertTrue(w.stop_button.isEnabled())
                update(3,"IDLE",False,0,0)
                self.assertTrue(w.set_button.isEnabled())
                self.assertFalse(w.load_button.isEnabled())
                s.ingest(row(4,remote_capable=True,remote_armed=False,adc_calibrated=True,
                             remote_host="IDLE",target_mv=0,pwm_counts=0,load_test_capable=True,
                             current_calibrated=True,current_ma=0,current_adc_sum=2048),time.monotonic(),None)
                w.render()
                self.assertTrue(w.load_button.isEnabled())
                s.ingest(row(5,remote_capable=True,remote_armed=True,adc_calibrated=True,
                             remote_host="ACTIVE",mode="HOLD",target_mv=12000,pwm_counts=2600,
                             load_test_capable=True,current_calibrated=True,current_ma=0,
                             test_state="RUNNING",test_kind="load",load_strips=1,load_cycle=1,
                             load_voltage_mv=12000,load_voltage_index=1,load_voltage_count=4,
                             load_prompt="Connect 1 heating strip(s)"),time.monotonic(),None)
                w.render()
                self.assertIn("Connect 1 heating strip",w.load_prompt.text())
                self.assertFalse(w.load_button.isEnabled())
                self.assertFalse(w.archive.isEnabled())
                self.assertFalse(w.set_button.isEnabled())
                self.assertTrue(w.test_stop.isEnabled())
                w.replace_session(LiveState(),None)
            finally:
                w.archive_pool.shutdown()
                w.close()

    def test_failure_visible_while_paused_and_after_stop(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        s.link(True,"connected")
        w=Dashboard(args,s,None,settings=self.settings)
        try:
            w.pause.setChecked(True)
            s.ingest(row(1,test_state="RUNNING",event=["TEST_START"]),time.monotonic(),None)
            s.ingest(row(2,test_state="FAILED",event=["TEST_END"],remote_note="Unexpected load change",
                         target_mv=13000,out_mv=12945,current_ma=6949,power_mw=89955,
                         load_stage="BASELINE",load_cycle=1),time.monotonic(),None)
            s.ingest(row(3,test_state="FAILED",remote_note="Operator STOP"),time.monotonic(),None)
            w.render()
            self.assertFalse(w.test_result.isHidden())
            self.assertIn("AUTOTEST FAILED: Unexpected load change",w.test_result.text())
            self.assertIn("89.955 W",w.test_result.text())
            s.ingest(row(4,test_state="RUNNING",event=["TEST_START"]),time.monotonic(),None)
            w.render()
            self.assertTrue(w.test_result.isHidden())
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_automatic_archive_lifecycle(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/'session'
            folder.mkdir()
            path=folder/'run.jsonl'
            args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
            s=LiveState(path=path)
            w=Dashboard(args,s,path,settings=self.settings)
            try:
                with path.open('wb',buffering=0) as raw:
                    s.link(True,'connected')
                    now=time.monotonic()
                    w.begin_auto('PWMTEST',now)
                    s.ingest(row(1,test_state='RUNNING',test_kind='pwm',event=['TEST_START']),now,raw)
                    w.advance_auto(now)
                    self.assertTrue(w.auto_run['seen'])
                    s.ingest(row(2,test_state='DONE',test_kind='pwm',event=['TEST_END'],
                                 target_mv=0,pwm_counts=0,fixture_mask=0,remote_host='IDLE'),now+.1,raw)
                    w.advance_auto(now+.1)
                self.assertIsNone(w.auto_run)
                self.assertIsNotNone(w.archive_job)
                saved=w.archive_job.result(timeout=5)
                with zipfile.ZipFile(saved) as z:
                    self.assertIn('run.jsonl',z.namelist())
                    self.assertTrue(any(n.endswith('-pwm.summary.json') for n in z.namelist()))
                    self.assertTrue(any(n.endswith('-launch.summary.json') for n in z.namelist()))
                with patch.object(QtWidgets.QMessageBox,'information'):
                    w.check_archive()
            finally:
                w.archive_pool.shutdown()
                w.close()

    def test_interrupted_autotest_sends_stop_and_waits_for_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/'session'
            folder.mkdir()
            path=folder/'run.jsonl'
            args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
            s=LiveState(path=path)
            w=Dashboard(args,s,path,settings=self.settings)
            sent=[]
            def stop():
                sent.append('STOP')
                return True
            try:
                with path.open('wb',buffering=0) as raw:
                    now=time.monotonic()
                    s.link(True,'connected')
                    w.begin_auto('PWMTEST',now)
                    s.ingest(row(1,test_state='RUNNING',test_kind='pwm',event=['TEST_START'],
                                 target_mv=0,pwm_counts=0,fixture_mask=1),now,raw)
                    w.advance_auto(now,stop)
                    s.ingest(b'invalid\n',now+.1,raw)
                    w.advance_auto(now+.1,stop)
                    self.assertEqual(sent,['STOP'])
                    self.assertIsNotNone(w.auto_run)
                    self.assertIsNone(w.archive_job)
                    w.advance_auto(now+.2,stop)
                    self.assertEqual(sent,['STOP'])
                    s.ingest(row(2,test_state='FAILED',test_kind='pwm',event=['TEST_END'],
                                 target_mv=0,pwm_counts=0,fixture_mask=0,remote_host='IDLE'),now+.3,raw)
                    w.advance_auto(now+.3,stop)
                    self.assertIsNone(w.auto_run)
                    summary=json.loads(next(folder.glob('*-launch.summary.json')).read_text())
                    self.assertEqual(summary['status'],'INTERRUPTED')
                    self.assertTrue(summary['passive_off_confirmed'])
                w.archive_job.result(timeout=5)
                with patch.object(QtWidgets.QMessageBox,'information'):
                    w.check_archive()
            finally:
                w.archive_pool.shutdown()
                w.close()

    def test_mean_and_short_display_separately(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        w=Dashboard(args,s,None,settings=self.settings)
        try:
            s.link(True,"connected")
            s.ingest(row(1,current_ma=2800,current_calibrated=True,
                         current_acquisition="mean128-10ms-v1",current_mean_valid=True,
                         current_mean_ma=1530,current_peak_ma=2900,power_mean_mw=13500),
                     time.monotonic(),None)
            w.render()
            self.assertEqual(w.values["current"].text(),"2.800 A")
            self.assertEqual(w.values["current_mean"].text(),"1.530 A AVG")
            s.ingest(row(2,current_ma=100,current_calibrated=True,
                         current_acquisition="mean128-10ms-v1",current_mean_valid=False,
                         current_mean_ma=None),time.monotonic(),None)
            w.render()
            self.assertEqual(w.values["current"].text(),"0.100 A")
            self.assertEqual(w.values["current_mean"].text(),"--")
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_virtual_battery_menu_manual_range_and_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'run.jsonl'
            args=SimpleNamespace(host='127.0.0.1',port=8765,snapshots=False)
            s=LiveState(path=path)
            s.link(True,'connected')
            w=Dashboard(args,s,path,settings=self.settings)
            try:
                fixture=dict(wire_version=4,remote_capable=True,adc_calibrated=True,current_calibrated=True,
                             fixture_single=True,fixture_capable=True,fixture_pwm=True,
                             fixture_manual_target_max_mv=14500,current_ma=0,target_mv=0,pwm_counts=0,
                             out_mv=8900,remote_armed=False,mode='IDLE')
                def update(n,**fields):
                    s.ingest(row(n,**dict(fixture,**fields)),time.monotonic(),None)
                    w.render()
                update(1,virtual_battery_capable=False,virtual_battery_readiness='Requires 500 Hz')
                self.assertFalse(w.virtual_test.isEnabled())
                self.assertIn('500 Hz',w.virtual_test.toolTip())
                update(2,virtual_battery_capable=True,fixture_mask=0,fixture_duty=0)
                self.assertTrue(w.virtual_test.isEnabled())

                def edit_dialog(dialog,keep=None):
                    buttons=dialog.findChild(QtWidgets.QDialogButtonBox)
                    start=buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
                    cancel=buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
                    self.assertEqual(dialog.windowTitle(),'Virtual battery charge')
                    self.assertFalse(start.isEnabled())
                    self.assertTrue(cancel.isDefault())
                    check=dialog.findChild(QtWidgets.QCheckBox)
                    self.assertFalse(check.isChecked())
                    if keep is None:
                        cancel.click()
                        return QtWidgets.QDialog.DialogCode.Rejected
                    full,peak=dialog.findChildren(QtWidgets.QSpinBox)
                    full.setValue(4800)
                    self.assertFalse(start.isEnabled())
                    peak.setValue(5500)
                    self.assertTrue(start.isEnabled())
                    check.setChecked(keep)
                    start.click()
                    return QtWidgets.QDialog.DialogCode.Accepted

                for keep in (None,False,True):
                    with patch.object(QtWidgets.QDialog,'exec',lambda d:edit_dialog(d,keep)):
                        self.assertEqual(w.confirm_test('VBATTEST',10000),
                                         None if keep is None else ('VBATTEST 4800 5500',keep))
                    self.assertEqual(w.path,path)
                w.fixture_duty.setValue(10)
                update(3,remote_host='ACTIVE',remote_armed=True,target_mv=14200,out_mv=14200,
                       fixture_mask=0,fixture_duty=0)
                self.assertTrue(w.fixture_start.isEnabled())
                w.setpoint.setValue(14.5)
                update(4,fixture_mask=3,fixture_duty=10,fixture_manual=True)
                self.assertTrue(w.set_button.isEnabled())
                self.assertFalse(w.virtual_test.isEnabled())
                update(5,test_kind='virtual_battery',test_state='RUNNING',fixture_mask=0,fixture_duty=0)
                self.assertTrue(w.test_stop.isEnabled())
                self.assertFalse(w.virtual_test.isEnabled())
            finally:
                w.archive_pool.shutdown()
                w.close()

    def test_virtual_archive_distinguishes_telemetry_from_physical_off(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'session'
            folder.mkdir()
            path=folder/'run.jsonl'
            args=SimpleNamespace(host='127.0.0.1',port=8765,snapshots=False)
            s=LiveState(path=path)
            w=Dashboard(args,s,path,settings=self.settings)
            try:
                with path.open('wb',buffering=0) as raw:
                    now=time.monotonic()
                    s.link(True,'connected')
                    w.begin_auto('VBATTEST 4800 5500',now)
                    s.ingest(row(1,test_state='RUNNING',test_kind='virtual_battery',
                                 event=['TEST_START']),now,raw)
                    w.advance_auto(now)
                    s.ingest(row(2,test_state='DONE',test_kind='virtual_battery',event=['TEST_END'],
                                 mode='IDLE',target_mv=0,pwm_counts=0,fixture_mask=0,fixture_duty=0,
                                 virtual_off_observed=True,virtual_charge_reason='ABS_TAIL',
                                 feedback_charge_mah=27),now+.1,raw)
                    w.advance_auto(now+.1)
                self.assertIsNone(w.auto_run)
                saved=w.archive_job.result(timeout=5)
                with zipfile.ZipFile(saved) as z:
                    for suffix in ('-launch.summary.json','-virtual-battery.summary.json'):
                        item=next(n for n in z.namelist() if n.endswith(suffix))
                        summary=json.loads(z.read(item))
                        self.assertFalse(summary['physical_off_verified'])
                        if suffix.startswith('-virtual'):
                            self.assertEqual(summary['last_sample']['virtual_charge_reason'],'ABS_TAIL')
                            self.assertEqual(summary['last_sample']['feedback_charge_mah'],27)
                        else:
                            self.assertTrue(summary['virtual_off_observed'])
            finally:
                w.archive_pool.shutdown()
                w.close()

    def test_reset_without_recording(self):
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        s=LiveState()
        recv=Receiver(args,s,None)
        try:
            s.ingest(row(),1,None)
            new,path=recv.new_session()
            self.assertIsNone(path)
            self.assertEqual(new.total,0)
            self.assertIsNone(recv.raw)
        finally:
            recv.close()

    def test_no_log_and_invalid_break(self):
        s=LiveState()
        s.link(True,"connected")
        s.ingest(row(),1,None)
        s.ingest(b"invalid",1.1,None)
        self.assertIsNone(s.history.previous)
        s.ingest(row(2),1.2,None)
        self.assertTrue(s.history.points[-1][2])
        self.assertEqual(s.total,2)
        self.assertEqual(s.invalid,1)


    def test_cv_connected_menu_uses_bridge_capabilities(self):
        import os
        from test_uart_diag import extended_frame
        from uart_bridge import make_observer_parser
        with patch.dict(os.environ,CHARGE05_OBSERVER='1',CHARGE05_DIAG='1'), tempfile.TemporaryDirectory() as d:
            state=LiveState(path=Path(d)/'raw.jsonl')
            state.connected=True
            args=SimpleNamespace(host='127.0.0.1',port=8765,snapshots=False)
            w=Dashboard(args,state,Path(d)/'raw.jsonl',settings=self.settings)
            try:
                self.assertFalse(w.cv_closed_no_load_action.isEnabled())
                self.assertFalse(w.cv_closed_load_action.isEnabled())
                self.assertFalse(w.cv_closed_transient_action.isEnabled())
                self.assertFalse(w.cv_closed_setpoint_action.isEnabled())
                self.assertFalse(w.cv_passive_load_action.isEnabled())
                self.assertFalse(w.cv_passive_transient_action.isEnabled())
                parse=make_observer_parser()
                r,=parse(extended_frame(1,0))
                r.update(load_ready=False,load_pwm=False,load_pct=0,bridge_monotonic_s=0,
                         cv_closed_capable=True,cv_closed_load_capable=False)
                state.accept(r,time.monotonic())
                w.render()
                self.assertTrue(w.cv_closed_no_load_action.isEnabled())
                self.assertFalse(w.cv_closed_load_action.isEnabled())
                self.assertTrue(w.set_button.isEnabled())
                self.assertTrue(w.cv_action.isEnabled())
                r['cv_closed_load_capable']=True
                w.render()
                self.assertTrue(w.cv_closed_load_action.isEnabled())
                self.assertTrue(w.cv_closed_transient_action.isEnabled())
                self.assertTrue(w.cv_closed_setpoint_action.isEnabled())
                self.assertTrue(w.cv_passive_load_action.isEnabled())
                self.assertTrue(w.cv_passive_transient_action.isEnabled())
                w.cv_pending=True
                w.render()
                self.assertFalse(w.cv_closed_load_action.isEnabled())
                self.assertFalse(w.cv_closed_transient_action.isEnabled())
                self.assertFalse(w.cv_closed_setpoint_action.isEnabled())
                self.assertFalse(w.cv_passive_load_action.isEnabled())
                self.assertFalse(w.cv_passive_transient_action.isEnabled())
                self.assertTrue(w.test_stop.isEnabled())
            finally:
                w.close()

    def test_cccv_observer_echo_is_read_only(self):
        from uart_gui import Dashboard
        args=SimpleNamespace(host="127.0.0.1",port=8765,snapshots=False)
        state=LiveState()
        state.connected=True
        w=Dashboard(args,state,None,settings=self.settings)
        try:
            r=dict(observer=True,cv_isolated=True,seq=1,cmd_mv=520,
                   acs_mv=2600,adj_mv=510,gate_mv=1700,psu_mv=12000,
                   vdd_mv=5000,ref_adc=500,pwm_counts=1500,
                   load_ready=False,load_pwm=False,load_pct=0,
                   cccv_dual=True,cc_target_ma=2500,cc_pwm_counts=1237)
            state.accept(r,time.monotonic())
            w.render()
            self.assertIn("2500 mA",w.values["cc_target"].text())
            self.assertIn("1237/4096",w.values["cc_pwm"].text())
            r.pop("cccv_dual")
            r.pop("cc_target_ma")
            r.pop("cc_pwm_counts")
            state.accept(r,time.monotonic())
            w.render()
            self.assertEqual(w.values["cc_target"].text(),"—")
            self.assertEqual(w.values["cc_pwm"].text(),"—")
        finally:
            w.archive_pool.shutdown()
            w.close()

    def test_cv_adc_menu_capability(self):
        from test_uart_diag import extended_frame
        from uart_bridge import make_observer_parser
        import os
        with patch.dict(os.environ,CHARGE05_OBSERVER='1',CHARGE05_DIAG='1'), tempfile.TemporaryDirectory() as d:
            state=LiveState(path=Path(d)/'raw.jsonl')
            state.connected=True
            args=SimpleNamespace(host='127.0.0.1',port=8765,snapshots=False)
            w=Dashboard(args,state,Path(d)/'raw.jsonl',settings=self.settings)
            try:
                self.assertFalse(w.adc_action.isEnabled())
                parser=make_observer_parser()
                r,=parser(extended_frame(1,0))
                r.update(load_ready=False,load_pwm=False,load_pct=0,bridge_monotonic_s=0)
                state.accept(r,time.monotonic())
                w.render()
                self.assertTrue(w.adc_action.isEnabled())
                self.assertTrue(w.cv_action.isEnabled())
                w.cv_pending=True
                w.render()
                self.assertFalse(w.adc_action.isEnabled())
                self.assertTrue(w.test_stop.isEnabled())
                w.cv_pending=False
                r['echo_mv']=10000
                w.render()
                self.assertFalse(w.adc_action.isEnabled())
                self.assertTrue(w.cv_action.isEnabled())
                r['echo_mv']=12000
                r.pop('cv_adc_capable')
                w.render()
                self.assertFalse(w.adc_action.isEnabled())
            finally:
                w.close()
