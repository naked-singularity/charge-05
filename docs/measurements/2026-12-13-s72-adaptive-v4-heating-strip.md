# Adaptive v4: саморегулирующаяся нагревательная лента, 12V

13.12.2026. User supplied s72-20261213-140744-174085.jsonl and HOLD sidecar, raw not committed. One self-regulating strip per preceding test plan; actual switch timestamps, load temperature, DMM check and flashed SHA not supplied. Adaptive v4 inferred from session context. All 6391 frames target12000mV, ADC calibrated, current_calibrated=true and current_calibration_id=s72-acs712-20261213, confirming new decoder present in recorded data. 374.444588s duration, median frame interval58.600ms (min58.180/max58.999ms), loop delta5 for all 6390 intervals, zero seq_gap, boot, fault, frozen or LIMIT. VDD5080–5090mV. No external voltage/current reference in this run; use sampled ADC extrema, not scope peaks. Current above 2.10A is extrapolation of bench calibration. No temperature or independent protection qualification.

## Sequence
Relative source time t=0 at 2026-12-13T12:07:44.161137Z, already HOLD. First observed loaded frame t58.360752s: 3.296A, OUT11.615V, ADJUST. A brief 0.919A observation at t58.595–58.654s accompanies voltage movement, consistent with contact interruption but exact cause unknown. First observed PWM change t58.829786s (+12 counts, 469ms after first loaded frame); repeated bounded steps to2701; HOLD t61.584735s. First 45mV-band sample during initial irregular connection not sustained; last sample outside ±45mV at t60.119381s. REHOLD sidecar3.223983s. 
Warm drift: t177.784261s ADJUST at12.047V, PWM2701→2700→2699→2698, max interval12.061V in this region; HOLD t179.191034s, REHOLD1.406773s. No further PWM changes until disconnect.
First observed unloaded frame t336.462911s, I=0, OUT12.300V, mode still HOLD, duty2698. Next t336.521629s ADJUST and duty2688 (−10 counts), 58.718ms later. Duty2677 by t338.104522; HOLD t339.042334s, REHOLD2.520705s from ADJUST, 2.579423s from first unloaded frame. Last sample outside ±45mV t337.694192s (~1.231s after first unloaded frame). Actual switching can precede observations. Loaded duration278.102159s, not full five minutes. Post-removal record37.982s.

| Window (relative to connection unless noted) | Mean I A | Mean P W | Mean OUT V | sampled OUT min/max V | interval min/max V | PWM |
|---|---:|---:|---:|---|---|---|
| before connection (58.36s) |0.0001|0.001|11.97293|11.959/11.991|11.957/11.991|2677|
| 4–10s |3.174|38.047|11.98666|11.977/12.000|11.977/12.014|2701|
| 28–32s |2.941|35.342|12.01786|12.010/12.018|12.002/12.023|2701|
| 58–62s |2.813|33.811|12.01803|12.018/12.020|12.018/12.023|2701|
| 118–122s |2.735|32.876|12.01843|11.982/12.049|11.977/12.061|2698–2701|
| 178–182s |2.723|32.669|11.99725|11.997/12.002|11.996/12.002|2698|
| 238–242s |2.722|32.656|11.99700|11.997/11.997|11.997/12.002|2698|
| final 10s loaded |2.721|32.644|11.99745|11.997/12.007|11.997/12.007|2698|
| after removal +4s to end |0.000|0.000|11.98094|11.977/12.000|11.977/12.000|2677|

Max observed I3.296A (at sag), max sampled P39.063W (different frame), warm I2.721A, about −17.5% vs peak; cold settled mean3.174A, −14.3% to warm. Approximate integrated energy2.584Wh (trapezoid over telemetry, non-simultaneous analog samples). Warm current asymptotic around 2.72A after ~2min. Loaded HOLD before drift (t62–177.78s): OUT mean12.01872V, interval11.977–12.059, duty2701; after drift (t179.2–336.46s): mean11.99536V, interval11.977–12.014, duty2698. Full session 6269/6391 HOLD frames (98.09%, including unloaded periods), 122 ADJUST, exactly three REHOLD reports. Before and after zero estimates −12..+12mA; confirms deployment and plausible zero, not simultaneous independent high-current calibration.

## Conclusion and next step
12V single-strip dynamic/roughly 5-minute HOLD qualification adequate for next controller design discussion, not thermal or electrical safety certification. No need to repeat same test immediately. Load connection sampled −385mV, removal +300mV, both recover; compare previous 12V/2.25A −240/+225mV median REHOLD2.933/2.288s and 13V/2.8A −330/+377mV median8.684/4.224s. Different loads, no direct speed ranking. Existing downward response can already act in one frame, hence do not assume all removal latency is scheduler; optimize bounded recovery and correction steps under stable evidence, maintain ADC/fault cadence and thresholds, assess 13V separately. No need tighten HOLD hysteresis based on this log. Candidate v5 requires user approval, AVR size audit, host comparison plus repeated matched load steps. 13V prolonged HOLD with known rated load optional baseline; no 13V strip test absent voltage rating. Two parallel strips/5–7A, cold/warm loaded startup, scope peaks, temperature/production qualification remain separate. No battery/inverter. No firmware, calibration or circuit changes.
