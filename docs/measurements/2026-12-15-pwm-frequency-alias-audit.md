# PWM frequency / alias audit — 2026-12-15

Source user ZIP s72-20261215-080349-464913-20261215-080448-868.zip (CRC valid; raw data not committed). 994 records, 59.415810 s between first/last timestamps, 993 intervals, 16.7127 Hz mean cadence, median spacing 59.840 ms; no recorded faults or sequence gaps. All IDLE, target0, FB PWM0, fixture_hz500. Channel A only. Exclude first two records per contiguous segment.

| Fixture duty | Records | Mean A | Min A | Max A |
|---:|---:|---:|---:|---:|
| 100 | 168 | 2.820 | 2.770 | 2.913 |
| 50 | 168 | 0.550 | 0.096 | 1.445 |
| 25 | 168 | 0.268 | 0.096 | 0.836 |

OFF means 0.100..0.126A by segment, nonzero baseline (do not silently recalibrate). Periodogram of current using mean segment cadence: 50% dominant 1.41 Hz, 25% dominant 1.31 Hz. Expected alias abs(500 - 30*16.7127) = 1.38 Hz. Strongly consistent with 500Hz PWM sampled asynchronously, not proof of actual pin frequency. 4 consecutive current conversions per fast loop (~12ms), UART every 5 loops (~60ms); NTC every 10 loops may contribute alternating phase. A periodic trace does not identify carrier uniquely. Aliasing alone is insufficient to explain earlier low settled DMM voltage at ACS OUT/PB0 or the large mean discrepancy versus nonconcurrent DMM series measurements. RC 1k/2.2uF nominal tau2.2ms; ideal 2.8A rectangular current at 500Hz/50% gives 1.09..1.71A after settling, mean1.4A, incompatible with observed near-zero samples if assumptions hold. Do not conflate graph alias, analog mean discrepancy, and actual actuator waveform.

## Source audit
Reviewed feature/axon-supervisor at 8eab20c77360ba933f3bc0a726d54c141c4a2d60. monitor/scripts/charge05-pwm0 sets period 10000000/2000000/1000000 ns for 100/500/1000Hz. Valid period before duty, disabled before period changes, duty0 before enabling; monitor/opi/load_fixture.py reads configured period and writes integer period*duty//100. No decimal order or conversion error found. Linux PWM sysfs period/duty are ns; state readback reports requested rather than independently measured waveform. Mainline pwm-sun4i.c H3 supports prescaler bypass: at 24MHz/500Hz 48000 cycles fits 16bit, duty50%=24000 cycles. Actual deployed kernel, clock, registers and electrical output unverified. Separate AVR FB timer is unrelated to fixture frequency.

References: https://github.com/torvalds/linux/blob/master/Documentation/driver-api/pwm.rst ; https://github.com/torvalds/linux/blob/master/drivers/pwm/pwm-sun4i.c .

## Next physical check
With power load disconnected and supervised fixture, verify PWM0 PA5 and EN waveform using frequency meter/scope or spare input GPIO edge timestamps (only verified 3.3V GPIO, no gate/12V signal). 500Hz should give 2ms periods; 50% high1ms. Check VGS waveform separately, particularly slow discharge through 10k when L298N EN disables bridge (high impedance). Read live sysfs period/duty/enable/polarity and clock/kernel, not just cached fixture_hz. If carrier is valid, compare simultaneous same-branch series current and ACS OUT/PB0 DC averages; investigate sensor path/ground/supply and switching dynamics, then design averaging only after evidence. Discrete 0/100% tests can continue within existing supervised scope; do not qualify fractional PWM CC/CP, tail or physical coulomb count. No actual battery, no change to firmware/frequency/calibration/thresholds. No hardware action or firmware tests performed; offline ZIP analysis and source review only.
