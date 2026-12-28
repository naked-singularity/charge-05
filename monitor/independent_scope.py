"""Independent diagnostic Qt scope, separate read-only connection to Axon :8766.

Run from monitor directory with PySide6 and pyqtgraph installed. Device ticks
are nominal slots, not calibrated time; ADC codes are not volts.
"""
import csv
import tempfile
from collections import defaultdict, deque
from pathlib import Path

from PySide6 import QtCore, QtWidgets, QtNetwork
import pyqtgraph as pg
from monitor.opi.independent_diag_plot import extrema_envelope
from monitor.opi.independent_diag_archive import archive_jsonl

# Nominal front-end ratios, NOT calibrated and NOT protective measurements.
FAST_CHANNELS = {4: ('VOUT', 12.2 / 2.2), 5: ('ACS_RAW (legacy v2 only)', 1.0),
                 6: ('CV_CMD', 1.0), 7: ('ADJ_SENSE', 5.7),
                 1: ('GATE', 5.7), 2: ('VDD_MAIN', 1.0)}
ADS_CHANNELS = {0: ('V_SET', 1.0), 1: ('CV_NEG', 1.0),
                2: ('CC_SET', 1.0), 3: ('AUX_0_24V', 11.0)}


class Scope(QtWidgets.QWidget):
    def __init__(self, host='127.0.0.1', port=8766):
        super().__init__()
        self.setWindowTitle('reticul — independent diagnostics (uncalibrated)')
        self.resize(1000, 650)
        self.history = defaultdict(lambda: deque(maxlen=30000))
        self.ads_history = defaultdict(lambda: deque(maxlen=2000))
        self.last_slot = {}
        self.gaps = 0
        self.previous_sequence = None
        self.pending = bytearray()
        self.curves = {}
        self.capture_dir = tempfile.TemporaryDirectory(prefix='charge05-independent-')
        self.capture_path = Path(self.capture_dir.name) / 'capture.jsonl'
        self.capture_stream = None
        self.capture_size = 0
        self.capture_limit = 256 * 1024 * 1024  # prevent unbounded disk growth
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
        self.record = QtWidgets.QPushButton('Start raw capture')
        self.record.clicked.connect(self.toggle_capture)
        self.archive = QtWidgets.QPushButton('Export ZIP')
        self.archive.clicked.connect(self.save_zip)
        self.resume = QtWidgets.QPushButton('Resume')
        self.resume.clicked.connect(self.resume_capture)
        for widget in (self.status, self.trigger, self.trigger_enabled, self.resume, self.export, self.record, self.archive):
            toolbar.addWidget(widget)
        layout.addLayout(toolbar)
        self.plot = pg.PlotWidget(title='Fast channels — nominal volts, uncalibrated')
        self.plot.setLabel('left', 'Nominal volts (not calibrated)')
        self.plot.setLabel('bottom', 'Seconds relative to latest MCU sample (nominal)')
        self.plot.addLegend()
        layout.addWidget(self.plot)
        self.ads_plot = pg.PlotWidget(title='ADS1015 — host monotonic time (separate clock)')
        self.ads_plot.setLabel('left', 'ADS1015 volts (PGA +/-4.096 V)')
        self.ads_plot.setLabel('bottom', 'Seconds relative to latest ADS sample')
        self.ads_plot.addLegend()
        self.ads_curves = {}
        layout.addWidget(self.ads_plot)
        self.frozen = False
        self.trigger_end = None
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)

    def toggle_capture(self):
        if self.capture_stream is None:
            self.capture_path.write_bytes(b'')
            self.capture_stream = self.capture_path.open('ab')
            self.capture_size = 0
            self.record.setText('Stop raw capture')
        else:
            self.stop_capture()

    def stop_capture(self):
        if self.capture_stream is not None:
            self.capture_stream.close()
            self.capture_stream = None
            self.record.setText('Start raw capture')

    def save_zip(self):
        self.stop_capture()
        if not self.capture_path.is_file() or not self.capture_path.stat().st_size:
            QtWidgets.QMessageBox.information(self, 'Diagnostic capture', 'No raw JSONL data recorded')
            return
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Export diagnostic archive', '', 'ZIP (*.zip)')
        if filename:
            archive_jsonl(self.capture_path, filename)

    def closeEvent(self, event):
        self.stop_capture()
        self.capture_dir.cleanup()
        super().closeEvent(event)

    def resume_capture(self):
        self.frozen = False
        self.trigger_end = None

    def receive(self):
        import json
        self.pending.extend(self.socket.readAll().data())
        if len(self.pending) > 2_000_000:
            self.pending.clear()
            self.gaps += 1
        while b'\n' in self.pending:
            line, _, rest = self.pending.partition(b'\n')
            self.pending = bytearray(rest)
            if self.capture_stream is not None:
                if self.capture_size + len(line) + 1 <= self.capture_limit:
                    self.capture_stream.write(line + b'\n')
                    self.capture_size += len(line) + 1
                else:
                    self.stop_capture()
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                self.gaps += 1
                continue
            if self.frozen:
                continue
            if row.get('source') == 'attiny404_cycle':
                tick = row.get('tick')
                records = row.get('samples')
                if not isinstance(tick, int) or not isinstance(records, list) or len(records) != 14:
                    continue
                sequence = row.get('sequence')
                if isinstance(sequence, int) and 0 <= sequence <= 65535:
                    if self.previous_sequence is not None:
                        self.gaps += (sequence - self.previous_sequence - 1) & 65535
                    self.previous_sequence = sequence
                self.gaps += max(0, int(row.get('dropped', 0)))
                for index, record in enumerate(records):
                    if not isinstance(record, list) or len(record) != 2:
                        continue
                    channel, value = record
                    if not isinstance(channel, int) or not isinstance(value, int) or not 0 <= value <= 1023:
                        continue
                    slot = (tick + index) & 0xffffffff
                    self.history[channel].append((slot, value))
                    if self.trigger_end is None and self.trigger_enabled.isChecked() and channel == 4 and value >= self.trigger.value():
                        self.trigger_end = (slot + 56022) & 0xffffffff  # ~2 s after VOUT event
                    if self.trigger_end is not None and ((slot - self.trigger_end + 2**31) % 2**32 - 2**31) >= 0:
                        self.frozen = True
                        break
            elif row.get('source') == 'attiny404':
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
            if self.frozen and self.capture_stream is not None:
                self.stop_capture()

    def refresh(self):
        for channel, samples in self.history.items():
            if channel not in self.curves:
                self.curves[channel] = self.plot.plot(name=FAST_CHANNELS.get(channel, (f'ADC {channel}', 1))[0])
            if samples:
                base = samples[-1][0]
                display = extrema_envelope(samples)
                x = [((slot - base + 2**31) % 2**32 - 2**31) / 28011.2 for slot, _ in display]
                ratio = FAST_CHANNELS.get(channel, ('', 1.0))[1]
                self.curves[channel].setData(x, [v * 5.0 / 1024.0 * ratio for _, v in display], connect='finite')
        for channel, samples in self.ads_history.items():
            if channel not in self.ads_curves:
                self.ads_curves[channel] = self.ads_plot.plot(name=ADS_CHANNELS.get(channel, (f'ADS {channel}', 1))[0])
            if samples:
                base = samples[-1][0]
                ratio = ADS_CHANNELS.get(channel, ('', 1.0))[1]
                self.ads_curves[channel].setData([(stamp - base) / 1e9 for stamp, _ in samples],
                                                 [value * ratio for _, value in samples])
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
