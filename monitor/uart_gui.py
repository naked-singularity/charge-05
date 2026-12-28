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


THEME_DEFAULTS = dict(background="#15171b", panel="#242932", text="#d0d0d0",
                      muted="#8a8a8a", accent="#87afd7", border="#414852",
                      plot_background="#15171b", plot_text="#bfc5cf")
TEST_NAMES = {"AUTO":"Voltage regulation sweep", "LOAD":"Guided load cycles",
              "PROFILE":"Charge profile — manual loads", "PROFILE GPIO":"Charge profile — automatic GPIO",
              "PWMTEST":"PWM current acquisition (A/B)", "FEEDBACKTEST":"Passive current feedback",
              "VBATTEST":"Virtual battery charge", "CVADCTEST":"CV J2 open / ADC acquisition and PWM phase",
              "CVCLOSEDNOLOAD":"CV closed loop / No load",
              "CVCLOSEDLOAD":"CV closed loop / Load sweep",
              "CVCLOSEDTRANSIENT":"CV closed loop / Repeated load switching",
              "CVCLOSEDSETPOINT":"CV closed loop / Setpoint under load",
              "CVPASSIVELOAD":"CV J2 open / Passive load sweep",
              "CVPASSIVETRANSIENT":"CV J2 open / Passive repeated switching"}


def stored_number(settings,key,default,cast):
    try:
        return cast(settings.value(key,default))
    except (TypeError,ValueError,OverflowError):
        return default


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
        if bool(row.get('observer')) != isinstance(self.history,ObserverHistory):
            self.history=ObserverHistory() if row.get('observer') else History()
        if row.get('observer'): self.history.record(row,now)
        else: self.history.accept(row)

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
        if (now-self.last_ping>=0.30 and ((self.state.row or {}).get('load_pwm') or (self.state.row or {}).get('remote_capable') or (self.state.row or {}).get('adc_diagnostic') or (self.state.row or {}).get('cv_adc_capable'))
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
    if label.text()!=str(text):
        label.setText(str(text))
    style="color:"+COLORS[color]
    if label.styleSheet()!=style:
        label.setStyleSheet(style)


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


class ObserverHistory(History):
    """Compute each point once; mirrored ring keeps wrapped slices contiguous."""
    def __init__(self):
        super().__init__()
        self.capacity=self.points.maxlen*2
        self.data=np.empty((13,2*self.capacity))
        self.end=self.count=0

    def append_column(self,column):
        i=self.end
        self.data[:,i]=self.data[:,i+self.capacity]=column
        self.end=(i+1)%self.capacity
        self.count=min(self.count+1,self.capacity)

    def record(self,r,now):
        import math
        if self.origin is None: self.origin=now
        t=now-self.origin
        gap=self.previous is None or (r['seq']-self.previous)%65536!=1 or now-self.last>=2
        p,a,g,c,d=[r[k+'_mv']/1000 for k in ('psu','acs','gate','cmd','adj')]
        if r.get("retained_adc_mode"):
            g=c=d=math.nan  # legacy ADC slots removed; never plot zeros as measurements
        raw=(p,a,g)
        if gap:
            self.append_column((t,)+(math.nan,)*12)
            self.ema=raw
        else:
            alpha=-math.expm1(-(now-self.last)/0.4)
            self.ema=tuple(b+alpha*(v-b) for b,v in zip(self.ema,raw))
        self.append_column((t,p,math.nan,math.nan,math.nan,a,g,c,*self.ema,d,math.nan if r.get("retained_adc_mode") else r['adj_mv']-r['cmd_mv']))
        self.previous=r['seq']
        self.last=now
        while self.count and self.data[0,self.capacity+self.end-self.count]<t-300:
            self.count-=1

    def arrays(self):
        end=self.capacity+self.end
        # Qt may retain arrays while paused; detach the snapshot from the ring.
        snapshot=self.data[:,end-self.count:end].copy()
        return snapshot[0],snapshot[1:]


class Dashboard(QtWidgets.QWidget):
    def open_diagnostic_scope(self):
        from independent_scope import Scope
        if self.diagnostic_scope is None:
            self.diagnostic_scope=Scope()
        self.diagnostic_scope.show()
        self.diagnostic_scope.raise_()

    def __init__(self,args,state,path,settings=None):
        super().__init__()
        self.settings=settings if settings is not None else QtCore.QSettings("Charge-05","Monitor")
        self.args,self.state,self.path=args,state,path
        self.last_plot=None
        self.last_event=0
        self.pending_voltage_until=0.0
        self.pending_load_until=0.0
        self.archive_job=None
        self.auto_run=None
        self.archive_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='report-zip')
        self.setWindowTitle("Charge-05 · S72 monitor")
        self.resize(1320,740)
        self.setMinimumSize(940,560)
        self.theme={key:default for key,default in THEME_DEFAULTS.items()}
        for key,default in THEME_DEFAULTS.items():
            color=QtGui.QColor(str(self.settings.value("theme/"+key,default)))
            if color.isValid():
                self.theme[key]=color.name()
        outer=QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8,8,8,8)
        outer.setSpacing(5)
        self.menu_bar=QtWidgets.QMenuBar(self)
        # KDE/global-menu platforms can export and hide a native menu bar.
        # All actions must remain reachable inside this standalone QWidget.
        self.menu_bar.setNativeMenuBar(False)
        self.menu_bar.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                                    QtWidgets.QSizePolicy.Policy.Fixed)
        outer.addWidget(self.menu_bar)
        self.session_menu=self.menu_bar.addMenu("Session")
        self.tests_menu=self.menu_bar.addMenu("Tests")
        self.settings_menu=self.menu_bar.addMenu("Settings")
        self.diagnostic_scope=None
        self.diagnostic_action=self.settings_menu.addAction("Diagnostic scope")
        self.diagnostic_action.triggered.connect(self.open_diagnostic_scope)
        for menu in (self.session_menu,self.tests_menu,self.settings_menu):
            menu.setToolTipsVisible(True)
        self.graph_box=QtWidgets.QGroupBox("Graphs")
        bar=QtWidgets.QHBoxLayout(self.graph_box)
        bar.setContentsMargins(6,8,6,6)
        bar.setSpacing(5)
        self.status=QtWidgets.QLabel("DISCONNECTED")
        self.status.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Preferred)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.pause=QtWidgets.QCheckBox("Pause")
        self.pause.setToolTip("Pause display; recording continues")
        self.snapshots=QtWidgets.QCheckBox("1s snapshots")
        self.snapshots.setChecked(self.settings.value("display/snapshots",args.snapshots,type=bool))
        self.set_snapshots(self.snapshots.isChecked())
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
        self.captions={}
        def group(title,fields,columns=1,big=False):
            box=QtWidgets.QGroupBox(title)
            grid=QtWidgets.QGridLayout(box)
            grid.setContentsMargins(8,10,8,5)
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(2)
            for i,(key,name) in enumerate(fields):
                rr,cc=divmod(i,columns)
                label=QtWidgets.QLabel(name)
                label.setProperty("muted",True)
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
                self.captions[key]=label
            side.addWidget(box)
        group("CURRENT VALUES",[("out","OUT"),("target","TARGET"),("current","CURRENT / SHORT"),("current_mean","CURRENT AVG / 10ms"),("power","POWER")],2,True)
        group("REGULATION",[("error","ERROR"),("pwm","PWM"),("mode","MODE"),("fault","FAULT"),("hold","TO HOLD / REHOLD")])
        group("CONTROL VALUES",[("gate","TEMP / VGS"),("acs","ACS_SUM / ADJ"),("adc","ADC / INTREF"),("vdd","VDD / CAL"),("effective","EFFECTIVE PWM"),("counters","SEQ / LOOP"),("flags","SETTLED / FLAGS"),("cv_vset","CV V_SET"),("cv_neg","CV_NEG (U1 pin 2)"),("cv_pos","CV_POS estimate (U1 pin 3)"),("cv_diff","CV_POS − CV_NEG"),("cv_cmd","CV_CMD (U1 pin 1)"),("cc_target","CC TARGET (unqualified)"),("cc_pwm","CC PWM (unqualified)")])
        group("ROLLING 5s",[("range_out","OUT"),("range_gate","TEMP / VGS"),("range_current","I / ADJ")])
        side.addStretch(1)
        scroll=QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(left)
        scroll.setMinimumWidth(315)
        top.addWidget(scroll)
        self.plot_widget,self.axis,self.traces=create_plots(pg,QtCore)
        top.addWidget(self.plot_widget)
        top.setStretchFactor(0,0)
        top.setStretchFactor(1,1)
        top.setSizes([340,980])
        journal=QtWidgets.QWidget()
        jlayout=QtWidgets.QVBoxLayout(journal)
        jlayout.setContentsMargins(0,0,0,0)
        jbar=QtWidgets.QHBoxLayout()
        jbar.addWidget(QtWidgets.QLabel("EVENT LOG"),1)
        self.jfollow=QtWidgets.QCheckBox("Follow log")
        self.jfollow.setChecked(self.settings.value("display/follow_log",True,type=bool))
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
        self.toolbar=QtWidgets.QWidget()
        # The toolbar may wrap on a narrow window, rather than impose its
        # single-row minimum width on the whole dashboard.
        self.toolbar.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                                   QtWidgets.QSizePolicy.Policy.Preferred)
        self.toolbar_layout=QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight,self.toolbar)
        self.toolbar_layout.setContentsMargins(0,0,0,0)
        self.toolbar_layout.setSpacing(6)
        self.manual_controls=QtWidgets.QWidget()
        controls=QtWidgets.QHBoxLayout(self.manual_controls)
        controls.setContentsMargins(0,0,0,0)
        controls.setSpacing(6)
        self.voltage_box=voltage_box=QtWidgets.QGroupBox("Voltage")
        control=QtWidgets.QHBoxLayout(voltage_box)
        control.setContentsMargins(6,8,6,6)
        control.setSpacing(5)
        self.setpoint=QtWidgets.QDoubleSpinBox()
        self.setpoint.setDecimals(2)
        self.setpoint.setRange(10.0,14.5)
        self.setpoint.setSingleStep(0.1)
        self.setpoint.setSuffix(' V')
        self.setpoint.setValue(stored_number(self.settings,"control/voltage",10.0,float))
        self.setpoint.setToolTip("Supervised bench only; confirm load rating. Above 13.5 V unloaded only.")
        control.addWidget(self.setpoint)
        self.set_button=QtWidgets.QPushButton('Set voltage')
        self.stop_button=QtWidgets.QPushButton('Stop')
        self.stop_button.setToolTip("Stop regulation (also stops fixture loads); PSU remains energized")
        control.addWidget(self.set_button)
        control.addWidget(self.stop_button)
        controls.addWidget(voltage_box)
        self.load_box=load_box=QtWidgets.QGroupBox("Load")
        fixture_bar=QtWidgets.QHBoxLayout(load_box)
        fixture_bar.setContentsMargins(6,8,6,6)
        fixture_bar.setSpacing(5)
        self.fixture_seconds=QtWidgets.QSpinBox()
        self.fixture_seconds.setRange(0,86400)
        self.fixture_seconds.setValue(stored_number(self.settings,"control/seconds",0,int))
        self.fixture_seconds.setSuffix(" s")
        self.fixture_seconds.setToolTip("0 = until OFF, while connected and guarded; ADC diagnostic requires 1–10 s")
        self.fixture_duty=QtWidgets.QSpinBox()
        self.fixture_duty.setRange(0,100)
        self.fixture_duty.setSingleStep(10)
        self.fixture_duty.setSuffix("%")
        duty=stored_number(self.settings,"control/single_load_duty",0,int)
        self.fixture_duty.setValue(duty if 0<=duty<=100 and duty%10==0 else 0)
        self.fixture_duty.setToolTip("Single load: 0–100% in steps of 10%; 0 is OFF")
        fixture_bar.addWidget(QtWidgets.QLabel("Duty"))
        fixture_bar.addWidget(self.fixture_duty)
        self.fixture_start=QtWidgets.QPushButton("Start")
        self.fixture_off=QtWidgets.QPushButton("Stop")
        self.fixture_off.setToolTip("Request fixture OFF; not a physical disconnect")
        fixture_bar.addWidget(self.fixture_start)
        fixture_bar.addWidget(self.fixture_off)
        self.time_label=QtWidgets.QLabel("Time")
        fixture_bar.addWidget(self.time_label)
        fixture_bar.addWidget(self.fixture_seconds)
        controls.addWidget(load_box)
        for widget in (voltage_box,load_box,self.manual_controls,self.graph_box,
                       self.setpoint,self.fixture_duty,self.fixture_seconds,
                       self.window,self.time_label):
            widget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed,
                                 QtWidgets.QSizePolicy.Policy.Fixed)
        self.window.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.toolbar_layout.addWidget(self.manual_controls,0,QtCore.Qt.AlignmentFlag.AlignLeft)
        self.toolbar_layout.addWidget(self.graph_box,0,QtCore.Qt.AlignmentFlag.AlignRight)
        outer.insertWidget(1,self.toolbar)
        style=self.style()
        for button,icon in ((self.set_button,QtWidgets.QStyle.StandardPixmap.SP_MediaPlay),
                            (self.fixture_start,QtWidgets.QStyle.StandardPixmap.SP_MediaPlay),
                            (self.stop_button,QtWidgets.QStyle.StandardPixmap.SP_MediaStop),
                            (self.fixture_off,QtWidgets.QStyle.StandardPixmap.SP_MediaStop)):
            button.setIcon(style.standardIcon(icon))
            button.setEnabled(False)
        for button in (self.stop_button,self.fixture_off):
            button.setProperty("stop",True)
        for attr,kind in (("auto_button","AUTO"),("load_button","LOAD"),("profile_button","PROFILE"),
                          ("fixture_profile","PROFILE GPIO"),("pwm_test","PWMTEST"),("feedback_test","FEEDBACKTEST"),
                          ("virtual_test","VBATTEST")):
            action=self.tests_menu.addAction(TEST_NAMES[kind])
            action.setEnabled(False)
            setattr(self,attr,action)
        self.adc_action=self.tests_menu.addAction(TEST_NAMES['CVADCTEST'])
        self.adc_action.setEnabled(False)
        self.adc_action.setToolTip('Requires fresh CV ADC firmware and 12 V equivalent, loads OFF')
        self.cv_action=self.tests_menu.addAction('CV J2 open / ADC + polarity')
        self.cv_action.setEnabled(False)
        self.cv_closed_no_load_action=self.tests_menu.addAction(TEST_NAMES['CVCLOSEDNOLOAD'])
        self.cv_closed_load_action=self.tests_menu.addAction(TEST_NAMES['CVCLOSEDLOAD'])
        self.cv_closed_transient_action=self.tests_menu.addAction(TEST_NAMES['CVCLOSEDTRANSIENT'])
        self.cv_closed_setpoint_action=self.tests_menu.addAction(TEST_NAMES['CVCLOSEDSETPOINT'])
        self.cv_passive_load_action=self.tests_menu.addAction(TEST_NAMES['CVPASSIVELOAD'])
        self.cv_passive_transient_action=self.tests_menu.addAction(TEST_NAMES['CVPASSIVETRANSIENT'])
        for item in (self.cv_closed_no_load_action,self.cv_closed_load_action,
                     self.cv_closed_transient_action,self.cv_closed_setpoint_action,
                     self.cv_passive_load_action,self.cv_passive_transient_action):
            item.setEnabled(False)
            item.setToolTip('Requires CV-A2 firmware, matching Axon bridge and fresh telemetry')
        self.cv_pending=False
        self.cv_kind=None
        self.tests_menu.addSeparator()
        self.test_stop=self.tests_menu.addAction("Stop running test")
        self.test_stop.setEnabled(False)
        self.test_stop.setIcon(style.standardIcon(QtWidgets.QStyle.StandardPixmap.SP_MediaStop))
        self.feedback_test.setToolTip("Requires updated axon, passive 8.6–9.0 V, 500 Hz, valid mean128 and both channels OFF")
        self.settings_menu.addAction("Preferences…",self.show_preferences)
        self.tests_menu.setEnabled(True)
        self.zero_current=self.settings_menu.addAction("Zero current display…")
        self.zero_current.setEnabled(False)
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
        footer.setSpacing(8)
        self.target_status=QtWidgets.QLabel("TARGET —")
        self.load_status=QtWidgets.QLabel("LOAD —")
        for label in (self.target_status,self.load_status):
            label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            footer.addWidget(label)
        footer.addWidget(self.status,2)
        self.session=QtWidgets.QLabel()
        self.session.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.session.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Preferred)
        self.session.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.session,1)
        self.new_session_button=self.session_menu.addAction("New Session")
        self.new_session_button.setToolTip("Finish reports and clear history; MCU unchanged")
        self.folder=self.session_menu.addAction("Open session folder",self.open_folder)
        self.folder.setEnabled(path is not None)
        self.archive=self.session_menu.addAction("Export ZIP",self.save_archive)
        self.archive.setEnabled(path is not None)
        outer.addLayout(footer)
        self.apply_theme()
        self.smooth.toggled.connect(lambda _:self.invalidate_plot())
        self.follow.toggled.connect(lambda _:self.invalidate_plot())
        self.window.currentIndexChanged.connect(lambda _:self.invalidate_plot())
        self.shortcuts=[]
        for key,action in (("P",self.pause.toggle),("S",self.snapshots.toggle),("Q",self.close)):
            shortcut=QtGui.QShortcut(QtGui.QKeySequence(key),self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)
        self.restore_layout()
        self.reflow_toolbar()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"toolbar_layout"):
            self.reflow_toolbar()

    def reflow_toolbar(self):
        needed=(self.manual_controls.sizeHint().width()+self.graph_box.sizeHint().width()
                +self.toolbar_layout.spacing())
        direction=(QtWidgets.QBoxLayout.Direction.LeftToRight if self.width()-16>=needed
                   else QtWidgets.QBoxLayout.Direction.TopToBottom)
        if self.toolbar_layout.direction()!=direction:
            self.toolbar_layout.setDirection(direction)
            self.toolbar.updateGeometry()

    def fit_numeric_fields(self):
        # Reserve width for the largest allowed value (including suffix and
        # explicit arrow column), not a fraction of the entire window.
        for field,maximum in ((self.setpoint,"14.5 V"),(self.fixture_duty,"100%"),
                              (self.fixture_seconds,"86400 s")):
            width=max(field.sizeHint().width(),field.fontMetrics().horizontalAdvance(maximum)+36)
            field.setFixedWidth(width)
        self.reflow_toolbar()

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
        self.save_preferences()
        super().closeEvent(event)

    def save_preferences(self):
        self.settings.setValue("control/voltage",self.setpoint.value())
        self.settings.setValue("control/seconds",self.fixture_seconds.value())
        self.settings.setValue("display/snapshots",self.snapshots.isChecked())
        self.settings.setValue("display/follow_log",self.jfollow.isChecked())
        if self.fixture_duty.value()%10==0:
            self.settings.setValue("control/single_load_duty",self.fixture_duty.value())
        for key,color in self.theme.items():
            self.settings.setValue("theme/"+key,color)
        self.settings.sync()

    def apply_theme(self):
        t=self.theme
        COLORS.update(text=t["text"],dim=t["muted"],target=t["accent"],event=t["accent"])
        css="""
            QWidget { background:@background; color:@text; font-size:12px; }
            QLabel[muted="true"] { color:@muted; }
            QGroupBox { border:1px solid @border; border-radius:5px; margin-top:10px; padding-top:4px; }
            QGroupBox::title { subcontrol-origin:margin; left:8px; padding:0 4px; color:@accent; font-weight:bold; }
            QPlainTextEdit { background:@plot_background; border:1px solid @border; font-family:monospace; }
            QPushButton,QComboBox,QSpinBox,QDoubleSpinBox { background:@panel; border:1px solid @border; border-radius:4px; padding:4px 7px; }
            QPushButton:hover:enabled { border-color:@accent; }
            QPushButton:disabled { color:@muted; border-color:@border; }
            QPushButton[stop="true"]:enabled { background:#713941; color:#fff0f0; border-color:#9c505a; font-weight:bold; }
            QPushButton[stop="true"]:hover:enabled { background:#89464f; }
            QMenuBar { background:@background; color:@text; }
            QMenuBar::item { background:transparent; color:@text; padding:3px 9px; }
            QMenuBar::item:selected,QMenu::item:selected { background:@panel; color:@accent; }
            QMenu { background:@panel; color:@text; border:1px solid @border; }
            QMenu::item { padding:5px 20px; }
            QMenu::item:disabled { color:@muted; }
            QSpinBox,QDoubleSpinBox { padding-right:19px; }
            QSpinBox::up-button,QDoubleSpinBox::up-button {
                subcontrol-origin:border; subcontrol-position:top right;
                width:16px; border-left:1px solid @border; background:@panel;
            }
            QSpinBox::down-button,QDoubleSpinBox::down-button {
                subcontrol-origin:border; subcontrol-position:bottom right;
                width:16px; border-left:1px solid @border; background:@panel;
            }
            QSpinBox::up-button:hover,QDoubleSpinBox::up-button:hover,
            QSpinBox::down-button:hover,QDoubleSpinBox::down-button:hover { background:@border; }
            QSpinBox::up-arrow,QDoubleSpinBox::up-arrow { image:url("@arrow_up"); width:10px; height:7px; }
            QSpinBox::down-arrow,QDoubleSpinBox::down-arrow { image:url("@arrow_down"); width:10px; height:7px; }
            QComboBox { padding-right:20px; }
            QComboBox::drop-down { subcontrol-origin:border; subcontrol-position:top right;
                width:17px; border-left:1px solid @border; }
            QComboBox::down-arrow { image:url("@arrow_down"); width:10px; height:7px; }
            QScrollBar:vertical { background:@background; width:11px; margin:0; }
            QScrollBar:horizontal { background:@background; height:11px; margin:0; }
            QScrollBar::handle:vertical { background:#626974; border-radius:4px; min-height:24px; }
            QScrollBar::handle:horizontal { background:#626974; border-radius:4px; min-width:24px; }
            QScrollBar::handle:hover { background:#818995; }
            QScrollBar::add-line,QScrollBar::sub-line { width:0; height:0; }
            QScrollBar::add-page,QScrollBar::sub-page { background:transparent; }
            QSplitter::handle { background:@border; }
            QCheckBox { spacing:4px; }
        """
        for key in sorted(t,key=len,reverse=True):
            css=css.replace("@"+key,t[key])
        icons=Path(__file__).resolve().parent/"icons"
        css=css.replace("@arrow_up",(icons/"chevron-up.svg").as_posix())
        css=css.replace("@arrow_down",(icons/"chevron-down.svg").as_posix())
        self.setStyleSheet(css)
        self.menu_bar.ensurePolished()
        self.menu_bar.setMinimumHeight(max(24,self.menu_bar.sizeHint().height()))
        self.fit_numeric_fields()
        self.plot_widget.setBackground(t["plot_background"])
        for row_index in range(3):
            for col_index in range(2):
                plot=self.plot_widget.ci.getItem(row_index,col_index)
                if plot is None:
                    continue
                for axis in ("left","bottom"):
                    plot.getAxis(axis).setPen(t["plot_text"])
                    plot.getAxis(axis).setTextPen(t["plot_text"])
                plot.setTitle(plot.titleLabel.text,color=t["plot_text"])
                if plot.legend is not None:
                    plot.legend.setLabelTextColor(t["plot_text"])
        self.load_prompt.setStyleSheet("color:"+COLORS["warn"]+"; font-weight:bold;")
        self.invalidate_plot()

    def show_preferences(self):
        dialog=QtWidgets.QDialog(self)
        dialog.setWindowTitle("Preferences")
        layout=QtWidgets.QFormLayout(dialog)
        colors=dict(self.theme)
        swatches={}
        def update_swatch(key):
            swatches[key].setText(colors[key])
            swatches[key].setStyleSheet("border-left:18px solid "+colors[key]+";")
        def choose(key):
            color=QtWidgets.QColorDialog.getColor(QtGui.QColor(colors[key]),dialog,key.replace("_"," ").title())
            if color.isValid():
                colors[key]=color.name()
                update_swatch(key)
        for key in THEME_DEFAULTS:
            button=QtWidgets.QPushButton()
            swatches[key]=button
            button.clicked.connect(lambda checked=False,k=key:choose(k))
            update_swatch(key)
            layout.addRow(key.replace("_"," ").title(),button)
        snapshots=QtWidgets.QCheckBox("Write 1 s event snapshots")
        snapshots.setChecked(self.snapshots.isChecked())
        follow_log=QtWidgets.QCheckBox("Follow event log")
        follow_log.setChecked(self.jfollow.isChecked())
        layout.addRow(snapshots)
        layout.addRow(follow_log)
        reset=QtWidgets.QPushButton("Restore default colors")
        def restore():
            colors.update(THEME_DEFAULTS)
            for key in colors:
                update_swatch(key)
        reset.clicked.connect(restore)
        layout.addRow(reset)
        buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec()==QtWidgets.QDialog.DialogCode.Accepted:
            self.theme=colors
            self.snapshots.setChecked(snapshots.isChecked())
            self.jfollow.setChecked(follow_log.isChecked())
            self.apply_theme()
            self.save_preferences()

    def reset_zoom(self):
        self.follow.setChecked(True)
        self.smooth.setChecked(True)
        self.window.setCurrentIndex(self.window.findData(30))
        reset_plot_view(self.axis,self.traces)
        if getattr(self,'observer_layout',False): self.traces[6].getViewBox().enableAutoRange(axis='y')
        self.invalidate_plot()

    def open_folder(self):
        if self.path is not None:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(self.path.parent.resolve())))

    def confirm_test(self,kind,value):
        dialog=QtWidgets.QDialog(self)
        dialog.setWindowTitle(TEST_NAMES[kind])
        layout=QtWidgets.QFormLayout(dialog)
        descriptions={
            "AUTO":f"Voltage sweep up to {value/1000:.1f} V; checks regulation and HOLD. Above 13.5 V unloaded only.",
            "LOAD":"Three attach/detach cycles per voltage; two-strip test includes a final 20-minute thermal dwell. Use only the qualified heating strips, no LED strip. Above 13.8 V experimental.",
            "PROFILE":"Both strips stay wired, initially electrically OFF. Use independent switching as prompted. At 10 V switch one strip on, then the second; never add a second at 14.2 V. Shed one in BULK; remove last after minimum absorption to test tail.",
            "PROFILE GPIO":"Automatic scripted charge-profile regression, not an independent battery emulator. Both loads initially electrically OFF; A then A+B at 10 V, switch B OFF and qualify A before ramp, then A OFF for tail.",
            "PWMTEST":"Passive 500 Hz A/B acquisition sweep; one fused strip at a time, both 10k G–S, check sensor wiring. OFF between steps; low duty and repeated 50/100% references. About 4.6 minutes.",
            "FEEDBACKTEST":"Check closed-loop current regulation on channel A: automatic OFF baseline, 500 → 1000 → 500 mA, then OFF. About 20–60 s (up to 100 s). Both cables remain wired; B stays OFF. Passive 8.6–9.0 V, 500 Hz, valid mean128. No ARM/SET. Duty ≤50%, diagnostic current ceiling 4 A, corresponding power 36 W; software guards are not independent current limiting. Watch the fixture, verify current with an independent meter if available, and use the physical cutoff on abnormal behavior. Report ZIP is automatic.",
            "VBATTEST":"Charge-only virtual battery on the single PA5 load at 500 Hz. Start with no current through the sensor. This test runs Bulk and Absorption at up to 14.2 V, then verifies 13.6 V Float and passive OFF. Allow up to 6 min 15 s. Supply a measured full-on mean at 14.2 V and an independently qualified peak-current bound through 14.5 V, including cold load and transients. Do not infer peak from duty or from the monitor's sampled peak. ZIP is automatic."
        }
        description=QtWidgets.QLabel(descriptions[kind]+"\n\nSupervised bench only: no real battery/inverter. Confirm fuses, ratings, independent current/power limits (at most 10 A / 105 W, lower local limits where applicable), cooling and physical cutoff. STOP does not disconnect PSU power.")
        description.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        description.setWordWrap(True)
        description.setMaximumWidth(520)
        layout.addRow(description)
        if kind=="LOAD":
            strips=QtWidgets.QComboBox()
            strips.addItems(["1 heating strip","2 heating strips in parallel"])
            ceiling=QtWidgets.QComboBox()
            ceiling.addItems(["12.0 V","13.0 V","13.5 V","14.2 V"])
            ceiling.setCurrentIndex(3)
            layout.addRow("Load",strips)
            layout.addRow("Maximum voltage",ceiling)
        if kind=="VBATTEST":
            full_on,peak=QtWidgets.QSpinBox(),QtWidgets.QSpinBox()
            for field in (full_on,peak):
                field.setRange(0,105_000_000//14500)
                field.setSpecialValueText("Not measured")
                field.setSuffix(" mA")
            layout.addRow("Measured full-on mean",full_on)
            layout.addRow("Qualified peak bound",peak)
        keep=QtWidgets.QCheckBox("Keep current session")
        keep.setChecked(False)
        keep.setToolTip("Unchecked: create new recording. ZIP exported automatically after test.")
        layout.addRow(keep)
        buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("Start test")
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setAutoDefault(False)
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        if kind=="VBATTEST":
            start=buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
            def validate_envelope():
                start.setEnabled(0 < full_on.value() <= peak.value())
            full_on.valueChanged.connect(validate_envelope)
            peak.valueChanged.connect(validate_envelope)
            validate_envelope()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec()!=QtWidgets.QDialog.DialogCode.Accepted:
            return None
        text=(f"LOAD {(12000,13000,13500,14200)[ceiling.currentIndex()]} {strips.currentIndex()+1}" if kind=="LOAD"
              else f"VBATTEST {full_on.value()} {peak.value()}" if kind=="VBATTEST"
              else f"AUTO {value}" if kind=="AUTO" else kind)
        return text,keep.isChecked()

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
        virtual=run['command'].startswith('VBATTEST ')
        expired=((run['command']=='FEEDBACKTEST' and now-run['start']>=105)
                 or (virtual and now-run['start']>=380))
        if run['terminal'] is None and (expired or s.health(now)!='LIVE' or
                (not run['seen'] and now-run['start']>=4)):
            # A newly rotated session initially has no sample. Allow the
            # normal start acknowledgement interval before declaring loss.
            if not run['seen'] and now-run['start']<4:
                return
            rejected=(r.get('remote_note') or '') if virtual and not run['seen'] else ''
            reason=('Test timeout' if expired else 'Connection/telemetry lost' if run['seen']
                    else rejected if rejected.startswith('Virtual battery rejected:') else 'No TEST_START acknowledgement')
            s.tests.finish(reason)
            s.remember_test_result('INTERRUPTED',reason,s.row)
            run['terminal']=now
            run['result']=s.test_result
        if run['terminal'] is None:
            return
        # Include final idle/OFF evidence when available. Bound the wait on
        # a fault or disconnected device; do not claim a confirmed stop.
        fixture_test=virtual or run['command'] in ('PWMTEST','PROFILE GPIO','FEEDBACKTEST')
        safe=(s.health(now)=='LIVE' and not r.get('boot') and r.get('fault')=='NONE'
              and not r.get('target_mv') and not r.get('pwm_counts')
              and not r.get('remote_armed')
              and (r.get('fixture_mask')==0 if fixture_test else r.get('fixture_mask') in (0,None))
              and r.get('test_state')!='RUNNING'
              and r.get('remote_host') not in ('ARMING','ACTIVE','STOPPING'))
        result=run['result'] or s.test_result or ('INTERRUPTED','No terminal result','')
        if virtual:
            safe = bool(safe and r.get('fixture_duty')==0 and r.get('mode')=='IDLE')
            if result[0]=='DONE' and not (safe and r.get('virtual_off_observed') is True
                    and r.get('virtual_charge_reason')=='ABS_TAIL'):
                result=('FAILED','Virtual battery terminal ABS_TAIL/OFF evidence missing','')
                s.remember_test_result(*result[:2],s.row)
                run['result']=s.test_result
        if run['command']=='FEEDBACKTEST':
            safe=bool(safe and r.get('test_kind')=='feedback' and r.get('fixture_duty')==0
                      and r.get('remote_armed') is False and r.get('mode')=='IDLE'
                      and r.get('current_mean_valid') is True
                      and type(r.get('current_mean_ma')) is int and abs(r['current_mean_ma'])<=225)
            if result[0]=='DONE' and not safe:
                result=('FAILED','Feedback terminal OFF/current not confirmed; verify physical cutoff','')
                s.remember_test_result(*result[:2],s.row)
                run['result']=s.test_result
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
                                passive_off_confirmed=safe,
                                **(dict(virtual_off_observed=r.get('virtual_off_observed') is True,
                                        physical_off_verified=False) if virtual else {})),indent=2)+'\n')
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
        self.last_event=0
        self.last_plot=None
        self.pause.setChecked(False)
        self.follow.setChecked(True)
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

    def render_observer(self,s,r,health,live,paused):
        if not getattr(self,'observer_layout',False):
            self.observer_layout=True
            self.fixture_seconds.setRange(1,10)
            self.fixture_seconds.setValue(1)
            self.fixture_seconds.setToolTip('Observer: 1–10 s')
            self.fixture_duty.setValue(0)
            self.setWindowTitle('Charge-05 | ADJ Observer')
            for w in (self.setpoint,self.set_button,self.auto_button,self.load_button,self.zero_current):
                w.setEnabled(False)
            names=['V_PSU','V_CMD','V_ADJ','V_GATE','ACS712 OUT','ADJ − CMD','Source','Mode','Calibration','Acquisition','V_GATE','ACS712 OUT','V_ADJ','VDD assumed','V_CMD','Sequence','Gaps / invalid','V_PSU','V_GATE','ACS712 OUT']
            # Observer captions must follow their stable keys; CV diagnostics
            # inserted before ROLLING 5s must not shift positional mappings.
            legacy_keys=["out","target","current","current_mean","power","error","pwm","mode","fault","hold","gate","acs","adc","vdd","effective","counters","flags","range_out","range_gate","range_current"]
            for key,name in zip(legacy_keys,names):
                self.captions[key].setText(name)
            for key,name in (("cv_vset","CV V_SET"),("cv_neg","CV_NEG (U1 pin 2)"),
                             ("cv_pos","CV_POS estimate (U1 pin 3)"),
                             ("cv_diff","CV_POS − CV_NEG"),("cv_cmd","CV_CMD (U1 pin 1)")):
                self.captions[key].setText(name)
            titles=['Power supply','ACS712 output','Gate voltage','Command voltage','ADJ voltage','Tracking error']
            for i,title in enumerate(titles):
                plot=self.plot_widget.ci.getItem(i//2,i%2)
                plot.setTitle(title,color=self.theme['plot_text'])
                plot.setLabel('left',units='mV' if i==5 else 'V')
                plot.legend.clear()
                if i>=4: plot.setLabel('bottom','Elapsed receive time',units='s')
                for index,name in (((0,'PSU'),(7,'EMA')),((4,'ACS'),(8,'EMA')),((5,'GATE'),(9,'EMA')),((6,'CMD'),),((10,'ADJ'),),((11,'ADJ − CMD'),))[i]:
                    plot.legend.addItem(self.traces[index],name)
            self.traces[6].getViewBox().enableAutoRange(axis='y')
            self.last_plot=None
        if 'diag_errors' in r:
            self.setWindowTitle(f"Charge-05 | PSU {r['psu_min_mv']}…{r['psu_max_mv']} mV | pp {r['psu_pp_mv']} mV | Δ fast−slow {r['psu_delta_mv']:+d} mV | errors {r['diag_errors']} | gaps {r['diag_discontinuities']}")
        else:
            self.setWindowTitle('Charge-05 | ADJ Observer')
        active=r.get('load_pct',0)
        enabled=bool(live and not paused and r.get('load_ready') and not active and not self.cv_pending and r.get('test_state')!='RUNNING')
        self.fixture_start.setEnabled(enabled and self.fixture_duty.value() in range(10,101,10))
        self.fixture_off.setEnabled(bool(s.connected))
        self.fixture_seconds.setEnabled(not active)
        self.fixture_duty.setEnabled(not active)
        self.load_status.setText('Unknown' if not live else 'PWM disabled' if not r.get('load_pwm') else f'PWM {active}%' if active else 'OFF' if enabled else 'Locked')
        self.fixture_start.setToolTip('500 Hz · 10–100% · 1–10 s · live only')
        set_value(self.status,f'{health} | Observer | {s.rate():.1f} fps'+(' | PAUSED' if paused else ''),'ok' if live else 'warn')
        self.session.setText((self.path.parent.name if self.path else 'Recording disabled')+f' | Frames {s.total} | gaps {s.gaps} | invalid {s.invalid}')
        cv=r.get('cv_isolated')
        self.cv_mode=bool(cv)
        busy=self.cv_pending or r.get('test_state')=='RUNNING' or r.get('cv_check',{}).get('status')=='running'
        available=bool(cv and live and not paused and 'echo_mv' in r and self.path and not busy and not self.archive_job and not r.get('load_pct'))
        self.cv_action.setEnabled(available)
        self.adc_action.setEnabled(available and r.get('cv_adc_capable') is True and r.get('echo_mv')==12000)
        self.cv_closed_no_load_action.setEnabled(bool(available and r.get('cv_closed_capable')))
        self.cv_closed_load_action.setEnabled(bool(available and r.get('cv_closed_load_capable')))
        self.cv_closed_transient_action.setEnabled(bool(available and r.get('cv_closed_load_capable')))
        self.cv_closed_setpoint_action.setEnabled(bool(available and r.get('cv_closed_load_capable')))
        self.cv_passive_load_action.setEnabled(bool(available and r.get('cv_closed_load_capable')))
        self.cv_passive_transient_action.setEnabled(bool(available and r.get('cv_closed_load_capable')))
        self.cv_closed_no_load_action.setToolTip(
            'Requires matching CV firmware, Axon bridge and fresh telemetry'
            if not r.get('cv_closed_capable') else 'Record closed-loop setpoint response, J2 CLOSED')
        self.cv_closed_load_action.setToolTip(
            'Requires fresh CV telemetry and a working single 500 Hz load fixture'
            if not r.get('cv_closed_load_capable') else 'Record 0/20/50/75/100/0% load steps; physical cutoff required')
        self.test_stop.setEnabled(self.cv_pending)
        # Once connected tests are armed on Axon, ad-hoc manual changes are disabled.
        closed_authorized=bool(r.get('test_state')=='RUNNING' and
                               r.get('test_kind') in ('cv_closed_no_load','cv_closed_load','cv_closed_transient','cv_closed_loaded_setpoint',
                                                      'cv_passive_load','cv_passive_transient'))
        self.set_button.setEnabled(bool(cv and live and not busy and not paused and not closed_authorized))
        self.setpoint.setEnabled(bool(cv and live and not busy and not closed_authorized))
        if paused: return
        p,c,d,g,a=[f"{r[k+'_mv']/1000:.3f} V" for k in ('psu','cmd','adj','gate','acs')]
        retained=bool(r.get('retained_adc_mode'))
        if retained: c=d=g='— (ADC removed)'
        if cv and not getattr(self, "cv_setpoint_configured", False):
            self.cv_setpoint_configured=True
            self.setpoint.setRange(0,65.53)
            self.setpoint.setSingleStep(.1)
            self.setpoint.setToolTip('Isolated RC equivalent; PWM saturates at VDD × 183/55')
            self.captions["vdd"].setText('VDD estimated')
        self.setWindowTitle("Charge-05 · S72 monitor")
        # Status strip is the live source of target/load state, not the title.
        self.target_status.setText(
            f"TARGET  {r['echo_mv']/1000:.3f} V" if live and 'echo_mv' in r
            else "TARGET  —")
        load_pct=r.get('load_pct')
        self.load_status.setText(
            f"LOAD  {load_pct}%" if live and isinstance(load_pct,(int,float))
            else "LOAD  —")

        supply=r.get("vdd_mv") if cv else r.get("vdd_assumed_mv")
        # Nominal ratiometric ACS712-20A estimate, not calibrated current.
        amps=(r["acs_mv"]/supply-.5)*50 if isinstance(supply,(int,float)) and supply>0 else None
        acs_display=a+(chr(10)+f"{amps:+.2f} A (est.)" if amps is not None else chr(10)+"— A")
        values=[p,c,d,g,acs_display,'— (ADC removed)' if retained else f"{r['adj_mv']-r['cmd_mv']:+d} mV",'ATtiny404','CV J2 open / passive' if r.get('test_kind') in ('cv_passive_load','cv_passive_transient') else 'CV closed J2' if cv and (r.get('cv_closed_capable') or r.get('test_kind') in ('cv_closed_no_load','cv_closed_load')) else 'CV J2 open' if cv else 'Passive',f"PWM {r['pwm_counts']}" if cv else 'Nominal',f"REF {r['ref_adc']}" if cv else 'ADC',g,a,d,f"{(r['vdd_mv'] if r.get('cv_isolated') else r['vdd_assumed_mv'])/1000:.3f} V",c,str(r['seq']),f"{s.gaps} / {s.invalid}"]
        for k in ('psu_mv','gate_mv','acs_mv'):
            lo,hi=s.bounds(k)
            values.append('--' if lo is None else f'{lo/1000:.3f} .. {hi/1000:.3f} V | PP {hi-lo} mV')
        # CV_POS is inferred from the nominal 10k/2.2k PSU divider;
        # it is not an independently sampled ADC channel.
        cv_pos=r['psu_mv']*2.2/12.2 if cv and isinstance(r.get('psu_mv'),(int,float)) else None
        neg=r.get('neg_mv') if cv and not retained else None
        def mv(value):
            return f"{value/1000:.3f} V" if isinstance(value,(int,float)) else "—"
        diagnostic={
            "cv_vset":mv(r.get('vset_mv') if cv else None),
            "cv_neg":mv(neg),
            "cv_pos":mv(cv_pos),
            "cv_diff":f"{cv_pos-neg:+.1f} mV (estimated)" if cv_pos is not None and isinstance(neg,(int,float)) else "—",
            "cv_cmd":mv(r.get('cmd_mv') if cv and not retained else None),
            "cc_target":f"{r['cc_target_ma']} mA (echo only)" if r.get("cccv_dual") is True else "—",
            "cc_pwm":f"{r['cc_pwm_counts']}/4096 (nominal)" if r.get("cccv_dual") is True else "—",
        }
        legacy_keys=["out","target","current","current_mean","power","error","pwm","mode","fault","hold","gate","acs","adc","vdd","effective","counters","flags","range_out","range_gate","range_current"]
        for key,value in zip(legacy_keys,values):
            set_value(self.values[key],value,'text' if live else 'dim')
        for key,value in diagnostic.items():
            set_value(self.values[key],value,'text' if live and (r.get('cccv_dual') is True if key.startswith('cc_') else cv) else 'dim')
        self.draw_history(s)

    def render(self):
        self.check_archive()
        s=self.state
        now=time.monotonic()
        s.prune(now)
        health=s.health(now)
        live=health=="LIVE"
        age=s.age(now)
        paused=self.pause.isChecked()
        r=s.row
        if r and r.get('observer'):
            self.render_observer(s,r,health,live,paused)
            return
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
        self.set_button.setEnabled(bool(can_set))
        self.setpoint.setEnabled(bool(can_set))
        self.auto_button.setEnabled(capable and idle and not active and not running and self.path is not None)
        load_ready=bool(capable and r.get('load_test_capable') and r.get('current_calibrated') and r.get('current_ma') is not None and idle and not active and not running and self.path is not None)
        self.load_button.setEnabled(load_ready)
        timer_text=profile_timer_text(r,live)
        self.profile_timer.setText(timer_text)
        self.profile_timer.setVisible(bool(timer_text))
        self.profile_timer.setStyleSheet('color:'+COLORS['target' if live else 'dim'])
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
        off_current=(r.get('current_mean_ma') if r.get('current_mean_valid') is True else None) if r and r.get('current_acquisition') else (r or {}).get('current_ma')
        single=bool(r and r.get('fixture_single'))
        load_target_limit=(r or {}).get('fixture_manual_target_max_mv') or 12000
        voltage_ok=bool(r and not diag and r['target_mv']<=load_target_limit
                        and r.get('out_mv') is not None
                        and 8000<=r['out_mv']<=(min(14699,load_target_limit+300) if manual_voltage else 10300))
        fixture_manual=bool(fixture_ok and (capable or diag_ready) and (idle and not active or manual_voltage)
                            and not profile_active and not running
                            and r.get('current_calibrated') and r.get('current_ma') is not None
                            and (r.get('fixture_manual') or mask==0 and off_current is not None and abs(off_current)<=300))
        pwm_ready=bool(fixture_ok and r.get('fixture_pwm'))
        duty=self.fixture_duty.value()
        duty_ok=single and pwm_ready and duty>0 and duty%10==0
        voltage_pending=now<self.pending_voltage_until
        load_pending=now<self.pending_load_until
        if r and (r.get('target_mv') or active):
            self.pending_voltage_until=0.0
        if mask:
            self.pending_load_until=0.0
        load_active=bool(mask or (r or {}).get('fixture_manual') or load_pending)
        test_active=bool(running or self.auto_run is not None)
        busy=self.auto_run is not None or self.archive_job is not None
        duration_ok=not diag or 1<=self.fixture_seconds.value()<=10
        self.fixture_start.setEnabled(bool(single and pwm_ready and duty%10==0 and fixture_manual and duty_ok and voltage_ok and duration_ok
                                           and not load_active and not busy and not voltage_pending))
        self.fixture_start.setToolTip("Start fused load" if duty_ok and voltage_ok else
                                      "Requires single-load axon backend, 10–100% duty and allowed voltage")
        for field in (self.fixture_seconds,self.fixture_duty):
            field.setEnabled(not busy and not running and not load_active)
        self.fixture_off.setEnabled(bool(s.connected and load_active))
        self.fixture_profile.setVisible(not single)
        self.pwm_test.setVisible(not single)
        self.feedback_test.setVisible(not single)
        self.fixture_profile.setEnabled(bool(not single and fixture_ok and load_ready and mask==0
                                             and r.get('profile_external') and r.get('charge_state')=='OFF'))
        self.pwm_test.setEnabled(bool(live and r and r.get('pwm_test_capable')
                                     and self.path is not None and not running))
        self.feedback_test.setEnabled(bool(live and r and r.get('feedback_test_capable') is True
                                           and self.path is not None and not running and idle and mask==0 and not active))
        self.virtual_test.setEnabled(bool(live and r and r.get('virtual_battery_capable') is True
                                           and self.path is not None and idle and mask==0 and not active))
        self.virtual_test.setToolTip('Waiting for fresh telemetry' if not live else
            (r or {}).get('virtual_battery_readiness') or ('Run supervised virtual charge' if self.virtual_test.isEnabled()
                else 'Requires an updated axon backend, passive IDLE and recording'))
        test_actions=(self.auto_button,self.load_button,self.profile_button,self.fixture_profile,self.pwm_test,
                      self.feedback_test,self.virtual_test)
        if load_active or voltage_pending or busy or running:
            for action in test_actions:
                action.setEnabled(False)
        if busy or running or voltage_pending:
            self.set_button.setEnabled(False)
        fixture_set_blocked = bool(mask and round(self.setpoint.value()*1000) >
                                   (load_target_limit if single or mask==3 else 14200))
        if fixture_set_blocked:
            self.set_button.setEnabled(False)
        self.stop_button.setEnabled(bool(s.connected and (voltage_pending or active or (r and (r.get('target_mv') or r.get('pwm_counts') or r.get('remote_armed'))))))
        self.test_stop.setEnabled(bool(s.connected and test_active))
        self.new_session_button.setEnabled(not busy and not running and not active and not load_active and not voltage_pending)
        self.archive.setEnabled(self.path is not None and not busy and not running and s.tests.raw is None)
        self.zero_current.setEnabled(bool(live and r and r.get('current_zero_ready') is True
                                          and not busy and not running and not load_active and not voltage_pending))
        reason=('Waiting for fresh compatible telemetry' if not capable else
                'Autotest running: STOP first' if running else
                'Waiting for ARM/STOP confirmation' if remote in ('ARMING','STOPPING') else
                'Local target active: STOP first' if not can_set else
                'Target exceeds connected fixture limit' if fixture_set_blocked else '')
        self.set_button.setToolTip(reason or 'Request selected voltage; supervise load, current and power')
        self.auto_button.setToolTip(reason or ('STOP first to start from IDLE' if not idle else 'Run recorded voltage sweep'))
        self.archive.setToolTip('Finish or STOP the autotest first' if running or s.tests.raw is not None else 'Create ZIP snapshot without stopping recording')
        note=(r or {}).get('remote_note') or ('Remote '+remote if capable else 'Read only / not ready')
        if diag:
            note=(f"ADC DIAG: mean {r['adc_diag_mean_ma']} mA" if r.get('adc_diag_valid') else "ADC DIAG: waiting for valid window")
        target=(r or {}).get('target_mv')
        target_text=(f"{target/1000:.1f} V" if target else "arming" if voltage_pending or remote=='ARMING' else "OFF")
        load_text=({0:'OFF',1:'A',2:'B',3:'ON' if single else 'A+B'}.get(mask,'unavailable')+
                   (f" · {r.get('fixture_duty')}%" if mask and r.get('fixture_duty') is not None else ''))
        if load_pending and not mask:
            load_text="starting…"
        if not live:
            target_text=load_text="UNKNOWN"
        for label,name,value,on in ((self.target_status,"TARGET",target_text,bool(target or voltage_pending or active)),
                                    (self.load_status,"LOAD",load_text,load_active)):
            label.setText(f"{name}  {value}")
            label.setStyleSheet("border:1px solid "+(COLORS["ok"] if live and on else self.theme["border"])+
                                "; border-radius:4px; padding:3px 6px; font-weight:bold; color:"+
                                (COLORS["ok"] if live and on else COLORS["warn"] if not live else COLORS["dim"]))
        mode=(r or {}).get('mode','—')
        fixture_note=(r or {}).get("fixture_note") or ""
        detail=fixture_note if load_active or fixture_note.startswith(("Rejected","GPIO failure")) else note
        if running and r.get('test_kind')=='virtual_battery':
            soc=r.get('feedback_soc')
            detail=note+(f' | virtual SOC {100*soc:.1f}%' if soc is not None else '')
        set_value(self.status,f"{health} | {mode} | {s.rate():.1f} fps"+(" | PAUSED" if paused else "")+
                  (f" | {detail}" if detail else ""), "warn" if paused or not live else "ok")
        self.status.setToolTip(f"{self.args.host}:{self.args.port} | age {age if age is not None else '--'} s\n{note}\n"+str((r or {}).get('fixture_note') or '')+("\n"+reason if reason else ""))
        self.target_status.setToolTip(note)
        self.load_status.setToolTip(str((r or {}).get('fixture_note') or 'No live fixture status'))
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
        report=s.tests.run_path
        self.session.setText((self.path.parent.name+(" | AUTO: "+report.name if report else "") if self.path else "Recording disabled")+f" | Frames {s.total} | gaps/resets {s.gaps} | invalid {s.invalid} | boots {s.resets}")
        self.session.setToolTip((str(self.path.parent.resolve())+"\n" if self.path else "")+self.session.text())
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
            self.values["current_mean"].setToolTip("128-sample 10 ms mean. Graphs, ranges and guards use raw samples. " + (r.get('current_zero_note') or 'No display zero applied.'))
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
        self.draw_history(s)

    def draw_history(self,s):
        marker=(s.total,s.history.last,self.follow.isChecked(),self.smooth.isChecked(),self.window.currentData())
        if self.isMinimized(): return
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



def run_gui(args,path,raw,hold_log=None):
    app=pg.mkQApp("Charge-05")
    pg.setConfigOptions(background="#15171b",foreground="#bfc5cf",antialias=False)
    state=LiveState(hold_log,path)
    state.show_samples=args.snapshots
    state.log("Connecting via existing SSH tunnel")
    window=Dashboard(args,state,path)
    receiver=Receiver(args,state,raw)
    actions={"AUTO":window.auto_button,"LOAD":window.load_button,"PROFILE":window.profile_button,
             "PROFILE GPIO":window.fixture_profile,"PWMTEST":window.pwm_test,"FEEDBACKTEST":window.feedback_test,
             "VBATTEST":window.virtual_test}
    def send(kind):
        cv_set=kind=='SET' and getattr(window,'cv_mode',False)
        if not cv_set and kind not in ('STOP','FIXTURE OFF','START','ZERO CURRENT'):
            return
        window.render()
        value=round(window.setpoint.value()*1000)
        auto=kind in actions
        keep=False
        if auto:
            if not actions[kind].isEnabled():
                return
            config=window.confirm_test(kind,value)
            if config is None:
                return
            text,keep=config
            window.render()
            if not actions[kind].isEnabled():
                QtWidgets.QMessageBox.warning(window,"Test not started","Controller conditions changed while confirming")
                return
        elif kind=='SET':
            if not window.set_button.isEnabled():
                return
            text=f'CV {value}' if cv_set else f'SET {value}'
        elif kind=='ZERO CURRENT':
            if not window.zero_current.isEnabled():
                return
            if QtWidgets.QMessageBox.question(window,'Zero current display',
                'Confirm that no current flows through the sensor: load is physically OFF and no battery or other load is connected. This adjusts only the displayed mean.',
                QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)!=QtWidgets.QMessageBox.StandardButton.Yes:
                return
            window.render()
            if not window.zero_current.isEnabled():
                return
            text=kind
        elif kind=='START':
            if not window.fixture_start.isEnabled():
                return
            if QtWidgets.QMessageBox.question(window,'Start load',
                f'Start the combined load at {window.fixture_duty.value()}% duty? '
                'Supervised fused heating load only, no real battery/inverter. Verify wiring, physical cutoff and independent limits.',
                QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)!=QtWidgets.QMessageBox.StandardButton.Yes:
                return
            window.render()
            if not window.fixture_start.isEnabled():
                return
            text=f"FIXTURE LOAD {window.fixture_duty.value()} {window.fixture_seconds.value()}"
        else:
            text=kind
        if auto:
            r=receiver.state.row or {}
            if (window.path is None or window.auto_run is not None or window.archive_job is not None
                    or receiver.state.health(time.monotonic())!='LIVE'
                    or r.get('test_state')=='RUNNING' or r.get('fixture_mask',0) not in (0,None)
                    or r.get('remote_host') in ('ARMING','ACTIVE','STOPPING')
                    or r.get('remote_armed') or r.get('target_mv') or r.get('pwm_counts')):
                QtWidgets.QMessageBox.warning(window,'Test not started','Requires idle controller, loads OFF and recording')
                return
            if not keep:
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
            if kind=='SET':
                window.pending_voltage_until=time.monotonic()+4
            if kind=='START':
                window.pending_load_until=time.monotonic()+4
            if kind in ('SET','START'):
                window.save_preferences()
            receiver.state.log('Requested: '+text,'event')
            window.render()
    window.set_button.clicked.connect(lambda:send('SET'))
    window.stop_button.clicked.connect(lambda:send('STOP'))
    window.fixture_start.clicked.connect(lambda:send('START'))
    window.fixture_off.clicked.connect(lambda:send('FIXTURE OFF'))
    window.zero_current.triggered.connect(lambda:send('ZERO CURRENT'))
    def cv_start(kind):
        action={'CVADCTEST':window.adc_action,'CVJ2TEST':window.cv_action,
                'CVCLOSEDNOLOAD':window.cv_closed_no_load_action,
                'CVCLOSEDLOAD':window.cv_closed_load_action,
                'CVCLOSEDTRANSIENT':window.cv_closed_transient_action,
                'CVCLOSEDSETPOINT':window.cv_closed_setpoint_action,
                'CVPASSIVELOAD':window.cv_passive_load_action,
                'CVPASSIVETRANSIENT':window.cv_passive_transient_action}[kind]
        window.render()
        if not action.isEnabled(): return
        dialog=QtWidgets.QMessageBox(window)
        dialog.setWindowTitle(TEST_NAMES.get(kind,'CV J2 open'))
        if kind=='CVCLOSEDNOLOAD':
            dialog.setText('Connected CV measurement, J2 CLOSED, no load. PRECONDITION: independently verified physical '
                           'PSU power cutoff, physical output current/power limit, original OVP, fuse, control loss/reset '
                           'response and safe initial actuator state. Software STOP and watchdog cannot cut PSU power. '
                           'No battery or inverter. '
                           'The test records 12 V baseline then 11 → 13 → 12 V, approximately 33–40 s. '
                           'Do NOT initiate MCU reset/startup cycling: disconnected command retention is unqualified. '
                           'Continuously supervise physical output and use the physical cutoff for abnormal behavior. '
                           'Telemetry ADC has blind intervals; measured peaks are NOT an oscilloscope waveform.')
        elif kind in ('CVPASSIVELOAD','CVPASSIVETRANSIENT'):
            dialog.setText('J2 must be PHYSICALLY OPEN before power is applied. The bridge cannot sense J2. '
                           'The operator must verify J2 OPEN and the PSU output independently, with a qualified '
                           '500 Hz load fixture, physical current limit, fuse, original OVP and real power cutoff. '
                           'Keep CV echo at 12 V; CV commands do not regulate output with J2 open. '
                           'The test applies '+('0/20/50/75/100/0%' if kind=='CVPASSIVELOAD' else '0/50/0/50/0/100/0%')+
                           ' PWM load and records the same sampled ADC windows as the connected comparison. '
                           'STOP only requests load OFF; it does NOT disconnect PSU. No battery/inverter.')
        elif kind=='CVCLOSEDTRANSIENT':
            dialog.setText('J2 CLOSED, CV 12 V: repeated PWM load OFF/50%/OFF/50%/OFF/100%/OFF. '
                           'Use the qualified PA5 500 Hz fixture and physical cutoff. '
                           'ADC peaks are diagnostic, not continuous measurements.')
        elif kind=='CVCLOSEDSETPOINT':
            dialog.setText('J2 CLOSED: CV 12 V baseline, 50% load, then 11 V and 12 V while loaded, finally OFF. '
                           'Use the qualified PA5 500 Hz fixture and physical cutoff. '
                           'STOP commands load OFF but does not disconnect PSU.')
        elif kind=='CVCLOSEDLOAD':
            dialog.setText('CV 12 V load sweep, with '
                           'independent physically verified current/power cutoff and qualified peak load capability. '
                           'J2 CLOSED; one existing fused 500 Hz PA5 PWM0 heating load, initially physically connected '
                           'but electrically OFF. Automatic duty sequence OFF → 20% → 50% → 75% → 100% → OFF, '
                           'about 42–50 s. Confirm physical switching and that even instantaneous full-on current '
                           'is within hardware rating. No battery or inverter. STOP requests load OFF but does NOT '
                           'de-energize PSU. If response is unsafe, use physical PSU cutoff, not the GUI alone. '
                           'ADC min/max are sampled in short windows with blind gaps.')
        elif kind=='CVADCTEST':
            dialog.setText('Confirm J2 physically OPEN, R10 on fused PSU output, unloaded LRS, battery and inverter disconnected. '
                           'Verify actual output and VDD with DMM, 12 V equivalent echoed, independent limits and physical cutoff. '
                           'No load or PWM step is requested. Capture 2 s settling + 30 s of PA2/PA3 ADC bursts, MUX/sample time and phase comparison. '
                           'Stop if abnormal output, heating or connection loss. STOP cancels capture, PWM holds; it does not de-energize PSU. Do not close J2.')
        else:
            dialog.setText('Confirm J2 physically OPEN, R10 on fused PSU output, unloaded LRS at 10.4–10.5 V, battery and inverter disconnected. Setpoints only: 12 → 10 → 14.4 → measured baseline ±1.5 → 12 V. STOP cancels sequence, PWM holds. Do not close J2.')
        keep=QtWidgets.QCheckBox('Keep current session')
        dialog.setCheckBox(keep)
        start=dialog.addButton('Start test',QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        cancel=dialog.addButton(QtWidgets.QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        window.render()
        if dialog.clickedButton()!=start or not action.isEnabled(): return
        r=receiver.state.row or {}
        key='cv_closed_check' if kind.startswith(('CVCLOSED','CVPASSIVE')) else 'cv_adc_check'
        window.cv_previous_id=r.get(key,{}).get('run_id')
        if not keep.isChecked():
            try:
                state,path=receiver.new_session()
            except OSError as exc:
                QtWidgets.QMessageBox.critical(window,'Cannot create session',str(exc))
                return
            window.replace_session(state,path)
        window.cv_kind=kind
        window.cv_start_time=time.monotonic()
        window.cv_seen=False
        window.cv_pending=receiver.command(kind)
        window.cv_deadline=window.cv_start_time+(55 if kind.startswith(('CVCLOSED','CVPASSIVE')) else 40 if kind=='CVADCTEST' else 35)
        if not window.cv_pending:
            window.cv_pending=True
            finish_cv_report({'status':'command not sent'})
        window.cv_action.setEnabled(False)
        window.adc_action.setEnabled(False)
        window.cv_closed_no_load_action.setEnabled(False)
        window.cv_closed_load_action.setEnabled(False)
        window.cv_closed_transient_action.setEnabled(False)
        window.cv_closed_setpoint_action.setEnabled(False)
        window.cv_passive_load_action.setEnabled(False)
        window.cv_passive_transient_action.setEnabled(False)
        window.test_stop.setEnabled(window.cv_pending)
    def finish_cv_report(check):
        window.cv_pending=False
        check=dict(check,command=window.cv_kind,physical_off_verified=False)
        if window.path is not None:
            (window.path.parent/('cv-'+str(time.time_ns())+'.summary.json')).write_text(json.dumps(check,indent=2))
            window.queue_archive()
        window.status.setText('CV: '+str(check['status']))
    window.cv_action.triggered.connect(lambda:cv_start('CVJ2TEST'))
    window.adc_action.triggered.connect(lambda:cv_start('CVADCTEST'))
    window.cv_closed_no_load_action.triggered.connect(lambda:cv_start('CVCLOSEDNOLOAD'))
    window.cv_closed_load_action.triggered.connect(lambda:cv_start('CVCLOSEDLOAD'))
    window.cv_closed_transient_action.triggered.connect(lambda:cv_start('CVCLOSEDTRANSIENT'))
    window.cv_closed_setpoint_action.triggered.connect(lambda:cv_start('CVCLOSEDSETPOINT'))
    window.cv_passive_load_action.triggered.connect(lambda:cv_start('CVPASSIVELOAD'))
    window.cv_passive_transient_action.triggered.connect(lambda:cv_start('CVPASSIVETRANSIENT'))
    window.test_stop.triggered.connect(lambda:send('STOP'))
    for kind,action in actions.items():
        action.triggered.connect(lambda checked=False,k=kind:send(k))
    def rotate():
        if window.cv_pending:
            QtWidgets.QMessageBox.warning(window,'CV test running','Stop test before rotating session.')
            return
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
    window.new_session_button.triggered.connect(rotate)
    timer=QtCore.QTimer()
    timer.setInterval(50)
    def tick():
        try:
            receiver.tick()
            if window.cv_pending:
                now=time.monotonic()
                key=('cv_closed_check' if window.cv_kind.startswith(('CVCLOSED','CVPASSIVE'))
                     else 'cv_adc_check' if window.cv_kind=='CVADCTEST' else 'cv_check')
                check=(receiver.state.row or {}).get(key,{})
                if key!='cv_check' and check.get('run_id')==window.cv_previous_id:
                    check={}
                if check and check.get('status')=='running':
                    window.cv_seen=True
                if (now>window.cv_deadline or (now-window.cv_start_time>4 and not window.cv_seen and not check)
                        or (window.cv_seen and receiver.state.health(now)!='LIVE')):
                    receiver.command('STOP')
                    finish_cv_report({'status':'timeout, no acknowledgement or link lost'})
                elif check and check.get('status')!='running':
                    finish_cv_report(check)
            window.advance_auto(time.monotonic(),lambda:receiver.command('STOP'))
        except OSError as exc:
            receiver.command('STOP')
            timer.stop()
            QtWidgets.QMessageBox.critical(window,"Recording failed",str(exc))
            window.close()
    timer.timeout.connect(tick)
    display=QtCore.QTimer()
    display.setInterval(250)
    display.timeout.connect(window.render)
    window.show()
    timer.start()
    display.start()
    try:
        app.exec()
    finally:
        timer.stop()
        display.stop()
        if window.cv_pending:
            receiver.command('STOP')
            finish_cv_report({'status':'monitor closed; partial capture'})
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
