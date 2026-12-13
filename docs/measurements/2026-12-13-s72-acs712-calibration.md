# S72: ACS712-20A, двухточечная диагностическая калибровка

13.12.2026. Пользователь выполнил пять согласованных испытаний с мультиметром одновременно в цепи нагрузки. DMM: 2.10A, 0.45A, 0.23A (резистор 50ohm/10W). Источник: s72-20261213-135057-808778.jsonl and -hold.jsonl, raw not committed. Стенд PB0/AIN11 (SOIC14 pin9), R=1k, proposed 2.2uF RC (факт установки и наличие параллельного 104 отдельно не подтверждены), module FILTER not altered as far as known; actual firmware SHA/temperature and DMM accuracy not recorded. 2760 frames, 161.719536s, median interval 58.616ms, all seq_gap=0, boot=0, fault=NONE, VDD5080–5089mV. Target 12V throughout. ADC sample repeats across frames (not independent measurements). First/last timestamps source UTC. Relative time in table; transition portions excluded; actual stable durations shorter than proposed 30s for some loads.

| Segment | Window s | frames | mean sum4 | mean nominal mA | nominal min/max mA | SD mA | calibrated mean A (unrounded fit) |
|---|---:|---:|---:|---:|---|---:|---:|
| Initial zero |0–7.9|135|2048.00000|24.000|24/24|0|0.000000|
| Gain 2.10A |21–36.2|259|2223.88417|2173.587|2138/2187|7.066|2.100000|
| Zero |40–69.7|507|2048.02170|24.282|24/37|1.896|0.000259|
| Check 0.45A |73–86.4|228|2087.83333|511.000|477/513|5.942|0.475597|
| Zero |90–119.8|508|2048.02756|24.358|24/37|2.130|0.000329|
| Check 0.23A |125–134.1|155|2068.19355|271.323|269/305|6.986|0.241104|
| Final zero |138–161.72|405|2048.03457|24.444|24/49|2.661|0.000413|

Calibration: Z=2048, G=(2223.884169884−2048)/2.10=83.75436661 sum counts/A. Implement rounded G=83.75, I_mA=round(1000*(sum4−2048)/83.75), signed. Effective sensitivity relative to nominal 5V ref 102.34mV/A, multiplicative correction 0.97714 vs nominal 81.84 counts/A. ADC LSB sum4 ≈11.94mA, not guaranteed resolution if samples identical. Independent mean errors +25.6mA and +11.1mA. Calibrated raw peak-to-peak 47.76mA large,35.82mA small,35.82mA resistor,23.88mA final zero. Final average zero drift 0.413mA, quantization and DMM uncertainty preclude precision claim at that scale. Comparison previous nominal SD18–22mA vs now ~2–7mA (initial zero constant; later zero SD1.9–2.7mA); hardware change contribution not proven independently. No need extra display EMA for current target (<0.05A pp on selected settled windows). Existing graphs EMA0.18s retained; raw preserved, no deadband.

Earlier non-simultaneous DMM value 2.25A vs present 2.10A, wiring/meter burden possible, load conditions may differ. No gain fit using those earlier values. User-confirmed simultaneous measurements sufficient for practical bench diagnostic qualification at observed ~0.23–2.10A, static only. 0.1A actual test absent; accuracy at high current, temperature, transient behavior and independent protection remain unverified. No additional microcontroller tests required just for this static calibration. Decoder coefficients apply only to installed S72 ACS712, not universal. JSONL current_adc_sum unchanged, current_ma and power_mw use corrected values for new records, current_calibrated=true and current_calibration_id=s72-acs712-20261213; older logs unchanged, v1/v2 legacy without ACS bit unchanged. Sentinel/boot/fault null preserved. Recalibrate on replacement; no firmware, ADC timing, voltage calibration, algorithm, hardware safety limits or protections changed. 

Deploy only decoder to axon and restart bridge service; before next load test verify corrected zero and one load. [Monitor instructions](../rev.2/acs712-bench-monitor.md). 
