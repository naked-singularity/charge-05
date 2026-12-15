# Passive ADC window diagnostic — 15.12.2026
Approved isolated experiment; current error and aliasing investigation, not a controller revision. Standalone `src/s72_adc_diag.c`, separate `platformio.adc-diag.ini` and `.pio/adc-diag-build/`. Main `src/s72.c`, `include/s72_uart.h` and `platformio.ini` restored byte-for-byte to 457a411. The former macro in the main firmware is removed. Standalone diagnostic disables FB output on PB1 (SOIC14 pin8) and all remote ARM/SET/profile/lease behavior; PB0/AIN11 pin9, UART, voltage calibration and existing voltage fault logic unchanged. No active current/voltage regulation in this diagnostic build. No battery/inverter; separate physical limits and supervision required.

Short sample remains four consecutive ADC readings using same mux/discard/restore. Long sample after the short sample captures repeated conversions for nominal 10ms using TCB0 at F_CPU/2, no output or interrupt, elapsed accumulated across 16-bit wraps; actual window duration, count, sum, min/max reported; capped at 512 samples and invalid conversion, saturation or out-of-window result faults. UART polling continues; window replaces the nominal 10ms idle delay after startup, no added delay in standard build. Time span measured against MCU oscillator, not independent instrument; no claim of exact uniform sampling or instantaneous peak protection. First/last sample apertures differ from timer window endpoints by conversion/poll overhead. Analog RC unchanged.

UART v5 sync A5 5E, 42 bytes: v4 base payload through byte28 (flag137, passive ACS/no remote), little endian uint32 sum, uint16 count/min/max/window_us, CRC8 over payload. Boot/fault invalid windows null. Decoder retains current_ma (short) and emits adc_diag_mean_ma/min_ma/max_ma, adc_diag_sum/count/min/max/window_us, adc_diag_valid. GUI status shows short and long; JSONL/ZIP retains all fields. Manual fixture only, one channel 500Hz 1–10s passive; existing guard plus diagnostic extrema, no auto/SET/BOTH. Requires updated decoder and remote on axon, GUI on workstation. No direct sensor waveform verification; initial macro-based diagnostic was physically exercised (see report below).

## Procedure
STOP, fixture OFF and disconnect load before build/upload; no battery/inverter. With stable supplies and known pin map, use existing approved UPDI procedure. From repo root on workstation:
```sh
git switch feature/axon-supervisor
git pull --ff-only
pio run -c platformio.adc-diag.ini
# Only after successful build and CI; supervised safe bench:
pio run -c platformio.adc-diag.ini -t upload
```
The separate config includes the same calibration flags; normal build artifacts are separate. Use `./monitor/run install-opi axon` for the existing delegated deployment. On axon update monitor/opi/uart_decode.py and uart_remote.py in /var/lib/charge05-monitor-code via existing approved deployment, restart charge05-fb-monitor.service with loads disconnected. Start updated ./monitor/run, New session, verify ADC DIAG label, PWM0, IDLE and valid count/window. Use passive output ~8.9V, A only, OFF 5s, 100% 10s, OFF 5s, 50% 10s, OFF 5s; export ZIP. Optional repeat B after OFF. Compare baseline-corrected 10ms mean to half same-run 100% current and short mean. If long mean correct and short biased, sampling bias supported; if both low, independent analog/current reference needed; not proof of hardware fault. Rollback ordinary `pio run -t upload`; updated host decodes normal v4. No changes to production thresholds or accepted regulator. CI builds both variants, host regression added; CI for extracted standalone source and its physical retest pending.

## Physical result (original diagnostic build bc80be0, before extraction)
Source user s72-20261215-094611-603604-20261215-094833-371.zip, read and computed from JSONL (raw archive not committed). 2335 frames over 141.243895s, all valid, no fault/seq gap, HOLD empty, configured500Hz, passive FB. Every diagnostic window 198 samples/10009us; all reported long means reproduce exactly from raw sum/count and unchanged calibration. First0.5s excluded from each contiguous fixture segment. Values A, population SD.

|Load|Duty|n|Short mean|Long mean|Short SD|Long SD|Mean VOUT V|
|---|---:|---:|---:|---:|---:|---:|---:|
|A|25|157|0.215554|0.213032|0.224780|0.002298|8.84849|
|A|50|156|0.511147|0.501090|0.462469|0.002649|8.78105|
|A|100|70|2.839943|2.840243|0.021271|0.019481|8.67803|
|B|25|156|0.167071|0.166026|0.165828|0.002361|8.86956|
|B|50|157|0.427146|0.421446|0.400229|0.002631|8.81409|
|B|100|73|2.517726|2.517205|0.017294|0.015177|8.69747|
OFF segment long means0.06132–0.06720A. At A50%, long SD improved ~175x, long mean still0.501A vs short0.511A; baseline-adjusted mean ~0.436A vs ideal ~1.388A based on same-run static2.840A and zero0.065A. B exhibits same qualitative discrepancy. Per-window long extrema at A50% minimum48mA, maxima1481–1528mA; at A100% minima2818mA or greater. Therefore burst/decimation alias explains oscillation but not the large mean discrepancy in this test; decoder arithmetic correct. Does not establish whether actual pulsed current, analog sensing/reference, or another ADC interaction is responsible. Independent same-branch current and analog waveform still absent. No further changes to hardware, measurement algorithm or calibration authorized. User directs immediate extraction of diagnostic into separate source; keep normal firmware unchanged, no new Git branch.

Follow-up: [raw ADC trace](adc-raw-trace.md) records individual conversion codes and timestamps, separate source/config; this window diagnostic remains unchanged.
