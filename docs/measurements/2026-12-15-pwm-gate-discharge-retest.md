# 500 Hz A/B retest — 2026-12-15
User supplied s72-20261215-091439-467724-20261215-091515-797.zip after discussion of parallel 1kohm G-S resistor. Actual hardware modification and channel(s) not explicitly confirmed; do not infer from log. 608 records over 36.313726s, no reported faults or seq gaps, HOLD sidecar empty. IDLE, configured 500Hz, one channel at a time, only 50% and OFF, no new 100% reference.
Analysis: exclude first two samples per contiguous segment for both archives. Compare prior s72-20261215-080349-464913-20261215-080448-868.zip.
| Test | n | Mean A | Min A | Max A | Population SD A | Mean VOUT V |
|---|---:|---:|---:|---:|---:|---:|
| Prior A 50% |166|0.5501|0.096|1.445|0.4657|8.7780|
| New A 50% |166|0.5443|0.096|1.421|0.4399|8.7778|
| New B 50% |167|0.4658|0.096|1.301|0.4013|8.8037|
OFF segment means 0.1044/0.1050/0.1033A. Prior A100% n166 mean2.8197A, not simultaneous. A50% mean change -1.1%, not substantial; B has no same-run full-load reference. Periodogram (mean sample intervals, no interpolation) A peak1.4096Hz, fs16.71347Hz, predicted abs(500-30fs)=1.4040Hz; B peak1.5015Hz, fs16.71617Hz, predicted1.4852Hz. Persistent alias-compatible oscillation. No independent current measurement, gate waveform or new static reference in archive. Cannot infer real average current or establish gate discharge change. If 1k modification confirmed, no evidence it substantially improves ACS readout; not proof switching is correct. Next confirm modification, compare same-branch DMM DC current and ACS OUT/PB0 DC at OFF/100/50%, fixed supply, supervised single channel; avoid calibration based on aliased samples. No firmware/design/frequency changes or live surrogate qualification.
