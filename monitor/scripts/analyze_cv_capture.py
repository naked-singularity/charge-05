#!/usr/bin/env python3
"""Offline CV-A2 headroom summary from existing session JSONL or ZIP.

No UART, PSU, firmware upload or fixture access. Never infer rail saturation.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "opi"))
from cv_closed_loop import analyze_cv_headroom, NO_LOAD


def reports_from_lines(lines):
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict):
            continue
        for check in (row.get("cv_closed_check"), row):
            if isinstance(check, dict) and check.get("kind") == NO_LOAD:
                if isinstance(check.get("steps"), list):
                    yield check


def read_reports(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.endswith(".jsonl") and not name.startswith("/") and ".." not in Path(name).parts:
                    with archive.open(name) as stream:
                        yield from reports_from_lines(
                            (line.decode("utf-8", errors="replace") for line in stream))
                elif name.endswith(".summary.json") and not name.startswith("/") and ".." not in Path(name).parts:
                    try:
                        row = json.loads(archive.read(name))
                    except (ValueError, UnicodeDecodeError):
                        continue
                    yield from reports_from_lines([json.dumps(row)])
    else:
        with path.open(encoding="utf-8") as stream:
            if path.name.endswith(".jsonl"):
                yield from reports_from_lines(stream)
            else:
                yield from reports_from_lines([stream.read()])


def analyze(path):
    reports = [r for r in read_reports(path) if r.get("steps")]
    if not reports:
        raise ValueError("No CV no-load report with completed steps found")
    # Prefer the most complete report; repeated frames in a run are harmless.
    report = max(reports, key=lambda r: (len(r["steps"]), r.get("seconds", 0)))
    return dict(source=str(path), status=report.get("status"),
                step_count=len(report["steps"]),
                analysis=analyze_cv_headroom(report["steps"]),
                note="Sampled telemetry only; cannot prove actuator saturation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="Existing CV session JSONL, summary JSON or ZIP")
    parser.add_argument("--output", type=Path, help="Write JSON result to this file")
    args = parser.parse_args()
    result = json.dumps(analyze(args.capture), ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)


if __name__ == "__main__":
    main()
