# Mean128 current acquisition — physical passive PWM retest, 2026-12-15

Source user archive s72-20261215-130244-659131-20261215-130720-397.zip, read directly in runtime. Baseline comparison re-read s72-20261215-115329-744074-20261215-115806-047.zip. Test recording 4565 frames, 11:02:44.715277–11:07:20.346459 UTC (275.631182s), 37 stages completed, TEST_START/TEST_END, summary done and launch DONE/passive_off_confirmed true, empty HOLD. All frames IDLE, fault NONE, boot false, seq_gap0, remote_rx_error false, current_mean_valid true, acquisition mean128-10ms-v1, configured500Hz; all 4564 loop deltas5. VDD5079–5083mV; NTC estimate25.559–25.731C (not power device temperature). Max observed peak3104mA; no guarantee of instantaneous maximum. Same previously agreed passive fixture configuration (225 absent, original10k G-S both). No new independent current measurement, actual PWM phase/frequency trace or active FB/lease/STOP response measurement. Source identifies measurement extension, not binary hash. Current branch head at inspection 1697abc4d1c48db5b507a40f999b138c47e38131; firmware/decoder unchanged versus timing correction9bbc2ad, intervening GUI/graph/documentation changes preserved. CI49524211394 PASS.

## Method and per-stage data
Exclude first1s of each stage. Sample standard deviation (ddof=1), all currents mA; corrected mean subtract average of adjacent OFF stage means. Old corrected value computed from original short acquisition baseline, not simultaneous measurement. Mean128 field has nominal 9997us duration/128 conversions as encoded, not independently timed. OFF stage mean average37.520mA (old76.938mA); individual OFF means35.27–39.27mA, SD4.94–7.73mA. Offset change between sessions ~39mA; no dynamic zero calibration applied.
| Stage | Channel | Duty % | N | Short mean | Short SD | New mean | New SD | Corrected | Old corrected |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
|2|A|100|148|2832.07|35.44|2835.11|24.17|2799.1|2750.2|
|4|A|75|149|2254.71|995.67|2262.31|15.22|2225.0|2184.5|
|6|A|50|149|1565.69|1276.21|1575.36|13.79|1537.3|1487.4|
|8|A|25|149|932.62|1213.64|892.72|11.04|854.5|832.1|
|10|A|10|149|512.86|976.14|479.65|13.13|442.0|422.5|
|12|A|5|149|373.41|753.81|340.77|11.61|303.4|348.7|
|14|A|1|149|189.85|422.40|226.84|11.84|189.2|125.2|
|16|A|50|149|1581.23|1316.91|1601.45|14.89|1564.6|1571.6|
|18|A|100|149|2748.97|31.74|2753.73|19.63|2716.6|2676.9|
|20|B|100|149|2515.29|36.64|2514.03|21.24|2476.4|2444.6|
|22|B|75|149|2029.99|837.76|1997.79|14.70|1960.5|1940.5|
|24|B|50|149|1370.95|1149.44|1389.75|11.40|1351.3|1292.7|
|26|B|25|149|798.08|1065.13|787.44|11.28|749.9|786.2|
|28|B|10|149|424.13|791.02|419.61|11.39|382.5|454.5|
|30|B|5|149|295.66|648.89|297.90|11.86|259.9|161.0|
|32|B|1|149|181.00|383.34|195.99|11.60|158.5|156.4|
|34|B|50|149|1426.95|1173.64|1419.07|14.02|1380.9|1337.5|
|36|B|100|149|2452.28|31.97|2451.95|17.61|2413.4|2362.0|

At first 50% SD reduction same-run A92.5x/B100.8x; at 25–75% new SD11–15mA. First 50% corrected agrees with earlier v6 final resistor-removal report A1530/B1350mA to ~7/~1mA; different times, same ADC chain, not independent absolute accuracy. New corrected 100% thermal/time drift A−82.5mA (−2.95%)/B−63mA (−2.54%); repeat 50% +27.3/+29.6mA. New stage means monotonic at tested 1/5/10/25/50/75/100% on both channels, but 1% already ~189/159mA, not evidence that all lower nonzero currents are impossible. At 1% observed max3104/2770mA (A/B) despite low average, reinforcing need to qualify full-on envelope. No fixed duty compensation. Mean128 allows settled mean feedback in this low-voltage passive configuration. Caller must qualify zero reference only when physically unloaded, not auto-zero arbitrary connected battery current. Do not use mean as replacement for local short sample/limits; no change to calibration or protection thresholds.

## Timing and disposition
Total timestamp span / sum of loop increments: baseline11.961068ms, new12.078492ms (+0.117424ms/+0.982%). Median frame interval59.807/60.395ms; frame rates~16.72/16.56Hz. Timing derived from host receipt, not independent hardware clock or STOP latency. Mean acquisition passes physical passive A/B PWM gate at 500Hz and ~8.7–8.94V. Startup fault from previous build not reproduced in this test (recording starts after boot); all measured windows valid. Active-voltage regulator/lease/local button/STOP, independent absolute current, transition windows, high-voltage, thermal and BOTH envelope remain separate gates. Next: coordinated single-channel supervised closed-loop feedback test at passive voltage, after confirming STOP, fixture OFF on disconnect, local button and relevant watchdog response, preserving existing guards and independent limits. Do not activate automatic battery emulator until its adapter/guard contract and appropriate staged tests are agreed. No code, calibration or hardware changes by assistant in this analysis.
