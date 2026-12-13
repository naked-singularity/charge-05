#!/usr/bin/env python3
"""Offline bench evidence only: no UART, automatic calibration or firmware writes."""
import argparse
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import mean, median
import zipfile

OFFSETS = (0,9,19,28,38,48,55,62,69,76,84,89,94,99,105,110,115,121,
           126,131,137,141,145,149,153,157,161,165,169,173,177,180,184,
           188,192,196,199,203,207,211,215,218,222,226,230,234)

def read_rows(path):
    path = Path(path)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith(".jsonl")
                     and "-auto" not in Path(n).stem and not n.endswith("-hold.jsonl")]
            if len(names) != 1:
                raise ValueError("Use ZIP containing exactly one full raw session, or raw JSONL")
            with z.open(names[0]) as f:
                return [json.loads(line) for line in f if line.strip()]
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]

def timeline(rows):
    if not rows:
        raise ValueError("Empty session")
    first = datetime.fromisoformat(rows[0]["ts"])
    return [((datetime.fromisoformat(r["ts"])-first).total_seconds(),r) for r in rows]

def healthy(r):
    return r.get("fault") == "NONE" and not r.get("boot") and not r.get("frozen")

def hold_summary(samples):
    groups = defaultdict(list)
    for _,r in samples:
        target = r.get("target_mv")
        if (healthy(r) and r.get("mode") == "HOLD" and isinstance(target,int)
                and 10000 <= target <= 14500 and target % 100 == 0
                and all(isinstance(r.get(k),int) for k in ("out_mv","vdd_mv","pwm_counts","current_adc_sum"))):
            # Keep temperature and current strata separate; do not conflate heating with load.
            t = r.get("temp_mc")
            i = r.get("current_ma")
            if not isinstance(i,int) or not 0 < r["current_adc_sum"] < 4092:
                continue
            key = (target,None if t is None else t//5000*5,round(i/500)*500)
            groups[key].append(r)
    result = []
    for (target,temp,ma), rr in sorted(groups.items(),key=lambda x: (x[0][0], x[0][1] is not None,x[0][1] or 0,x[0][2])):
        predicted = 2501+OFFSETS[(target-10000)//100]
        residual = [r["pwm_counts"]*r["vdd_mv"]/5080-predicted for r in rr]
        errors = [r["out_mv"]-target for r in rr]
        result.append(dict(target_mv=target,temp_bin_c=temp,current_bin_ma=ma,
            samples=len(rr),pwm_residual_median=round(median(residual),2),
            pwm_residual_min=round(min(residual),2),pwm_residual_max=round(max(residual),2),
            error_min_mv=min(errors),error_max_mv=max(errors)))
    return result

def correction_candidates(groups):
    """Static feedforward error at adjacent targets in matching T/I strata.
    No inference of dynamic stability or timing from HOLD points."""
    eligible = {(g["target_mv"],g["temp_bin_c"],g["current_bin_ma"]):g
                for g in groups if g["samples"] >= 30}
    errors = {k:[] for k in (0.25,0.5,0.75,1.0)}
    for (mv,temp,ma),a in eligible.items():
        b = eligible.get((mv+100,temp,ma))
        if not b:
            continue
        delta = OFFSETS[(mv+100-10000)//100]-OFFSETS[(mv-10000)//100]
        observed = delta+b["pwm_residual_median"]-a["pwm_residual_median"]
        for k,rr in errors.items():
            rr.append(abs(observed-round(delta*k)))
    return [dict(gain=k,pairs=len(rr),mean_abs_counts=round(mean(rr),2),
                 max_abs_counts=round(max(rr),2)) for k,rr in errors.items() if rr]

def calibration_point(samples, spec):
    start,end,amps = spec
    if not all(math.isfinite(x) for x in spec) or start < 0 or end <= start or amps < 0:
        raise ValueError("Reference window must have end > start, nonnegative DMM current")
    rr = [r for t,r in samples if start <= t <= end]
    if len(rr) < 30 or any(not healthy(r) or r.get("seq_gap") or r.get("remote_rx_error")
                          or r.get("mode") not in ("IDLE","HOLD")
                          or not isinstance(r.get("current_adc_sum"),int)
                          or not 0 < r["current_adc_sum"] < 4092 for r in rr):
        raise ValueError("Reference requires >=30 valid, stable, contiguous samples")
    if amps and any(r.get("mode") != "HOLD" for r in rr):
        raise ValueError("Nonzero current reference must be HOLD")
    raw = [r["current_adc_sum"] for r in rr]
    temp = [r["temp_mc"]/1000 for r in rr if isinstance(r.get("temp_mc"),int)]
    return dict(start=start,end=end,reference_a=amps,samples=len(raw),
                raw_mean=mean(raw),raw_pp=max(raw)-min(raw),
                temp_c=median(temp) if temp else None)

def calibrate(samples, fit, checks):
    if any(max(a[0],b[0]) <= min(a[1],b[1]) for a in fit for b in checks):
        raise ValueError("Fit and independent check windows must not overlap")
    pts = [calibration_point(samples,s) for s in fit]
    zero = [p["raw_mean"] for p in pts if p["reference_a"] == 0]
    loaded = [p for p in pts if p["reference_a"] > 0]
    if not zero or not loaded:
        raise ValueError("Need independent DMM reference at zero and at least one nonzero current")
    z = mean(zero)
    gain = sum(p["reference_a"]*(p["raw_mean"]-z) for p in loaded)/sum(p["reference_a"]**2 for p in loaded)
    if gain <= 0:
        raise ValueError("Invalid positive current slope; check wiring/reference")
    validation = [calibration_point(samples,s) for s in checks]
    for p in pts+validation:
        p["error_ma"] = round(1000*((p["raw_mean"]-z)/gain-p["reference_a"]),2)
    return dict(zero_sum=z,counts_per_amp=gain,fit=pts,independent_checks=validation,
                fit_range_a=[0,max(p["reference_a"] for p in pts)],
                note="Candidate calibration only. Independent checks and thermal/high-current qualification required.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("session",help="Full raw session JSONL or Export ZIP")
    p.add_argument("--fit",nargs=3,type=float,action="append",default=[],metavar=("START_S","END_S","DMM_A"))
    p.add_argument("--check",nargs=3,type=float,action="append",default=[],metavar=("START_S","END_S","DMM_A"))
    args = p.parse_args()
    samples = timeline(read_rows(args.session))
    groups = hold_summary(samples)
    result = dict(frames=len(samples),duration_s=round(samples[-1][0],3),hold_groups=groups,
        static_setpoint_candidates=correction_candidates(groups),
        faults=sum(not healthy(r) and r.get("fault") not in ("NONE",None) for _,r in samples),
        note="Map residuals describe observed HOLD values, not a certified startup margin. No MCU changes.")
    if args.fit or args.check:
        result["calibration"] = calibrate(samples,args.fit,args.check)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__ == "__main__":
    main()
