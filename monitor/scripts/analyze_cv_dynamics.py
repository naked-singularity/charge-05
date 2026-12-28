#!/usr/bin/env python3
"""Offline step-response estimates from CV-A2 test summaries or session ZIPs.

Only bridge receive timestamps and sampled ADC statistics are available; no
physical plant frequency response or analog CC stability is inferred.
"""
import argparse
import json
import zipfile
from pathlib import Path

KINDS = {'cv_closed_no_load', 'cv_closed_load', 'cv_closed_transient',
         'cv_closed_loaded_setpoint'}


def records(path):
    def unpack(obj):
        if not isinstance(obj, dict):
            return
        for item in (obj, obj.get('cv_closed_check')):
            if isinstance(item, dict) and item.get('kind') in KINDS and isinstance(item.get('steps'), list):
                yield item
    def lines(data):
        for line in data.splitlines():
            try:
                yield from unpack(json.loads(line))
            except (ValueError, TypeError):
                continue
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                p = Path(name)
                if p.is_absolute() or '..' in p.parts or not name.endswith(('.jsonl', '.summary.json')):
                    continue
                yield from lines(archive.read(name).decode('utf-8', errors='replace'))
    else:
        yield from lines(path.read_text(encoding='utf-8'))


def analyze(report):
    steps = report['steps']
    result = []
    for index, step in enumerate(steps):
        current = step.get('final_window_median_mv')
        previous = steps[index-1].get('final_window_median_mv') if index else None
        if not isinstance(current, (int, float)):
            continue
        delta = current-previous if isinstance(previous, (int, float)) else None
        target = step.get('target_mv')
        previous_target = steps[index-1].get('target_mv') if index else None
        target_delta = target-previous_target if isinstance(target, (int,float)) and isinstance(previous_target, (int,float)) else None
        duty = step.get('load_duty_pct')
        prev_duty = steps[index-1].get('load_duty_pct') if index else None
        result.append(dict(index=step.get('index', index+1), target_mv=target,
                           load_duty_pct=duty, final_median_mv=current,
                           output_change_mv=delta, target_change_mv=target_delta,
                           load_duty_change_pct=(duty-prev_duty if isinstance(duty,(int,float)) and isinstance(prev_duty,(int,float)) else None),
                           observed_static_gain_vout_per_target=(round(delta/target_delta, 5) if delta is not None and target_delta else None),
                           observed_settling_s=step.get('settling_to_observed_final_envelope_s'),
                           earliest_frame_delay_s=step.get('earliest_frame_delay_s'),
                           max_interframe_gap_s=step.get('max_interframe_gap_s'),
                           adc_window_min_mv=step.get('adc_window_min_mv'),
                           adc_window_max_mv=step.get('adc_window_max_mv'),
                           frames=step.get('frames')))
    return dict(kind=report['kind'], status=report.get('status'), run_id=report.get('run_id'),
                steps=result, qualification='descriptive only',
                limitations=['Bridge receive times, not synchronized actuator/ADC timestamps',
                             'Settling is relative to observed final two-second envelope',
                             'Output-versus-setpoint gain includes the CV controller, not open-loop S72 gain',
                             'Load PWM percent is not measured current; no CC plant model or phase margin',
                             'ADC has blind intervals; no claim about instantaneous voltage peaks'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    unique = {}
    for report in records(args.capture):
        key = (report.get('kind'), report.get('run_id'))
        if key not in unique or len(report['steps']) > len(unique[key]['steps']):
            unique[key] = report
    if not unique:
        parser.error('No CV-A2 connected-loop summaries found')
    text = json.dumps([analyze(r) for r in unique.values()], ensure_ascii=False, indent=2)+'\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
