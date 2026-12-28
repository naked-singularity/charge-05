#!/usr/bin/env python3
"""Optional live Qt plots of an existing local JSONL log. No UART access."""
import argparse
from collections import deque
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time

WINDOW = 30.0
MAX_POINTS = 10000
TAU = 0.18


class History:
    def __init__(self):
        self.points = deque(maxlen=MAX_POINTS)
        self.previous = None
        self.origin = None
        self.last = None

    def break_line(self):
        self.previous = None

    def accept(self,row):
        try:
            stamp = datetime.fromisoformat(row["ts"])
            if stamp.utcoffset() is None:
                raise ValueError("timezone")
            t = stamp.timestamp()
            seq,loop = row["seq"],row["loop"]
            if type(seq) is not int or type(loop) is not int:
                raise ValueError("counters")
            vals = [row.get(k) for k in ("out_mv","target_mv","interval_min_mv","interval_max_mv",
                                        "current_ma","power_mw","effective_pwm_counts","temp_mc")]
            if row.get("current_acquisition")=="mean128-10ms-v1":
                vals[4:6]=[row.get("current_mean_ma"),row.get("power_mean_mw")] if row.get("current_mean_valid") is True else [None,None]
            if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v)) for v in vals):
                raise ValueError("numeric")
        except (ValueError,KeyError,TypeError,OverflowError):
            self.break_line()
            return
        old=self.previous
        # Restart a time axis if the source clock moves backwards.
        if self.last is not None and t < self.last:
            self.points.clear()
            self.origin=None
            old=None
        if self.origin is None:
            self.origin=t
        gap = (old is None or row.get("boot") or row.get("seq_gap") or
               (seq-old[1]) & 65535 != 1 or not 0 < ((loop-old[2]) & 65535) < 32768
               or not 0 <= t-old[0] < 2.0)
        # Do not present frozen voltage/current as live measurements.
        if row.get("fault","NONE")!="NONE" or row.get("frozen"):
            vals=[None,None,None,None,None,None,vals[6],None]
            gap=True
        self.points.append((t-self.origin,vals,gap))
        self.last=t
        self.previous=(t,seq,loop)
        while self.points and self.points[0][0] < t-self.origin-300.0:
            self.points.popleft()

    def arrays(self, since=None):
        """Break curves across gaps; only analog OUT/current/power are filtered.
        Raw samples, extrema and PWM remain separately visible."""
        x=[]
        curves=[[] for _ in range(12)]
        previous=None
        filt=[None]*3
        points=self.points
        if since is not None and points and points[0][0]<since:
            tail=[]
            for point in reversed(points):
                tail.append(point)
                if point[0]<since:
                    break
            points=reversed(tail)
        for t,vals,gap in points:
            if gap:
                x.append(t)
                for curve in curves:
                    curve.append(float("nan"))
                previous=None
                filt=[None]*3
            out,target,low,high,current,power,pwm,temp=vals
            raw=[None if v is None else v/1000 for v in (out,target or None,low,high,current,power)]
            raw.append(None if pwm is None else pwm*100/4096)
            alpha=1 if previous is None else -math.expm1(-max(0,t-previous)/TAU)
            for i,v in enumerate((raw[0],raw[4],raw[5])):
                filt[i]=None if v is None else v if filt[i] is None else filt[i]+alpha*(v-filt[i])
            x.append(t)
            error=out-target if out is not None and target else None
            for curve,v in zip(curves,raw+filt+[None if temp is None else temp/1000,error]):
                curve.append(float("nan") if v is None else v)
            previous=t
        return x,curves


class Tail:
    def __init__(self,path,history):
        self.file=path.open("rb")
        self.history=history
        self.pending=b""

    def poll(self):
        data=self.file.read(262144)
        if not data:
            return
        lines=(self.pending+data).split(b"\n")
        self.pending=lines.pop()
        if len(self.pending)>65536:
            self.pending=b""
            self.history.break_line()
        for line in lines:
            if len(line)>65536:
                self.history.break_line()
                continue
            try:
                row=json.loads(line)
                if not isinstance(row,dict):
                    raise ValueError("object")
            except (ValueError,UnicodeError):
                self.history.break_line()
                continue
            self.history.accept(row)

    def close(self):
        self.file.close()


def create_plots(pg,QtCore):
    """Shared three-by-two chart layout for live monitor and offline log viewer."""
    widget=pg.GraphicsLayoutWidget()
    voltage=widget.addPlot(row=0,col=0,title="Output voltage / target")
    current=widget.addPlot(row=0,col=1,title="Current (nominal ACS712 until calibrated)")
    power=widget.addPlot(row=1,col=0,title="Output power (estimate)")
    pwm=widget.addPlot(row=1,col=1,title="Effective PWM")
    temperature=widget.addPlot(row=2,col=0,title="S72 temperature (NTC estimate)")
    error=widget.addPlot(row=2,col=1,title="Regulation error (OUT − TARGET)")
    plots=(voltage,current,power,pwm,temperature,error)
    for plot,unit in zip(plots,("V","A","W","%","°C","mV")):
        # Avoid sub-ADC floating-point auto-ranges on constant traces.
        plot.getViewBox().setLimits(minYRange=0.004)
        plot.showGrid(x=True,y=True,alpha=0.18)
        plot.setLabel("left",units=unit)
        plot.addLegend(offset=(8,8))
        plot.setMenuEnabled(False)
        if plot is not voltage:
            plot.setXLink(voltage)
    for plot in (temperature,error):
        plot.setLabel("bottom","Elapsed source time",units="s")
    def curve(plot,name,color,width=1,style=None):
        opts={"color":color,"width":width}
        if style is not None:
            opts["style"]=style
        return plot.plot(name=name,pen=pg.mkPen(**opts),connect="finite")
    dash=QtCore.Qt.PenStyle.DashLine
    traces=[
        curve(voltage,"OUT raw","#587758"),curve(voltage,"TARGET","#87afd7",1.5,dash),
        curve(voltage,"ADC min","#53616c"),curve(voltage,"ADC max","#8a6961"),
        curve(current,"I raw","#82714f"),curve(power,"P raw","#647b91"),
        curve(pwm,"PWM","#af87d7",1.8),
        curve(voltage,"OUT EMA","#87d787",2),curve(current,"I EMA","#ffaf5f",2),
        curve(power,"P EMA","#87afd7",2),
        curve(temperature,"Temperature","#d78787",2),
        curve(error,"OUT − TARGET","#87d7d7",1.8),
    ]
    error.addItem(pg.InfiniteLine(pos=0,angle=0,pen=pg.mkPen("#53616c",style=dash)),ignoreBounds=True)
    reset_plot_view(voltage,traces)
    return widget,voltage,traces


def reset_plot_view(voltage,traces,seconds=WINDOW):
    """Reset all linked X axes and independent Y axes, without clearing data."""
    pwm_view=traces[6].getViewBox()
    views={trace.getViewBox() for trace in traces}
    for view in views:
        if view is pwm_view:
            view.setYRange(0,100,padding=0.02)
        else:
            view.setYRange(0,1,padding=0)
            view.enableAutoRange(axis="y")
    for trace in traces[7:10]:
        trace.setVisible(True)
    x=traces[0].xData
    right=max(seconds,float(x[-1])) if x is not None and len(x) else seconds
    voltage.setXRange(right-seconds,right,padding=0)


def render_plots(history,voltage,traces,np,follow,smoothing,seconds=WINDOW):
    if follow and history.last is not None:
        voltage.setXRange(max(0,history.last-history.origin-seconds),max(seconds,history.last-history.origin),padding=0)
    if follow and not smoothing and type(history) is History and history.last is not None:
        x,ys=history.arrays(history.last-history.origin-seconds)
    else:
        x,ys=history.arrays()
    xx=np.asarray(x,dtype=float)
    # Observer mirrored ring: zero-copy visible view, retaining previous gap boundary.
    first=0
    if follow and len(xx)>1 and history.last is not None:
        first=max(0,int(xx.searchsorted(history.last-history.origin-seconds))-1)
        xx=xx[first:]
    for item,values in zip(traces,ys):
        if not smoothing and item in traces[7:10]:
            continue
        item.setData(xx,np.asarray(values,dtype=float)[first:])
    for item in traces[7:10]:
        item.setVisible(smoothing)



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    args=parser.parse_args()
    try:
        import pyqtgraph as pg
        import numpy as np
        from pyqtgraph.Qt import QtWidgets,QtCore
    except ImportError as exc:
        parser.exit(2,f"Qt graphs need PySide6, pyqtgraph and numpy: {exc}\n")
    history=History()
    tail=Tail(args.log,history)
    app=pg.mkQApp("Charge-05 live graphs")
    pg.setConfigOptions(background="#15171b",foreground="#bfc5cf",antialias=False)
    window=QtWidgets.QWidget()
    window.setWindowTitle("Charge-05 | "+args.log.parent.name)
    window.resize(1040,680)
    layout=QtWidgets.QVBoxLayout(window)
    toolbar=QtWidgets.QHBoxLayout()
    status=QtWidgets.QLabel("Waiting for recorded samples")
    follow=QtWidgets.QCheckBox("Follow last 30 s")
    follow.setChecked(True)
    smoothing=QtWidgets.QCheckBox("Smoothed analog traces")
    smoothing.setChecked(True)
    toolbar.addWidget(status,1)
    toolbar.addWidget(follow)
    toolbar.addWidget(smoothing)
    reset=QtWidgets.QPushButton("Reset zoom")
    reset.setToolTip("Follow last 30 s, automatic Y ranges and full PWM range")
    toolbar.addWidget(reset)
    layout.addLayout(toolbar)
    widget,voltage,traces=create_plots(pg,QtCore)
    layout.addWidget(widget,1)
    def reset_zoom():
        follow.setChecked(True)
        smoothing.setChecked(True)
        reset_plot_view(voltage,traces)
    reset.clicked.connect(reset_zoom)
    def update():
        tail.poll()
        if history.last is None:
            return
        render_plots(history,voltage,traces,np,follow.isChecked(),smoothing.isChecked())
        age=max(0,datetime.now(timezone.utc).timestamp()-history.last)
        status.setText(("STALE" if age>=2 else "LIVE")+" | "+f"{age:.1f}s since source frame | EMA tau={TAU:.2f}s; raw extrema retained")
    timer=QtCore.QTimer()
    timer.timeout.connect(update)
    timer.start(100)
    app.aboutToQuit.connect(tail.close)
    window.show()
    update()
    app.exec()


if __name__=="__main__":
    main()
