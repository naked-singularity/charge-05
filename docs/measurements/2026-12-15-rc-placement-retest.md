# RC placement retest — 2026-12-15
User reports capacitor moved to correct position (PB0 side of 1k series resistor, to GND) and component negative rail to PSU VOUT− difference 0.02V, unchanged with PWM; DMM bandwidth, local ACS-to-MCU ground difference and exact moment of wiring change not recorded. Source s72-20261215-102945-066546-20261215-104511-263.zip, directly read in runtime, 5209 v6 frames including previous test and long idle. Four LOW/invalid frames at 08:41:57 UTC (7889mV), then restart seq0 08:43:43; likely power interruption during intervention, reason not independently established. Post-restart all 559 frames valid, no within-run gaps or fault. Compare original and post-restart settled segments, excluding first3 frames of each and first MUX conversion. Time UTC, output/current ADC equivalents, not independent true current:
| Phase | A duty | frames | mean A | min A | max A | Vout V |
|---|---:|---:|---:|---:|---:|---:|
| before |0|various|~0.053|0.048|0.096|8.92|
| before |100|61|2.824|2.770|2.913|8.674|
| before |50|61|0.491|0.048|1.481|8.784|
| after |0|various|~0.021|0|0.048|8.92|
| after |100 early|20|2.818|2.770|2.866|8.676|
| after |50|61|0.451|0|1.433|8.777|
| after |25|61|0.165|0|0.860|8.842|
| after |75|61|0.896|0|2.054|8.725|
| after |100 late|61|2.685|2.627|2.770|8.688|
Baseline-corrected 50% mean ~0.438 vs0.430A, no material improvement. Median rising slope (7-point fit before local drop >=5 ADC counts, preceding4 not higher) before50%1.238A/ms (48 peaks), after50%1.237 (50), after25%1.240 (45), after75%1.224 (44). Peak increases with duty; same nearly linear slope. Actual capacitor value, connectivity and signal phase not independently verified. Fixed 20mV ground offset could shift current by ~0.19A if directly added to sensor signal; cannot explain duty-dependent waveform alone; DMM cannot exclude transient ground bounce. Prioritize independent same-branch series DC current at OFF/100/50 while recording; then ACS OUT and PB0 DC to same MCU ground and voltage across series resistor; if actual current agrees with ideal but sensor low, verify local ACS VCC/GND vs MCU and RC continuity/nominals power-off. If true current also low, verify VGS static at100% and EN duty at input, then dynamic waveform. No hardware, firmware, thresholds, configuration or calibration changes by assistant. No battery/inverter. 
