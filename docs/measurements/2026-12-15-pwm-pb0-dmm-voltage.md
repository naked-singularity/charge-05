# DMM voltage at PB0 during PWM — 15.12.2026
User measurements, 1kohm/2.2uF ceramic as last confirmed, 500Hz presumed unchanged. No new concurrent JSONL or series-current reference. Compare prior uninterrupted [PP retest](2026-12-15-pwm-pp-retest.md) and [DMM current reference](2026-12-15-pwm-500hz-dmm-reference.md). Using measured zero 2.53V and approximate installed sensitivity 104mV/A:
|Duty|PB0 DC V|Equivalent A|Prior ACS sample mean A|Prior DMM series A|
|---:|---:|---:|---:|---:|
|100|2.82|2.79|2.803|2.70|
|75|2.62|0.87|0.913|2.15|
|50|2.58|0.48|0.450|1.50|
|25|2.55|0.19|0.160|0.80|
|0|2.53|0|~0.012|0|
At two displayed decimal places, a 10mV increment is ~96mA. Equivalent PB0 currents agree approximately with earlier ADC sample means; supports low measured analog mean at PB0 and weighs against ADC sampling as sole cause. Not proof of defective ACS712 or RC, since comparisons are not simultaneous and meter PWM/DC response and actual current path remain unverified.
Next diagnostic: at unchanged passive voltage, one channel, 500Hz, OFF/50/100%, measure DC at ACS712 OUT (before 1kohm) and PB0 (after), both relative to ATtiny GND; measure ACS GND relative to ATtiny GND and ACS VCC relative to its local GND if OUT also low. Repeat series current on same branch at same conditions, with power off before moving meter leads to current socket. A linear RC should preserve settled DC mean. At 50%, if series current is again 1.5A, expected signal ~zero+0.156V (~2.686V for 2.53V zero); if OUT agrees but PB0 does not, inspect RC wiring/leakage/other loads, if both low inspect current path/sensor supply/ground and meter response. Scope would distinguish waveform and DC mean. Retain calibration, current guards, RC and frequency; no firmware changes or live emulator qualification.