# 13.12.2026 — clean full host autotest to 14.5V after UART contact check

User archive s72-20261213-195306-268445-20261213-200915-775.zip directly analyzed. Same recording ID as earlier 12.1V and 13.5V reports; full extended session 16533 unique frames from 17:53:06.270800 to 18:09:15.641737 UTC, all seq_gap=0 and remote_rx_error=false. Earlier test subsets already documented, not counted again. New 14.5V auto subset exactly matched 6109 session timestamps; firmware presumed recovery e542f10, no readback. User previously confirmed common GND bus for C945 emitter and contacts checked/reconnected. No new wiring reported.

New auto DONE, 18:03:13.729776–18:09:11.591269 UTC, 357.861493s, 31 stages (28 active HOLDs + 3 passive). Mode counts 4424 HOLD,1551 ADJUST,134 IDLE. No REHOLD, sampled FAULT/LIMIT, sequence gaps, RX flags or host write errors. Host TX count3048→4091 within subset, 1043 increment (not per-packet MCU acknowledgments). Last auto row STOPPING with PWM0; final session row IDLE, remote_armed=false, PWM0 confirmed, OUT9946mV.

## HOLD and transitions
All 28 stages have 158 HOLD frames, constant PWM throughout each. All 4424 HOLD frames within ±45mV, error mean−22.929mV, SD8.742mV, min−41/max+11mV. 4396 adjacent same-target same-PWM HOLD pairs: max absolute adjacent OUT delta28mV; interval span p95 17mV overall and10mV at targets≤12.8V. Max interval span31mV. Whole auto max sampled OUT14495mV, max reported interval OUT14502mV; max positive sampled target error26mV, interval overshoot27mV. No large fixed-PWM deviations comparable to previous failed runs. VDD5080–5091mV.

12V starts: 7.975774/7.977579/8.035080s, PWM2614 each, HOLD mean11977.2/11978.4/11977.1mV. 12.1–14.5V first HOLD times 2.102338/1.632295/2.161542/2.865511/1.691350/2.454426/2.160177/1.694978/2.806741/1.808678/1.749620/1.749379/1.808577/2.219158/1.984068/1.984527/2.688275/2.513379/2.453886/2.629505/3.686421/3.452023/4.039343/3.276422/9.149137s.

| Target V | First HOLD s | HOLD min/mean/max mV | PWM |
|---:|---:|---:|---:|
|13.6|1.985|13578/13588.7/13597|2713|
|13.7|2.688|13691/13691.2/13696|2722|
|13.8|2.513|13778/13787.4/13796|2731|
|13.9|2.454|13873/13875.1/13887|2741|
|14.0|2.630|13973/13975.8/14000|2752|
|14.1|3.686|14074/14077.7/14093|2765|
|14.2|3.452|14175/14176.8/14203|2779|
|14.3|4.039|14272/14276.5/14290|2803|
|14.4|3.276|14373/14376.1/14382|2857|
|14.5|9.149|14468/14473.4/14486|3036|

Compare prior on-MCU 14.5V auto at17:50: 351.052s, 28 HOLDs, 14.5V HOLD7.033s, mean14476.75mV, range14468–14480mV, PWM3085. New run +6.81s overall (+1.94%), final step +2.12s, final mean−3.35mV, final PWM−49 counts; similar practical unloaded stability, altered duty transfer characteristic not proven temperature or wiring effect. Last step needs +179 counts vs preceding +54, consistent with reduced incremental actuator gain near ceiling; no evidence of digital PWM saturation. No controlled A/B, temperature sensor disconnected.

ACS estimated mean−10.10mA, min−179/max+179mA, abs p95=36mA, p99=48mA, 86/6109 frames >36mA absolute (1.41%; repeated samples possible). Same rate as previous clean 13.5V trial (1.44%); residual current-channel issue not resolved. Layout hypothesis remains unverified, user does not intend to rearrange now.

Two consecutive clean host runs (13.5 and14.5V) together 9990 auto frames, 7268 HOLD, 46 active HOLDs, zero REHOLD/errors/gaps/fault/LIMIT. Supports retaining present regulator and UART configuration for supervised unloaded bench tests. No new implementation/CI. No independent DMM/scope record, no long dwell, disconnect lease, loaded upper range or battery qualification. 14.5V exceeds original PSU specified adjustment range; not rated operation. Next prioritize safe 12V lease disconnect test, normal-range loads and current measurement qualification before CC/CV. Do not infer the exact prior contact problem resolved permanently.
