"""Independent diagnostic Qt scope, separate read-only connection to Axon :8766.

Run from monitor directory with PySide6 and pyqtgraph installed. Device ticks
are nominal slots, not calibrated time; ADC codes are not volts.
"""
import csv
from collections import defaultdict, deque
from pathlib import Path

from PySide6 import QtCore, QtWidgets, QtNetwork
import pyqtgraph as pg


class Scope(QtWidgets.QWidget):
    def __init__(self, host='127.0.0.1', port=8766):
        super().__init__()
        self.setWindowTitle('Independent diagnostics — uncalibrated')
        self.resize(1000, 650)
        self.history = defaultdict(lambda: deque(maxlen=20000))
        self.ads_history = defaultdict(lambda: deque(maxlen=2000))
        self.last_slot = {}
        self.gaps = 0
        self.pending = bytearray()
        self.curves = {}
        self.socket = QtNetwork.QTcpSocket(self)
        self.socket.readyRead.connect(self.receive)
        self.socket.connectToHost(host, port)
        layout = QtWidgets.QVBoxLayout(self)
        toolbar = QtWidgets.QHBoxLayout()
        self.status = QtWidgets.QLabel('Connecting; MCU tick is uncalibrated')
        self.trigger = QtWidgets.QSpinBox()
        self.trigger.setRange(0, 1023)
        self.trigger.setValue(512)
        self.trigger.setPrefix('Trigger ADC >= ')
        self.trigger_enabled = QtWidgets.QCheckBox('Freeze on trigger')
        self.export = QtWidgets.QPushButton('Export CSV')
        self.export.clicked.connect(self.save_csv)
        self.resume = QtWidgets.QPushButton('Resume')
        self.resume.clicked.connect(self.resume_capture)
        for widget in (self.status, self.trigger, self.trigger_enabled, self.resume, self.export):
            toolbar.addWidget(widget)
        layout.addLayout(toolbar)
        self.plot = pg.PlotWidget(title='Raw ADC code / nominal sample slot')
        self.plot.setLabel('left', 'ADC code (uncalibrated)')
        self.plot.setLabel('bottom', 'MCU slot (10 kHz nominal)')
        self.plot.addLegend()
        layout.addWidget(self.plot)
        self.ads_plot = pg.PlotWidget(title='ADS1015 — host monotonic time (separate clock)')
        self.ads_plot.setLabel('left', 'ADS1015 volts (PGA +/-2.048 V)')
        self.ads_plot.setLabel('bottom', 'Seconds relative to latest ADS sample')
        self.ads_plot.addLegend()
        self.ads_curves = {}
        layout.addWidget(self.ads_plot)
        self.frozen = False
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)

    def resume_capture(self):
        self.frozen = False

    def receive(self):
        import json
        self.pending.extend(self.socket.readAll().data())
        if len(self.pending) > 2_000_000:
            self.pending.clear()
            self.gaps += 1
        while b'\n' in self.pending:
            line, _, rest = self.pending.partition(b'\n')
            self.pending = bytearray(rest)
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                self.gaps += 1
                continue
            if self.frozen:
                continue
            if row.get('source') == 'attiny404':
                channel = row.get('channel')
                tick = row.get('tick')
                period = row.get('period')
                values = row.get('samples')
                if not isinstance(channel, int) or not isinstance(tick, int) or not isinstance(period, int) or period < 1 or not isinstance(values, list):
                    continue
                for index, value in enumerate(values):
                    if not isinstance(value, int) or not 0 <= value <= 1023:
                        continue
                    slot = (tick + index * period) & 0xffffffff
                    previous = self.last_slot.get(channel)
                    if previous is not None and slot != (previous + period) & 0xffffffff:
                        self.gaps += 1
                    self.last_slot[channel] = slot
                    self.history[channel].append((slot, value))
                    if self.trigger_enabled.isChecked() and value >= self.trigger.value():
                        self.frozen = True
                        break
            elif row.get('source') == 'ads1015':
                channel = row.get('channel')
                stamp = row.get('host_monotonic_ns')
                value = row.get('volts')
                if isinstance(channel, int) and isinstance(stamp, int) and isinstance(value, (int, float)):
                    self.ads_history[channel].append((stamp, value))

    def refresh(self):
        for channel, samples in self.history.items():
            if channel not in self.curves:
                self.curves[channel] = self.plot.plot(name=f'ATtiny ADC {channel}')
            if samples:
                base = samples[-1][0]
                x = [((slot - base + 2**31) % 2**32 - 2**31) / 10000 for slot, _ in samples]
                self.curves[channel].setData(x, [v for _, v in samples], connect='finite')
        for channel, samples in self.ads_history.items():
            if channel not in self.ads_curves:
                self.ads_curves[channel] = self.ads_plot.plot(name=f'ADS1015 A{channel}')
            if samples:
                base = samples[-1][0]
                self.ads_curves[channel].setData([(stamp - base) / 1e9 for stamp, _ in samples],
                                                 [value for _, value in samples])
        self.status.setText(f'{self.socket.state().name}: channels={len(self.history)} gaps={self.gaps} '
                            f'ADS={len(self.ads_history)} frozen={self.frozen}')

    def save_csv(self):
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Export raw ADC samples', '', 'CSV (*.csv)')
        if not filename:
            return
        with Path(filename).open('w', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(('source', 'channel', 'device_slot_or_host_ns', 'raw_code_or_volts'))
            for channel, samples in self.history.items():
                for slot, value in samples:
                    writer.writerow(('attiny404', channel, slot, value))
            for channel, samples in self.ads_history.items():
                for stamp, value in samples:
                    writer.writerow(('ads1015', channel, stamp, value))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    app = pg.mkQApp('Charge-05 diagnostic scope')
    scope = Scope(args.host, args.port)
    scope.show()
    app.exec()


if __name__ == '__main__':
    main()
