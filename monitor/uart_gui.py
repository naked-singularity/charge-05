"""Unified Qt monitor. One TCP connection; shared reports, control and parser."""
import time
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork
import numpy as np
import pyqtgraph as pg

from uart_tui import State, Lines, voltage, signed, number, current_text, temperature_text, value_styles, session_path
from uart_graphs import History, create_plots, render_plots, reset_plot_view
from report_zip import export_session, snapshot_session

COLORS = dict(text="#d0d0d0", dim="#8a8a8a", title="#e0e0e0", ok="#87d787",
              warn="#ffaf5f", error="#d78787", event="#87afd7", info="#bcbcbc",
              target="#87afd7", pwm="#af87d7")


class LiveState(State):
    """The same validated samples drive reports, numerical display and graphs."""
    def __init__(self,hold_log=None,path=None):
        self.history=History()
        self.event_count=0
        super().__init__(hold_log,path)

    def log(self,message,level="info"):
        super().log(message,level)
        self.event_count+=1

    def link(self,connected,message):
        self.history.break_line()
        super().link(connected,message)
        if not connected:
            self.last=None

    def accept(self,row,now):
        if self.last is not None and now-self.last>=2:
            self.history.break_line()
        super().accept(row,now)
        self.history.accept(row)

    def ingest(self,line,now,raw):
        before=self.invalid
        super().ingest(line,now,raw)
        if self.invalid!=before:
            self.history.break_line()


class Receiver:
    """Nonblocking Qt socket; retry without a second reader or GUI wait."""
    def __init__(self,args,state,raw):
        self.args,self.state,self.raw=args,state,raw
        self.socket=QtNetwork.QTcpSocket()
        self.socket.setReadBufferSize(524288)
        self.lines=Lines()
        self.attempted=False
        self.retry=0.0
        self.started=0.0
        self.last_ping=0.0
        self.socket.connected.connect(self.on_connected)

    def on_connected(self):
        self.lines=Lines()
        self.last_ping=0.0
        self.socket.setSocketOption(QtNetwork.QAbstractSocket.SocketOption.LowDelayOption,1)
        self.state.link(True,"TCP connected; waiting for data")

    def command(self, text):
        if self.socket.state()!=QtNetwork.QAbstractSocket.SocketState.ConnectedState:
            return False
        payload=(text+'\n').encode('ascii')
        if self.socket.write(payload)!=len(payload):
            return False
        self.socket.flush() # nonblocking: avoid waiting on queued control bytes
        return True

    def heartbeat(self,now):
        if (now-self.last_ping>=0.30 and ((self.state.row or {}).get('remote_capable') or (self.state.row or {}).get('adc_diagnostic'))
                and self.state.health(now)=='LIVE'):
            if self.command('PING'):
                self.last_ping=now
            else:
                self.state.log("Client PING write failed","warn")

    def drain(self,now):
        for _ in range(32):
            if not self.socket.bytesAvailable():
                break
            data=bytes(self.socket.read(16384))
            if not data:
                break
            for line in self.lines.feed(data):
                self.state.ingest(line,time.monotonic(),self.raw)

    def tick(self):
        now=time.monotonic()
        st=self.socket.state()
        S=QtNetwork.QAbstractSocket.SocketState
        if st==S.ConnectedState:
            if not self.state.connected:
                self.on_connected()
            self.heartbeat(now)
            self.drain(now)
            self.heartbeat(time.monotonic())
        elif st==S.UnconnectedState:
            if self.attempted:
                if self.state.connected:
                    self.drain(now)
                if self.lines.buf or self.lines.discarding:
                    self.state.log("Incomplete final record discarded","warn")
                self.lines=Lines()
                self.state.link(False,"Disconnected: "+self.socket.errorString())
                self.attempted=False
                self.retry=now+2
            if now>=self.retry:
                self.attempted=True
                self.started=now
                self.socket.connectToHost(self.args.host,self.args.port)
        elif now-self.started>=3 and not self.state.connected:
            self.socket.abort()

    def new_session(self):
        """Rotate recording and display state at a complete-record boundary."""
        if self.state.connected:
            self.drain(time.monotonic())
        old=self.state
        # Allocate first: on open failure the original recording remains active.
        path=raw=hold=None
        if old.tests.path is not None:
            custom=getattr(self.args,'log',None)
            path=session_path(custom,root=old.tests.path.parent.parent)
            try:
                raw=path.open('xb',buffering=0)
                hold=path.with_name(path.stem+'-hold.jsonl').open('xb',buffering=0)
            except OSError:
                if raw is not None:
                    raw.close()
                raise
        new=LiveState(hold,path)
        new.show_samples=old.show_samples
        new.connected=old.connected
        try:
            old.hold.interrupt('session reset')
            old.tests.finish('session reset')
        except OSError:
            if raw is not None:
                raw.close()
                hold.close()
            raise
        if self.raw is not None:
            self.raw.close()
        if old.hold.output is not None:
            old.hold.output.close()
        self.state,self.raw=new,raw
        new.log('New session | recording continues' if path else 'New session | recording disabled')
        # Keep the TCP connection and partial JSONL line. A line completed
        # after this boundary belongs to the new session, never two files.
        return new,path

    def close(self):
        if self.state.connected:
            self.drain(time.monotonic())
        self.socket.abort()
        self.state.hold.interrupt("monitor exited")
        self.state.tests.finish("monitor exited")
        if self.raw is not None:
            self.raw.close()
        if self.state.hold.output is not None:
            self.state.hold.output.close()


def set_value(label,text,color="text"):
    label.setText(str(text))
    label.setStyleSheet("color:"+COLORS[color])


def profile_timer_text(row, live):
    """Display source counters, never extrapolate time from the GUI clock."""
    if not row or not row.get("remote_profile"):
        return ""
    state=row.get("charge_state") or "ARMING"
    def duration(value):
        if type(value) not in (int,float) or not np.isfinite(value) or value<0:
            return "--"
        seconds=int(value)
        return f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}"
    elapsed,goal=row.get("charge_valid_s"),row.get("charge_goal_s")
    wall,limit=row.get("charge_wall_s"),row.get("charge_wall_limit_s")
    name={"START":"Load/voltage qualification", "BULK":"Voltage qualification","ABSORPTION":"Qualified absorption",
          "FLOAT":"Rebulk qualification"}.get(state,"Qualification")
    remaining=(max(0,goal-elapsed) if type(goal) in (int,float)
               and type(elapsed) in (int,float) else None)
    line=f"{state} | {name}: {duration(elapsed)} / {duration(goal)} | remaining {duration(remaining)}"
    line+=f" | Stage elapsed {duration(wall)}"
    if limit is not None:
        line+=f" / {duration(limit)} max"
    if row.get("charge_tail_enabled"):
        line=line.replace("Qualified absorption:", "Minimum qualified absorption:",1)
        threshold=row.get("charge_tail_ma")
        threshold_text=f"{threshold/1000:.2f} A" if type(threshold) is int else "--"
        line+=f" | Tail <= {threshold_text}: {duration(row.get('charge_tail_s'))} / {duration(row.get('charge_tail_goal_s'))}"
        line+=" | "+(str(row.get("charge_tail_condition") or "") if live else "STALE")
        line+=f" | Valid max {duration(row.get('charge_abs_valid_limit_s'))}"
    if row.get("charge_bench"):
        line="BENCH | "+line
        if state=="BULK":
            line+=" | Remove one strip after CP stabilizes"
        elif state=="FLOAT":
            line+=" | Verify configured float voltage; STOP when done"
    if row.get("charge_reason"):
        line+=" | "+str(row["charge_reason"])
    line+=" | "+(str(row.get("charge_condition") or "timer detail unavailable") if live else "STALE — not live")
    return line


class Dashboard(QtWidgets.QWidget):
    def __init__(self,args,state,path,settings=None):
        super().__init__()
        self.settings=settings if settings is not None else QtCore.QSettings("Charge-05","Monitor")
        self.args,self.state,self.path=args,state,path
        self.last_plot=None
        self.last_event=0
        self.skip_voltage_warning=False
        self.archive_job=None
        self.auto_run=None
        self.archive_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='report-zip')
        self.setWindowTitle("Charge-05 · S72 monitor")
        self.resize(1320,740)
        self.setMinimumSize(940,560)
        self.setStyleSheet("""
            QWidget { background:#15171b; color:#d0d0d0; font-size:12px; }
            QGroupBox { border:1px solid #343941; border-radius:5px; margin-top:9px; padding-top:8px; }
            QGroupBox::title { subcontrol-origin:margin; left:8px; padding:0 4px; color:#bfc5cf; }
            QPlainTextEdit { background:#101216; border:1px solid #343941; font-family:monospace; }
            QPushButton,QComboBox { background:#242932; border:1px solid #414852; border-radius:4px; padding:4px 8px; }
            QPushButton:disabled { color:#686d76; background:#1a1d22; border-color:#2b3037; }
            QPushButton:hover:enabled { background:#333b48; border-color:#718096; }
            QPushButton:pressed:enabled { background:#414b5a; }
            QSplitter::handle { background:#30343b; }
            QCheckBox { spacing:4px; }
        """)
        outer=QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8,8,8,8)
        outer.setSpacing(5)
        bar=QtWidgets.QHBoxLayout()
        self.status=QtWidgets.QLabel("DISCONNECTED")
        self.status.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Preferred)
        bar.addWidget(self.status,1)
        self.pause=QtWidgets.QCheckBox("Pause display")
        self.snapshots=QtWidgets.QCheckBox("1s snapshots")
        self.snapshots.setChecked(args.snapshots)
        self.snapshots.toggled.connect(self.set_snapshots)
        self.follow=QtWidgets.QCheckBox("Follow")
        self.follow.setChecked(True)
        self.smooth=QtWidgets.QCheckBox("EMA")
        self.smooth.setChecked(True)
        self.window=QtWidgets.QComboBox()
        for sec in (15,30,60,120,300):
            self.window.addItem(f"{sec}s",sec)
        self.window.setCurrentIndex(1)
        self.reset_zoom_button=QtWidgets.QPushButton("Reset zoom")
        self.reset_zoom_button.setToolTip("Restore Follow, 30 s, EMA, automatic Y ranges and full PWM range")
        self.reset_zoom_button.clicked.connect(self.reset_zoom)
        for control in (self.pause,self.snapshots,self.follow,self.smooth,self.window,self.reset_zoom_button):
            bar.addWidget(control)
        outer.addLayout(bar)
        self.vertical_splitter=vertical=QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        outer.addWidget(vertical,1)
        self.top_splitter=top=QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        vertical.addWidget(top)
        left=QtWidgets.QWidget()
        left.setMinimumWidth(294)
        side=QtWidgets.QVBoxLayout(left)
        side.setContentsMargins(0,0,4,0)
        side.setSpacing(4)
        self.values={}
        def group(title,fields,columns=1,big=False):
            box=QtWidgets.QGroupBox(title)
            grid=QtWidgets.QGridLayout(box)
            grid.setContentsMargins(8,10,8,5)
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(2)
            for i,(key,name) in enumerate(fields):
                rr,cc=divmod(i,columns)
                label=QtWidgets.QLabel(name)
                label.setStyleSheet("color:#8a8a8a")
                val=QtWidgets.QLabel("--")
                val.setTextFormat(QtCore.Qt.TextFormat.PlainText)
                val.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
                if key=="hold":
                    val.setWordWrap(True)
                if big:
                    font=val.font()
                    font.setPointSize(15)
                    font.setBold(True)
                    val.setFont(font)
                    grid.addWidget(label,rr*2,cc)
                    grid.addWidget(val,rr*2+1,cc)
                else:
                    grid.addWidget(label,rr,cc*2)
                    grid.addWidget(val,rr,cc*2+1)
                self.values[key]=val
            side.addWidget(box)
        group("CURRENT VALUES",[("out","OUT"),("target","TARGET"),("current","CURRENT / SHORT"),("current_mean","CURRENT AVG / 10ms"),("power","POWER")],2,True)
        group("REGULATION",[("error","ERROR"),("pwm","PWM"),("mode","MODE"),("fault","FAULT"),("hold","TO HOLD / REHOLD")])
        group("CONTROL VALUES",[("gate","TEMP / VGS"),("acs","ACS_SUM / ADJ"),("adc","ADC / INTREF"),("vdd","VDD / CAL"),("effective","EFFECTIVE PWM"),("counters","SEQ / LOOP"),("flags","SETTLED / FLAGS")])
        group("ROLLING 5s",[("range_out","OUT"),("range_gate","TEMP / VGS"),("range_current","I / ADJ")])
        side.addStretch(1)
        scroll=QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(left)
        scroll.setMinimumWidth(315)
        top.addWidget(scroll)
        plots,self.axis,self.traces=create_plots(pg,QtCore)
        top.addWidget(plots)
        top.setStretchFactor(0,0)
        top.setStretchFactor(1,1)
        top.setSizes([340,980])
        journal=QtWidgets.QWidget()
        jlayout=QtWidgets.QVBoxLayout(journal)
        jlayout.setContentsMargins(0,0,0,0)
        jbar=QtWidgets.QHBoxLayout()
        jbar.addWidget(QtWidgets.QLabel("EVENT LOG"),1)
        self.jfollow=QtWidgets.QCheckBox("Follow log")
        self.jfollow.setChecked(True)
        jbar.addWidget(self.jfollow)
        jlayout.addLayout(jbar)
        self.journal=QtWidgets.QPlainTextEdit()
        self.journal.setReadOnly(True)
        self.journal.setMaximumBlockCount(1000)
        self.journal.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        jlayout.addWidget(self.journal)
        vertical.addWidget(journal)
        vertical.setStretchFactor(0,1)
        vertical.setStretchFactor(1,0)
        vertical.setSizes([560,130])
        control=QtWidgets.QHBoxLayout()
        self.setpoint=QtWidgets.QDoubleSpinBox()
        self.setpoint.setDecimals(1)
        self.setpoint.setRange(10.0,14.5)
        self.setpoint.setSingleStep(0.1)
        self.setpoint.setSuffix(' V')
        self.setpoint.setValue(10.0)
        control.addWidget(self.setpoint)
        self.set_button=QtWidgets.QPushButton('Set voltage')
        self.auto_button=QtWidgets.QPushButton('Run autotest')
        self.load_button=QtWidgets.QPushButton('Load autotest')
        self.profile_button=QtWidgets.QPushButton('Profile (manual loads)')
        self.stop_button=QtWidgets.QPushButton('STOP / PWM 0')
        for button in (self.set_button,self.auto_button,self.load_button,self.profile_button,self.stop_button):
            button.setEnabled(False)
            control.addWidget(button)
        self.remote_status=QtWidgets.QLabel('Read only')
        self.remote_status.setWordWrap(True)
        self.remote_status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.remote_status.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Preferred)
        self.remote_status.setMinimumWidth(160)
        control.addWidget(self.remote_status,1)
        outer.addLayout(control)
        fixture_bar=QtWidgets.QHBoxLayout()
        self.fixture_a=QtWidgets.QPushButton("A")
        self.fixture_b=QtWidgets.QPushButton("B")
        self.fixture_both=QtWidgets.QPushButton("A+B")
        self.fixture_seconds=QtWidgets.QSpinBox()
        self.fixture_seconds.setRange(0,86400)
        self.fixture_seconds.setValue(10)
        self.fixture_seconds.setSuffix(" s")
        self.fixture_seconds.setSpecialValueText("Until OFF")
        self.fixture_seconds.setToolTip("0 = until OFF, while connected and guarded")
        fixture_bar.addWidget(self.fixture_seconds)
        self.fixture_off=QtWidgets.QPushButton("Loads OFF")
        self.fixture_duty=QtWidgets.QComboBox()
        for duty in (100,75,50,25):
            self.fixture_duty.addItem(f"{duty}%",duty)
        self.fixture_duty.setEnabled(False)
        fixture_bar.addWidget(self.fixture_duty)
        self.fixture_profile=QtWidgets.QPushButton("Profile + GPIO")
        self.pwm_test=QtWidgets.QPushButton("PWM autotest")
        self.pwm_test.setEnabled(False)
        self.pwm_test.setToolTip("Passive A/B current characterization at 500 Hz")
        self.fixture_status=QtWidgets.QLabel("GPIO disabled")
        self.fixture_profile.setToolTip("Automatic switched loads; requires GPIO-enabled axon service")
        for widget in (self.fixture_a,self.fixture_b,self.fixture_both,self.fixture_off,self.fixture_profile):
            widget.setEnabled(False)
            fixture_bar.addWidget(widget)
        fixture_bar.addWidget(self.pwm_test)
        fixture_bar.addWidget(self.fixture_status,1)
        outer.addLayout(fixture_bar)
        self.load_prompt=QtWidgets.QLabel()
        self.load_prompt.setWordWrap(True)
        self.load_prompt.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.load_prompt.setStyleSheet('color:#ffaf5f; font-weight:bold;')
        self.load_prompt.hide()
        outer.addWidget(self.load_prompt)
        self.profile_timer=QtWidgets.QLabel()
        self.profile_timer.setWordWrap(True)
        self.profile_timer.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.profile_timer.hide()
        outer.addWidget(self.profile_timer)
        self.test_result=QtWidgets.QLabel()
        self.test_result.setWordWrap(True)
        self.test_result.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.test_result.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.test_result.hide()
        outer.addWidget(self.test_result)
        footer=QtWidgets.QHBoxLayout()
        self.session=QtWidgets.QLabel()
        self.session.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.session.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Preferred)
        self.session.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.session,1)
        self.keep_session=QtWidgets.QCheckBox("Keep current session")
        self.keep_session.setChecked(False)
        self.keep_session.setToolTip("Autotests create a new recording by default; checked: append to this session. ZIP is automatic.")
        footer.addWidget(self.keep_session)
        self.new_session_button=QtWidgets.QPushButton("New session")
        self.new_session_button.setToolTip("Finish current reports, clear graphs and start a new recording; MCU unchanged")
        footer.addWidget(self.new_session_button)
        self.folder=QtWidgets.QPushButton("Open session folder")
        self.folder.setEnabled(path is not None)
        self.folder.clicked.connect(self.open_folder)
        footer.addWidget(self.folder)
        self.archive=QtWidgets.QPushButton('Export ZIP')
        self.archive.setEnabled(path is not None)
        self.archive.clicked.connect(self.save_archive)
        footer.addWidget(self.archive)
        outer.addLayout(footer)
        self.smooth.toggled.connect(lambda _:self.invalidate_plot())
        self.follow.toggled.connect(lambda _:self.invalidate_plot())
        self.window.currentIndexChanged.connect(lambda _:self.invalidate_plot())
        self.shortcuts=[]
        for key,action in (("P",self.pause.toggle),("S",self.snapshots.toggle),("Q",self.close)):
            shortcut=QtGui.QShortcut(QtGui.QKeySequence(key),self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)
        self.restore_layout()

    def restore_layout(self):
        geometry=self.settings.value("layout/geometry")
        if isinstance(geometry,QtCore.QByteArray) and not geometry.isEmpty():
            self.restoreGeometry(geometry)
        for key,splitter in (("layout/top",self.top_splitter),("layout/vertical",self.vertical_splitter)):
            saved=self.settings.value(key)
            if isinstance(saved,QtCore.QByteArray) and not saved.isEmpty():
                splitter.restoreState(saved)

    def closeEvent(self,event):
        self.settings.setValue("layout/geometry",self.saveGeometry())
        self.settings.setValue("layout/top",self.top_splitter.saveState())
        self.settings.setValue("layout/vertical",self.vertical_splitter.saveState())
        self.settings.sync()
        super().closeEvent(event)

    def reset_zoom(self):
        self.follow.setChecked(True)
        self.smooth.setChecked(True)
        self.window.setCurrentIndex(self.window.findData(30))
        reset_plot_view(self.axis,self.traces)
        self.invalidate_plot()

    def open_folder(self):
        if self.path is not None:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(self.path.parent.resolve())))

    def confirm_load(self):
        dialog=QtWidgets.QDialog(self)
        dialog.setWindowTitle("Load autotest")
        layout=QtWidgets.QFormLayout(dialog)
        strips=QtWidgets.QComboBox()
        strips.addItems(["1 heating strip","2 heating strips in parallel"])
        ceiling=QtWidgets.QComboBox()
        ceiling.addItems(["12.0 V","13.0 V","13.5 V","14.2 V"])
        ceiling.setCurrentIndex(3)
        layout.addRow("Load",strips)
        layout.addRow("Maximum voltage",ceiling)
        warning=QtWidgets.QLabel("Supervised heating strips only. No battery, inverter or LED strip. Confirm ratings, external fuse/current limit <=10 A, independent power limit <=105 W, cooling and safe DC switching. Above 13.8 V is experimental. Three cycles per voltage; two-strip test includes a 20-minute final thermal dwell. Watch DMM and temperature. STOP returns PWM to zero, not power off.")
        warning.setWordWrap(True)
        warning.setMaximumWidth(480)
        layout.addRow(warning)
        buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setAutoDefault(False)
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        layout.addRow(buttons)
        if dialog.exec()!=QtWidgets.QDialog.DialogCode.Accepted:
            return None
        return strips.currentIndex()+1,(12000,13000,13500,14200)[ceiling.currentIndex()]

    def confirm_voltage(self, kind, value):
        if kind=='SET' and self.skip_voltage_warning:
            return True
        dialog=QtWidgets.QMessageBox(self)
        dialog.setWindowTitle('Confirm bench command')
        dialog.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        dialog.setText(f'{kind} {value/1000:.1f} V?')
        dialog.setInformativeText('Supervised bench only, no battery/inverter. Confirm load rating; above 13.5 V unloaded only. STOP is not a power disconnect.')
        dialog.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No)
        dialog.setDefaultButton(QtWidgets.QMessageBox.StandardButton.No)
        check=None
        if kind=='SET':
            check=QtWidgets.QCheckBox('Do not ask again in this session',dialog)
            dialog.setCheckBox(check)
        accepted=dialog.exec()==QtWidgets.QMessageBox.StandardButton.Yes
        if accepted and check is not None and check.isChecked():
            self.skip_voltage_warning=True
        return accepted

    def save_archive(self):
        if self.auto_run is not None or self.state.tests.raw is not None or (self.state.row or {}).get('test_state')=='RUNNING':
            return
        self.queue_archive()

    def queue_archive(self):
        if self.path is None or self.archive_job is not None:
            return False
        try:
            files=snapshot_session(self.path)
            stamp=QtCore.QDateTime.currentDateTime().toString('yyyyMMdd-HHmmss-zzz')
            dest=self.path.parent.parent/(self.path.parent.name+'-'+stamp+'.zip')
            self.archive_job=self.archive_pool.submit(export_session,self.path,dest,files)
            self.archive.setEnabled(False)
            self.archive.setText('Exporting...')
            return True
        except (OSError,ValueError) as exc:
            QtWidgets.QMessageBox.critical(self,'Cannot export ZIP',str(exc))
            return False

    def begin_auto(self, text, now):
        self.state.test_result=None
        self.state.test_running=False
        self.auto_run=dict(command=text, start=now, seen=False, terminal=None,
                           stop_at=None, result=None)

    def advance_auto(self, now, stop=None):
        run=self.auto_run
        if run is None:
            return
        s=self.state
        r=s.row or {}
        if s.test_running:
            run['seen']=True
        if s.test_result is not None and run['terminal'] is None:
            run['terminal']=now
            run['result']=s.test_result
        if run['terminal'] is None and (s.health(now)!='LIVE' or
                (not run['seen'] and now-run['start']>=4)):
            # A newly rotated session initially has no sample. Allow the
            # normal start acknowledgement interval before declaring loss.
            if not run['seen'] and now-run['start']<4:
                return
            reason='Connection/telemetry lost' if run['seen'] else 'No TEST_START acknowledgement'
            s.tests.finish(reason)
            s.remember_test_result('INTERRUPTED',reason,s.row)
            run['terminal']=now
            run['result']=s.test_result
        if run['terminal'] is None:
            return
        # Include final idle/OFF evidence when available. Bound the wait on
        # a fault or disconnected device; do not claim a confirmed stop.
        fixture_test=run['command'] in ('PWMTEST','PROFILE GPIO')
        safe=(s.health(now)=='LIVE' and not r.get('boot') and r.get('fault')=='NONE'
              and not r.get('target_mv') and not r.get('pwm_counts')
              and not r.get('remote_armed')
              and (r.get('fixture_mask')==0 if fixture_test else r.get('fixture_mask') in (0,None))
              and r.get('test_state')!='RUNNING'
              and r.get('remote_host') not in ('ARMING','ACTIVE','STOPPING'))
        result=run['result'] or s.test_result or ('INTERRUPTED','No terminal result','')
        if result[0]!='DONE' and not safe and run['stop_at'] is None and stop is not None:
            run['stop_at']=now
            if not stop():
                s.log('Autotest abort STOP not sent; check physical load','warn')
        if run['stop_at'] is not None:
            safe=bool(safe and s.last is not None and s.last>run['stop_at'])
        if not safe and now-run['terminal']<2:
            return
        s.tests.finish('interrupted' if not safe else 'terminal')
        stamp=QtCore.QDateTime.currentDateTime().toString('yyyyMMdd-HHmmss-zzz')
        try:
            self.path.with_name(self.path.stem+'-'+stamp+'-launch.summary.json').write_text(
                json.dumps(dict(command=run['command'],status=result[0],reason=result[1],
                                passive_off_confirmed=safe),indent=2)+'\n')
        except OSError as exc:
            s.log('Autotest launch summary failed: '+str(exc),'warn')
        self.auto_run=None
        self.queue_archive()

    def check_archive(self):
        job=self.archive_job
        if job is None or not job.done():
            return
        self.archive_job=None
        self.archive.setText('Export ZIP')
        try:
            saved=job.result()
        except Exception as exc:
            self.state.log('ZIP failed: '+str(exc),'warn')
            QtWidgets.QMessageBox.critical(self,'Cannot export ZIP',str(exc))
        else:
            self.state.log('ZIP: '+str(saved),'event')
            QtWidgets.QMessageBox.information(self,'Report ready',str(saved))

    def replace_session(self,state,path):
        self.state,self.path=state,path
        self.skip_voltage_warning=False
        self.last_event=0
        self.last_plot=None
        self.pause.setChecked(False)
        self.follow.setChecked(True)
        self.jfollow.setChecked(True)
        self.journal.clear()
        for label in self.values.values():
            set_value(label,'--','dim')
        self.folder.setEnabled(path is not None)
        self.archive.setEnabled(path is not None)
        self.axis.setXRange(0,self.window.currentData(),padding=0)
        self.render()

    def set_snapshots(self,enabled):
        self.state.show_samples=enabled
        self.state.last_summary=None

    def invalidate_plot(self):
        self.last_plot=None

    def render(self):
        self.check_archive()
        s=self.state
        now=time.monotonic()
        s.prune(now)
        health=s.health(now)
        live=health=="LIVE"
        age=s.age(now)
        paused=self.pause.isChecked()
        set_value(self.status,f"{health} | {self.args.host}:{self.args.port} | age "+("--" if age is None else f"{age:.2f}s")+f" | {s.rate():.1f} frames/s"+(" | DISPLAY PAUSED (recording continues)" if paused else " | UART"),"warn" if paused or not live else "ok")
        self.status.setToolTip(self.status.text())
        r=s.row
        # Do not clamp the initial value while awaiting a live frame.
        # Only older firmware requires the historical 12 V lower bound.
        if live and r:
            minimum=10.0 if r.get('wire_version')==4 else 12.0
            if self.setpoint.minimum()!=minimum:
                self.setpoint.setMinimum(minimum)
        capable=bool(live and r and r.get('remote_capable') and r.get('adc_calibrated') and not r['boot'] and r['fault']=='NONE')
        remote=(r or {}).get('remote_host','IDLE')
        active=remote in ('ARMING','ACTIVE','STOPPING')
        running=(r or {}).get('test_state')=='RUNNING'
        idle=bool(r and not r['target_mv'] and not r['pwm_counts'] and not r.get('remote_armed'))
        profile_active=bool(r and (r.get('remote_profile') or r.get('charge_state') in ('BULK','ABSORPTION','FLOAT')))
        can_set=capable and not profile_active and not running and (idle and not active or remote=='ACTIVE')
        self.set_button.setEnabled(can_set)
        self.auto_button.setEnabled(capable and idle and not active and not running and self.path is not None)
        load_ready=bool(capable and r.get('load_test_capable') and r.get('current_calibrated') and r.get('current_ma') is not None and idle and not active and not running and self.path is not None)
        self.load_button.setEnabled(load_ready)
        timer_text=profile_timer_text(r,live)
        self.profile_timer.setText(timer_text)
        self.profile_timer.setVisible(bool(timer_text))
        self.profile_timer.setStyleSheet('color:'+COLORS['target' if live else 'dim'])
        self.profile_button.setVisible(bool(r and r.get('profile_capable')))
        self.profile_button.setEnabled(bool(load_ready and r.get('profile_capable') and r.get('charge_state')=='OFF'))
        self.load_button.setToolTip('Run supervised heating-strip cycles' if load_ready else 'Requires updated OPI bridge, current telemetry, recording and passive IDLE')
        self.load_prompt.setVisible(bool(r and r.get('test_kind')=='load' and (running or r.get('load_prompt'))))
        if r and r.get('test_kind')=='load':
            remaining=r.get('load_remaining_s') if running else None
            countdown='' if remaining is None else f' | {remaining:.1f} s remaining'
            self.load_prompt.setText(f"Load test {r.get('load_strips')} strip(s) | voltage {r.get('load_voltage_index')}/{r.get('load_voltage_count')} | cycle {r.get('load_cycle')}/3 | {voltage(r.get('load_voltage_mv'))} | {r.get('load_prompt','')}{countdown}")
        fixture_ok=bool(live and r and r.get('fixture_capable'))
        mask=(r or {}).get('fixture_mask')
        manual_voltage=bool(remote=='ACTIVE' and r and r.get('remote_armed') and r.get('target_mv')
                            and not profile_active and not running and r.get('test_kind') not in ('load','voltage'))
        diag=bool(r and r.get('adc_diagnostic'))
        diag_hz=(100,500,1000) if (r or {}).get('wire_version')==7 else (500,)
        diag_ready=bool(diag and live and r.get('adc_diag_valid') and r.get('fixture_hz') in diag_hz
                        and idle and not r['boot'] and r['fault']=='NONE' and self.fixture_seconds.value() in range(1,11))
        fixture_manual=bool(fixture_ok and (capable or diag_ready) and (idle and not active or manual_voltage)
                            and not profile_active and not running
                            and r.get('current_calibrated') and r.get('current_ma') is not None
                            and (r.get('fixture_manual') or mask==0 and abs(r['current_ma'])<=300)
                            and r.get('out_mv') is not None and 8000<=r['out_mv']<= (14500 if manual_voltage else 10300)
                            and r['target_mv']<=14200)
        pwm_ready=bool(fixture_ok and r.get('fixture_pwm'))
        self.fixture_duty.setEnabled(fixture_manual and pwm_ready)
        if not pwm_ready:
            self.fixture_duty.setCurrentIndex(0)
        self.fixture_a.setEnabled(fixture_manual)
        self.fixture_b.setEnabled(fixture_manual)
        self.fixture_both.setEnabled(bool(fixture_manual and not diag and r['target_mv']<=12000 and r['out_mv']<=12300))
        self.fixture_seconds.setEnabled(fixture_manual or bool(diag and fixture_ok and idle))
        self.fixture_off.setEnabled(fixture_ok)
        self.fixture_profile.setEnabled(bool(fixture_ok and load_ready and mask==0
                                             and r.get('profile_external') and r.get('charge_state')=='OFF'))
        self.fixture_status.setText(('GPIO '+{0:'OFF',1:'A',2:'B',3:'A+B'}.get(mask,'UNKNOWN')
                                     +(f" | PWM {r.get('fixture_duty')}% / {r.get('fixture_hz') or 100} Hz" if pwm_ready else '')+' | '+(r.get('fixture_note') or '')) if fixture_ok else 'GPIO disabled / unavailable — configure axon service')
        self.pwm_test.setEnabled(bool(live and r and r.get('pwm_test_capable')
                                     and self.path is not None and not running))
        if fixture_ok and mask:
            for button in (self.auto_button,self.load_button,self.profile_button,self.pwm_test):
                button.setEnabled(False)
        self.stop_button.setEnabled(capable or fixture_ok or self.auto_run is not None)
        busy=self.auto_run is not None or self.archive_job is not None
        self.new_session_button.setEnabled(not busy and not running)
        self.keep_session.setEnabled(not busy and not running)
        if busy:
            for button in (self.auto_button,self.load_button,self.profile_button,
                           self.fixture_profile,self.pwm_test,self.set_button,
                           self.fixture_a,self.fixture_b,self.fixture_both):
                button.setEnabled(False)
        self.archive.setEnabled(self.path is not None and not busy and not running and s.tests.raw is None)
        reason=('Waiting for fresh compatible telemetry' if not capable else
                'Autotest running: STOP first' if running else
                'Waiting for ARM/STOP confirmation' if remote in ('ARMING','STOPPING') else
                'Local target active: STOP first' if not can_set else '')
        self.set_button.setToolTip(reason or 'Request selected voltage')
        self.auto_button.setToolTip(reason or ('STOP first to start from IDLE' if not idle else 'Run a recorded autotest'))
        self.archive.setToolTip('Finish or STOP the autotest first' if running or s.tests.raw is not None else 'Create ZIP snapshot without stopping recording')
        note=(r or {}).get('remote_note') or ('Remote '+remote if capable else 'Read only / not ready')
        if diag:
            note = (f"ADC DIAG: short {r['current_ma']} mA | window mean {r['adc_diag_mean_ma']} mA"
                    f" | n={r['adc_diag_count']}, {r['adc_diag_window_us']} us"
                    if r.get('adc_diag_valid') else "ADC DIAG: waiting for valid window")
            reason = "Passive only; one strip, 100/500/1000 Hz, 1–10 s" if r.get('wire_version')==7 else "Passive only; one strip, 500 Hz, 1–10 s"
        self.remote_status.setText(note+(' | '+reason if reason else ''))
        self.remote_status.setToolTip(self.remote_status.text())
        # Results are visible even with display paused and survive STOP,
        # SET, and mutable bridge status messages until the next test/session.
        if running and not live:
            s.interrupt_test("Telemetry stale; final controller state unknown")
        result=s.test_result
        self.test_result.setVisible(result is not None)
        if result is not None:
            status,why,details=result
            message=f"AUTOTEST {status}: {why}"
            if details and status!="DONE":
                message+=" | "+details
            self.test_result.setText(message)
            self.test_result.setToolTip(message)
            self.test_result.setStyleSheet("font-weight:bold; color:"+COLORS["ok" if status=="DONE" else "error"])
        if paused:
            return
        def show(key,text,color="text"):
            set_value(self.values[key],text,color if live else "dim")
        if r is not None:
            style=value_styles(r,live)
            for key,text in (("out",voltage(r["out_mv"])),("target",voltage(r["target_mv"])),("error",signed(r["error_mv"])),("mode",r["mode"]+(" / "+(r.get("charge_state") or "ARMING")+(" TIMEOUT" if r.get("charge_timeout") else "") if profile_active else "")+(" / "+r["test_state"] if r.get("test_state") else "")),("fault",r["fault"])):
                show(key,text,style[key])
            est="" if r.get("current_calibrated") else " EST"
            p=r.get("power_mean_mw",r.get("power_mw"))
            ic="warn" if r.get("current_ma") is not None and est else "text"
            show("current",current_text(r,mean=False),ic)
            show("current_mean",current_text(r,mean=True),"text" if r.get("current_mean_valid") else "warn")
            self.values["current"].setToolTip("Original short ADC sample; used by local CC/CP")
            self.values["current_mean"].setToolTip("128-sample 10 ms mean; invalid/missing window is --. Both values and observed peak retained in JSONL.")
            show("power","--" if p is None else f"{p/1000:.2f} W"+est,ic)
            show("pwm",f"{r['pwm_pct']:.3f}% ({r['pwm_counts']}/4096)","pwm")
            show("gate",temperature_text(r.get("temp_mc")) if r.get("ntc_present") else voltage(r["gate_mv"]))
            show("acs",number(r.get("current_adc_sum")) if r.get("current_calibrated") is not None else voltage(r["adj_mv"]))
            show("adc",number(r["adc_sum"])+" / "+number(r.get("intref_sum")))
            cal=r.get("adc_calibrated")
            show("vdd",voltage(r.get("vdd_mv"))+" / "+("--" if cal is None else "OK" if cal else "LOCK"),"warn" if cal is False else "text")
            show("effective",number(r["effective_pwm_counts"]),"pwm")
            show("counters",f"{r['seq']} / {r['loop']}")
            show("flags",f"{r['settled']} | boot {int(r['boot'])} / frozen {int(r['frozen'])}","error" if r["frozen"] else "text")
        show("hold",s.hold.display().removeprefix("TO HOLD: "),"target")
        for label,key,unit in (("range_out","out_mv","V"),("range_gate","temp_mc" if r and r.get("ntc_present") else "gate_mv","C" if r and r.get("ntc_present") else "V"),("range_current",("current_mean_ma" if r.get("current_acquisition") else "current_ma") if r and r.get("current_calibrated") is not None else "adj_mv","A" if r and r.get("current_calibrated") is not None else "V")):
            lo,hi=s.bounds(key)
            show(label,"--" if lo is None else f"{lo/1000:.3f} .. {hi/1000:.3f} {unit} | PP {hi-lo} m"+unit)
        marker=(s.total,s.history.last,self.follow.isChecked(),self.smooth.isChecked(),self.window.currentData())
        if marker!=self.last_plot:
            render_plots(s.history,self.axis,self.traces,np,self.follow.isChecked(),self.smooth.isChecked(),self.window.currentData())
            self.last_plot=marker
        pending=min(s.event_count-self.last_event,len(s.events))
        if pending:
            scroll=self.journal.verticalScrollBar()
            pos=scroll.value()
            self.journal.appendPlainText("\n".join(f"{stamp} [{level.upper()}] {msg}" for stamp,level,msg in list(s.events)[-pending:]))
            scroll.setValue(scroll.maximum() if self.jfollow.isChecked() else pos)
            self.last_event=s.event_count
        report=s.tests.run_path
        self.session.setText((self.path.parent.name+(" | AUTO: "+report.name if report else "") if self.path else "Recording disabled")+f" | Frames {s.total} | gaps/resets {s.gaps} | invalid {s.invalid} | boots {s.resets}")
        self.session.setToolTip((str(self.path.parent.resolve())+"\\n" if self.path else "")+self.session.text())


def run_gui(args,path,raw,hold_log=None):
    app=pg.mkQApp("Charge-05")
    pg.setConfigOptions(background="#15171b",foreground="#bfc5cf",antialias=True)
    state=LiveState(hold_log,path)
    state.show_samples=args.snapshots
    state.log("Connecting via existing SSH tunnel")
    window=Dashboard(args,state,path)
    receiver=Receiver(args,state,raw)
    def send(kind):
        value=round(window.setpoint.value()*1000)
        if kind in ('FIXTURE A','FIXTURE B','FIXTURE BOTH','FIXTURE OFF','PROFILE GPIO'):
            if kind!='FIXTURE OFF':
                message=('Supervised bench only, no battery/inverter. Verify VGS, isolation, fuses and independent limits first. '
                         + ('Both strips stay wired, initially electrically OFF. A, then A+B at 10 V, switch B OFF and qualify A before ramp; then A OFF for tail (PWM taper if enabled).'
                            if kind=='PROFILE GPIO' else 'Selected load for the configured duration (0 = until OFF). A+B limited to 12 V, single to 14.2 V; instantaneous current/power limits apply. Verify physical wiring and rating.'))
                if QtWidgets.QMessageBox.question(window,'Load fixture',message,
                        QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No,
                        QtWidgets.QMessageBox.StandardButton.No)!=QtWidgets.QMessageBox.StandardButton.Yes:
                    return
            text=(f"{kind} {window.fixture_duty.currentData() if (receiver.state.row or {}).get('fixture_pwm') else 100} {window.fixture_seconds.value()}" if kind in ('FIXTURE A','FIXTURE B','FIXTURE BOTH') else kind)
        elif kind=='PWMTEST':
            if QtWidgets.QMessageBox.question(window,'PWM acquisition autotest',
                'Supervised passive 500 Hz test, both strips wired, energizes one fused heating strip at a time, both 10k G–S, 225 capacitor removed. OFF between steps. Includes low duty and repeated 50/100% references. Independent physical limits required; no battery/inverter. About 4.6 minutes.',
                QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)!=QtWidgets.QMessageBox.StandardButton.Yes:
                return
            text=kind
        elif kind=='PROFILE':
            answer=QtWidgets.QMessageBox.question(window,'Supervised profile test',
                'Resistive test load only. No battery or inverter. Start with BOTH loads electrically OFF. At 10 V follow prompts to switch one strip ON, then the second using independent switching. Never add a second strip at 14.2 V. Switch one OFF in BULK, keep one through minimum absorption, then switch the last OFF to test tail. For automatic switching use Profile + GPIO instead. STOP is not a disconnect.',
                QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)
            if answer!=QtWidgets.QMessageBox.StandardButton.Yes:
                return
            text='PROFILE'
        elif kind=='LOAD':
            config=window.confirm_load()
            if config is None:
                return
            strips,value=config
            text=f'LOAD {value} {strips}'
        else:
            if kind!='STOP' and not window.confirm_voltage(kind,value):
                return
            text=kind if kind=='STOP' else f'{kind} {value}'
        auto=kind in ('AUTO','LOAD','PROFILE','PROFILE GPIO','PWMTEST')
        if auto:
            r=receiver.state.row or {}
            if (window.path is None or window.auto_run is not None or window.archive_job is not None
                    or receiver.state.health(time.monotonic())!='LIVE'
                    or r.get('test_state')=='RUNNING' or r.get('fixture_mask',0) not in (0,None)
                    or r.get('remote_host') in ('ARMING','ACTIVE','STOPPING')
                    or r.get('remote_armed') or r.get('target_mv') or r.get('pwm_counts')):
                QtWidgets.QMessageBox.warning(window,'Autotest not started','Requires idle controller, loads OFF and recording')
                return
            if not window.keep_session.isChecked():
                try:
                    new,new_path=receiver.new_session()
                except OSError as exc:
                    QtWidgets.QMessageBox.critical(window,'Cannot create session',str(exc))
                    return
                window.replace_session(new,new_path)
                print(f"Session directory: {new_path.parent}",flush=True)
            window.begin_auto(text,time.monotonic())
        if not receiver.command(text):
            if auto:
                receiver.state.remember_test_result('INTERRUPTED','Command not sent',receiver.state.row)
            QtWidgets.QMessageBox.warning(window,'Command not sent','UART bridge is disconnected')
        else:
            receiver.state.log('Requested: '+text,'event')
    window.set_button.clicked.connect(lambda:send('SET'))
    window.auto_button.clicked.connect(lambda:send('AUTO'))
    window.load_button.clicked.connect(lambda:send('LOAD'))
    window.profile_button.clicked.connect(lambda:send('PROFILE'))
    window.stop_button.clicked.connect(lambda:send('STOP'))
    window.fixture_a.clicked.connect(lambda:send('FIXTURE A'))
    window.fixture_b.clicked.connect(lambda:send('FIXTURE B'))
    window.fixture_both.clicked.connect(lambda:send('FIXTURE BOTH'))
    window.fixture_off.clicked.connect(lambda:send('FIXTURE OFF'))
    window.fixture_profile.clicked.connect(lambda:send('PROFILE GPIO'))
    window.pwm_test.clicked.connect(lambda:send('PWMTEST'))
    def rotate():
        if (receiver.state.row or {}).get('remote_host') in ('ARMING','ACTIVE','STOPPING'):
            QtWidgets.QMessageBox.warning(window,'Remote active','Stop remote control before rotating session.')
            return
        if receiver.state.tests.raw is not None or (receiver.state.row or {}).get("test_state")=="RUNNING":
            answer=QtWidgets.QMessageBox.question(window,"Autotest running",
                "Finish the current report as interrupted and start a new session? The legacy MCU test will keep running.")
            if answer!=QtWidgets.QMessageBox.StandardButton.Yes:
                return
        try:
            new,new_path=receiver.new_session()
        except OSError as exc:
            QtWidgets.QMessageBox.critical(window,"Cannot create session",str(exc))
            return
        window.replace_session(new,new_path)
        if new_path is not None:
            print(f"Session directory: {new_path.parent}",flush=True)
    window.new_session_button.clicked.connect(rotate)
    timer=QtCore.QTimer()
    timer.setInterval(50)
    def tick():
        try:
            receiver.tick()
            window.advance_auto(time.monotonic(),lambda:receiver.command('STOP'))
        except OSError as exc:
            receiver.command('STOP')
            timer.stop()
            QtWidgets.QMessageBox.critical(window,"Recording failed",str(exc))
            window.close()
    timer.timeout.connect(tick)
    display=QtCore.QTimer()
    display.setInterval(150)
    display.timeout.connect(window.render)
    window.show()
    timer.start()
    display.start()
    try:
        app.exec()
    finally:
        timer.stop()
        display.stop()
        receiver.close()
        receiver.state.connected=False
        receiver.state.last=None
        # A requested test must leave a report even if the operator closes
        # the window. Client loss stops axon; physical OFF is unconfirmed.
        if window.auto_run is not None:
            if receiver.state.test_result is None:
                receiver.state.remember_test_result('INTERRUPTED','Monitor closed',receiver.state.row)
            window.auto_run['terminal']=time.monotonic()-3
            window.advance_auto(time.monotonic())
        window.archive_pool.shutdown(wait=True)
