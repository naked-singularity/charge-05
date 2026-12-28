"""Offline, read-only JSONL diagnostic event archival with raw rows and metadata.

Use on an existing finite capture. No serial, I2C or bench access is performed.
"""
import argparse
import csv
import io
import json
import zipfile
from pathlib import Path


def archive_jsonl(source, destination):
    """Archive all original rows, channel-wise raw samples and transport metadata."""
    rows = 0
    samples = 0
    losses = 0
    malformed = 0
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.write(source, arcname='capture.jsonl')
        with archive.open('samples.csv', 'w') as binary_csv:
            with io.TextIOWrapper(binary_csv, encoding='utf-8', newline='', write_through=True) as csv_stream:
                writer = csv.writer(csv_stream)
                writer.writerow(('source', 'channel', 'device_tick_or_host_ns', 'raw_code_or_volts', 'sequence'))
                with Path(source).open('rb') as stream:
                    for line in stream:
                        try:
                            record = json.loads(line)
                        except (ValueError, UnicodeError):
                            malformed += 1
                            continue
                        rows += 1
                        kind = record.get('source')
                        if kind == 'attiny404_cycle':
                            tick = record.get('tick')
                            seq = record.get('sequence')
                            records = record.get('samples')
                            if not isinstance(tick, int) or not isinstance(records, list) or len(records) != 14:
                                malformed += 1
                                continue
                            losses += max(0, int(record.get('dropped', 0)))
                            for index, pair in enumerate(records):
                                if isinstance(pair, list) and len(pair) == 2:
                                    writer.writerow((kind, pair[0], (tick + index) & 0xffffffff, pair[1], seq))
                                    samples += 1
                        elif kind == 'ads1015':
                            writer.writerow((kind, record.get('channel'), record.get('host_monotonic_ns'),
                                             record.get('code'), ''))
                            samples += 1
                        elif kind == 'ads1015_loss':
                            losses += 1
        archive.writestr('metadata.json', json.dumps({
            'format': 'charge05-independent-diagnostic-archive-v1',
            'rows': rows, 'samples': samples, 'reported_dropped': losses,
            'malformed_rows': malformed, 'timing': 'uncalibrated device ticks and host timestamps; not synchronized',
            'calibration': 'none; raw ADC codes are not physical voltages',
        }, indent=2) + '\n')
    return rows, samples, losses, malformed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('jsonl', help='existing captured server JSONL')
    parser.add_argument('zip', help='destination ZIP archive')
    args = parser.parse_args()
    print(archive_jsonl(args.jsonl, args.zip))


if __name__ == '__main__':
    main()
