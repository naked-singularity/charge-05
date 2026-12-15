# PWM peak-to-peak retest — 2026-12-15
Source s72-20261215-054855-375844-20261215-054957-177.zip, parsed directly: 1032 JSONL records,61.668s, empty HOLD sidecar, no seq gaps, faults or boot; passive channel A 500Hz. Exclude first two frames per contiguous duty segment.
|Duty|Frames total|Mean A|Min A|Max A|PP A|
|---:|---:|---:|---:|---:|---:|
|100|168|2.803|2.758|2.901|0.143|
|75|168|0.913|0.012|1.994|1.982|
|50|168|0.450|0|1.373|1.373|
|25|167|0.160|-0.012|0.752|0.764|
OFF means 9–15mA. User observes PP resembles previous DMM mean at fractional duty; PP is max-min not average, and 100% demonstrates non-equivalence. No new simultaneous DMM readings. For nominal confirmed R=1kohm C=2.2uF, ideal 2.8A square wave 500Hz/50% predicts filtered range ~1.09..1.71A (mean1.4A), not 0..1.37A. Exact actual PWM waveform, analog filter integrity/effective capacitance and measurement chain remain unknown. Sampling phase alone does not explain near-zero if the expected linear filter operates. Compare DC voltage at ACS OUT and PB0 with zero-current baseline and simultaneous DMM in same load branch; verify physical RC connections with power off. Do not derive empirical current from PP or use it for CC/CP or battery charge integration. No firmware/frequency/threshold change.