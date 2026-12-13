# 13.12.2026 — first guided one-strip load qualification, Rpar220k

Source user ZIP s72-20261213-215355-720338-20261213-220409-476.zip, CRC valid. Full session10456 frames. Rpar220k, Rlim470, R0=10k, recovery firmware assumed unchanged, no readback. Updated guided host software evident. First attempt 139 frames/8.077739s FAILED Unexpected load change: current rose to3200mA while still BASELINE/ADJUST (target12V, VOUT10143mV); consistent with load connected before prompt. Guard stopped test, not MCU fault. Second attempt DONE, 9697 frames/569.076184s, 19:54:30.363004–20:03:59.439188 UTC; all 12 LOAD_CONNECT/LOADED/DISCONNECT/UNLOADED events, four target levels, final STOP confirmed in full session, passive10202mV. No sampled FAULT/LIMIT/RX/TX errors or sequence gaps in successful run. No independent current/voltage/temperature measurement supplied; NTC unavailable.

| Target V | Worst connect sag mV | Worst disconnect overshoot mV | Peak I mA (connect/loaded) | Mean loaded HOLD I mA | Loaded HOLD VOUT range mV |
|---:|---:|---:|---:|---:|---:|
|12.0|-103|+59|3725|3338|11954–11984|
|13.0|-95|+69|3749|3475|12966–12998|
|13.5|-91|+70|3881|3571|13469–13500|
|14.2|-126|+93|4155|3717|14155–14206|

Extrema derived from interval min/max in CONNECT/LOADED and DISCONNECT/UNLOADED stage labels respectively, not oscilloscope peaks; current estimate above2.1A calibration range extrapolated. Global power peak58.498W, voltage peak14293mV, VDD5079–5088mV. Current decreases as strips warm; actual cold/warm conditions not independently measured. At14.2V first cycle loaded HOLD mean3727mA, last3582mA, PWM2714 constant; others mean3700/3713mA, PWM2713. 8792 HOLD,848 ADJUST,57 IDLE; 23 HOLD frames outside±45mV (10 CONNECT,11 DISCONNECT,1 LOADED,1 UNLOADED), range−121..+67mV, largely during switching prior to regulator reacting; continuous qualifying dwell achieved on all cycles. 23 completed REHOLD, maximum1.937018s; one switching event did not require reacquisition. 12V initial HOLD11.733748s; first HOLD13/13.5/14.2V3.395142/2.806426/2.924111s.

Compare earlier simplified v5 Rlim2.2k/Rpar1030k regression (~2.4A at12V/~3A at13V): worst sag/overshoot−265/+260mV and−378/+429mV, worst connect recovery4.160/4.863s. Now materially smaller excursions despite higher estimated current; different load and thermal conditions, no matched A/B and no isolated causal attribution. Consistent with improved FB headroom/local response, not proof of a particular mechanism. No need for controller changes based on this run.

Stage4 one-strip subtest accepted; two-strip and thermal remain pending. User already conducting second run. Two cold strips could exceed6A guard (one reached4.155A); independently limit current and respect load ratings; do not disable guard or raise current limit merely to pass. If stops on current, record actual envelope and reassess. Host guard is diagnostic, not fast protection. No firmware/threshold changes or new CI run. No battery/inverter.
