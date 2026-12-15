# Passive ADC window diagnostic — 15.12.2026
Approved isolated experiment; current error and aliasing investigation, not a controller revision. Same sole PlatformIO environment s72-uart, default build unchanged. Explicit opt-in macro S72_ADC_DIAG disables FB output on PB1 (SOIC14 pin8) and all remote ARM/SET/profile/lease behavior; PB0/AIN11 pin9, UART, voltage calibration and existing voltage fault logic unchanged. No active current/voltage regulation in this diagnostic build. No battery/inverter; separate physical limits and supervision required.

Short sample remains four consecutive ADC readings using same mux/discard/restore. Long sample after the short sample captures repeated conversions for nominal 10ms using TCB0 at F_CPU/2, no output or interrupt, elapsed accumulated across 16-bit wraps; actual window duration, count, sum, min/max reported; capped at 512 samples and invalid conversion, saturation or out-of-window result faults. UART polling continues; window replaces the nominal 10ms idle delay after startup, no added delay in standard build. Time span measured against MCU oscillator, not independent instrument; no claim of exact uniform sampling or instantaneous peak protection. First/last sample apertures differ from timer window endpoints by conversion/poll overhead. Analog RC unchanged.

UART v5 sync A5 5E, 42 bytes: v4 base payload through byte28 (flag137, passive ACS/no remote), little endian uint32 sum, uint16 count/min/max/window_us, CRC8 over payload. Boot/fault invalid windows null. Decoder retains current_ma (short) and emits adc_diag_mean_ma/min_ma/max_ma, adc_diag_sum/count/min/max/window_us, adc_diag_valid. GUI status shows short and long; JSONL/ZIP retains all fields. Manual fixture only, one channel 500Hz 1–10s passive; existing guard plus diagnostic extrema, no auto/SET/BOTH. Requires updated decoder and remote on axon, GUI on workstation. No actual sensor waveform or hardware verification.

## Procedure
STOP, fixture OFF and disconnect load before build/upload; no battery/inverter. With stable supplies and known pin map, use existing approved UPDI procedure. From repo root on workstation:
```sh
git switch feature/axon-supervisor
git pull --ff-only
PLATFORMIO_BUILD_FLAGS="-DS72_ADC_DIAG=1" pio run -e s72-uart
# Only after successful build and CI; supervised safe bench:
PLATFORMIO_BUILD_FLAGS="-DS72_ADC_DIAG=1" pio run -e s72-uart -t upload
```
PlatformIO appends env build flags; verify calibration still present. On axon update monitor/opi/uart_decode.py and uart_remote.py in /var/lib/charge05-monitor-code via existing approved deployment, restart charge05-fb-monitor.service with loads disconnected. Start updated ./monitor/run, New session, verify ADC DIAG label, PWM0, IDLE and valid count/window. Use passive output ~8.9V, A only, OFF 5s, 100% 10s, OFF 5s, 50% 10s, OFF 5s; export ZIP. Optional repeat B after OFF. Compare baseline-corrected 10ms mean to half same-run 100% current and short mean. If long mean correct and short biased, sampling bias supported; if both low, independent analog/current reference needed; not proof of hardware fault. Rollback ordinary pio run -e s72-uart -t upload with PLATFORMIO_BUILD_FLAGS unset; updated host decodes normal v4. No changes to production thresholds or accepted regulator. CI builds both variants, host regression added; CI and physical tests pending.
