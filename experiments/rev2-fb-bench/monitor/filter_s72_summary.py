"""Readable S72 monitor; log2file must precede this filter to preserve JSONL."""
import datetime
import json

from platformio.public import DeviceMonitorFilterBase


def volts(value):
    return "--" if value is None else f"{value / 1000:.3f}"


def error(value):
    return "--" if value is None else f"{value:+d}"


class Summary:
    """Aggregate all received samples, not just the displayed last sample."""
    def __init__(self):
        self.partial = ""
        self.previous = None
        self.start = None
        self.count = 0
        self.bounds = {}

    def add(self, key, value):
        if value is None:
            return
        lo, hi = self.bounds.get(key, (value, value))
        self.bounds[key] = min(lo, value), max(hi, value)

    def span(self, key):
        if key not in self.bounds:
            return "--"
        lo, hi = self.bounds[key]
        return f"{volts(lo)}-{volts(hi)}"

    def status(self, row):
        return (f"{row['mode']:8s} OUT={volts(row['out_mv'])}V "
                f"SET={volts(row['target_mv'])}V ERR={error(row['error_mv'])}mV "
                f"PWM={row['pwm_pct']:.2f}%")

    def record(self, row):
        now = datetime.datetime.fromisoformat(row["ts"])
        stamp = now.astimezone().strftime("%H:%M:%S.%f")[:-3]
        status = self.status(row)
        prev = self.previous
        events = list(row["event"])
        if prev is None:
            events.insert(0, "CONNECTED")
        else:
            for key, label in (("mode", "MODE"), ("fault", "FAULT"),
                               ("target_mv", "TARGET"), ("pwm_counts", "PWM"),
                               ("boot", "BOOT")):
                if row[key] != prev[key] and label not in events:
                    events.append(label)
        if row.get("seq_gap"):
            events.append(f"SEQ_GAP={row['seq_gap']} (gap/reset)")
        result = []
        if events:
            result.append(f"{stamp} EVENT {','.join(events)} | {status} "
                          f"FAULT={row['fault']}\n")
        self.previous = row
        if self.start is None or now < self.start:
            self.start = now
            self.count = 0
            self.bounds.clear()
        self.count += 1
        for key in ("out_mv", "interval_min_mv", "interval_max_mv"):
            self.add("out", row[key])
        for key in ("gate_mv", "adj_mv"):
            self.add(key, row[key])
        if (now - self.start).total_seconds() >= 1:
            lo, hi = self.bounds.get("out", (None, None))
            pp = "--" if lo is None else str(hi - lo)
            result.append(f"{stamp} {status} FAULT={row['fault']} "
                          f"PP={pp}mV n={self.count}\n"
                          f"             VGS={self.span('gate_mv')}V "
                          f"ADJ={self.span('adj_mv')}V\n")
            if row.get("adc_calibrated") is not None:
                result.append(f"             VDD={volts(row.get('vdd_mv'))}V "
                              f"INTREF_SUM={row.get('intref_sum')} ADC_SUM={row.get('adc_sum')} "
                              f"CAL={'OK' if row['adc_calibrated'] else 'REQUIRED (PWM locked)'}\n")
            self.start = now
            self.count = 0
            self.bounds.clear()
        return "".join(result)

    def feed(self, text):
        lines = (self.partial + text).split("\n")
        self.partial = lines.pop()
        result = []
        for line in lines:
            if not line.strip():
                continue
            try:
                result.append(self.record(json.loads(line)))
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                result.append("WARN: invalid S72 JSONL (see raw log)\n")
        if len(self.partial) > 65536:
            self.partial = ""
            result.append("WARN: oversized incomplete JSONL (see raw log)\n")
        return "".join(result)


class S72SummaryFilter(DeviceMonitorFilterBase):
    NAME = "s72_summary"

    def __call__(self):
        self.summary = Summary()
        return self

    def rx(self, text):
        return self.summary.feed(text)
