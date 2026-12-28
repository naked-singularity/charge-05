"""Offline-safe independent diagnostic binary capture and CSV export.

Does not open UART3, control the bench, or configure kernel overlays.
The caller supplies a readable byte stream; serial acquisition is a later gate.
"""
import csv
from dataclasses import dataclass
from pathlib import Path

from .independent_diag_wire import Cycle, Decoder


@dataclass
class CaptureStats:
    frames: int = 0
    samples: int = 0
    bytes_received: int = 0
    crc_errors: int = 0
    invalid_frames: int = 0
    missing_frames: int = 0
    missing_slots: int = 0
    tick_discontinuities: int = 0


def capture(stream, csv_path, chunk_size=4096, max_bytes=None):
    """Decode an existing stream into raw ADC codes and device slot timestamps.

    CSV tick is a device slot, not synchronized wall time. A bounded max_bytes
    allows deterministic capture of finite files or caller-managed streams.
    """
    if chunk_size < 1 or (max_bytes is not None and max_bytes < 0):
        raise ValueError('invalid capture limits')
    decoder = Decoder()
    stats = CaptureStats()
    with Path(csv_path).open('w', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(('channel', 'sequence', 'slot', 'adc_code'))
        while max_bytes is None or stats.bytes_received < max_bytes:
            wanted = chunk_size if max_bytes is None else min(chunk_size, max_bytes - stats.bytes_received)
            chunk = stream.read(wanted)
            if not chunk:
                break
            stats.bytes_received += len(chunk)
            for frame in decoder.feed(chunk):
                stats.frames += 1
                if isinstance(frame, Cycle):
                    stats.missing_slots += frame.dropped * 14
                    for index, (channel, value) in enumerate(frame.samples):
                        writer.writerow((channel, frame.sequence,
                                         (frame.tick + index) & 0xffffffff, value))
                        stats.samples += 1
                else:
                    for index, value in enumerate(frame.samples):
                        writer.writerow((frame.channel, frame.sequence,
                                         (frame.tick + index * frame.period) & 0xffffffff, value))
                        stats.samples += 1
    stats.crc_errors = decoder.crc_errors
    stats.invalid_frames = decoder.invalid
    stats.missing_frames = decoder.gaps
    stats.missing_slots += decoder.sample_gaps
    stats.tick_discontinuities = decoder.tick_discontinuities
    return stats
