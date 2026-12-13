# Adaptive FB v3 — faster control and upper acquisition gap

13.12.2026: пользователь согласовал обновление после [измерений v2](../measurements/2026-12-13-s72-adaptive-v2-bench.md). Общая реализация в s72-uart и s72-autotest. Baseline v2: 60ed75b, 20 fast loops, 3 quiet acquisition samples. Не зарядная firmware.

- AUTO_TICKS=15 (~176ms по прошлой cadence 11.77ms), late-window прежние 5 fast loops (~59ms). ADC/fault checks каждый fast loop, hardware/PWM frequency, RC, calibration, target limits and fault latch unchanged.
- SETTLE_TICKS=4: acquisition first-to-last 45 fast loops vs 40 in v2 (4*15 vs 3*20 nominal count from control boundary). Same ENTER 25mV, EXIT 45mV, no early HOLD. UART settled count can now be 4; modes/protocol unchanged, no bridge reinstall needed.
- Upper low-response evidence remains eligible when 25<error<=45mV and not HOLD. Earned boost max 4 counts in this interval, 8 above 45mV. No new acceleration if already HOLD in hysteresis. Noise, instability, reversal and target changes invalidate evidence as before. No guarantee that load removal or a steep slope is captured by 59ms window; preserve fault logic and validate overshoot.
- Test durations rounded from original fast-loop budget: IDLE ceil(200/15)=14 (~2.47s), HOLD 1+ceil(780/15)=53 control samples (52 intervals, ~9.18s from first HOLD; v2 39*20 loops), timeout ceil(5200/15)=347 (~61.2s). No shortening because cadence increased. Existing report format/LED/button behavior. Первоначальный default 12V заменён на 13.5V по ADR-0040; only no load or rated load, reduce ceiling before build if required. Timeout still includes acquisition+dwell.
- Dynamic wait 10–20 loops, map/EEPROM and hardware changes postponed until measured 15-loop behavior. Current constraints and 22uF IN/10uF polymer OUT/330nF MCU unchanged.

Host: ADC exactness, original regressions adapted to four samples, upper gap/quiet reset and retained HOLD, autotest duration budgets, 24 synthetic acquisition cases with actual 15-loop model vs frozen 20-loop Auto v4, upper reachable/limit and shallow 26–45mV synthetic plant. Model peak cap 12100mV at 12V retained, not a safety proof. CI pending. Physical tests: no load then 450mA@12V, repeat test, compare raw/HOLD/summary, peak/PP and gaps. For upper range start no-load, only rated load; no battery/inverter, scope and independent safety open.

## CI and physical results

CI [49079860595](https://github.com/naked-singularity/charge-05/actions/runs/49079860595) on 31054f7 PASS: C regressions, 24+3 synthetic cases, 17 Python tests, links/shell, AVR. 12V synthetic 7.931–11.809s, max peak12093.1mV (v2 12059.8, larger overshoot in slow model). Upper limit 26.614s, reachable 7.050s, acquisition gap 16.744s. Main 3656B Flash/70B static SRAM, CAL LOCK 2394/70, auto12 4000/71, auto13.5 4018/71. [Artifact](https://github.com/naked-singularity/charge-05/actions/runs/49079860595/artifacts/16661582443) default auto12 at that historical commit. Initial CI 49079790826 failed host-only unsigned exponent, fixed without changing firmware. Stack not measured.

[Two automatic runs](../measurements/2026-12-13-s72-adaptive-v3-autotest.md) both DONE; loaded 13.5V 22.364s, no sampled fault/gap; no exact SHA of flashed image, full qualification open.

Superseded by [Adaptive v4](adaptive-fb-v4.md), v3 remains measured baseline. Default ceiling CI 49081427115 PASS.
