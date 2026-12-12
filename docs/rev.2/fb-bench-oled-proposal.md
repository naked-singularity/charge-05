# OLED diagnostics for the S72 FB bench (2026-12-12)

Status: proposed, not implemented or hardware verified. Based on ADR-0028, Auto v4, and [load-step observations](../measurements/2026-12-11-s72-10k-validation.md). No production pinout, BOM, controller algorithm, calibration or safety threshold change.

## Wiring and initial check

Assumed module: 0.91-inch 128x32 I2C OLED, likely SSD1306; controller, module supply rating, pull-up rail and address must be confirmed on the actual module. ATtiny404 SOIC14: PB1 pin8 SDA, PB0 pin9 SCL, pin14 GND/RET, pin1 +5V only if the module is rated for 5V supply and bus levels. For a 3.3V-only module use appropriate supply and bidirectional level translation. Check onboard pull-ups; add 4.7k each only as required, to the compatible bus rail. Local 100nF bypass if absent. Connect with power off. Start 100kHz; probe 7-bit 0x3C/0x3D. Existing PB3 pin6 PWM, PA1 pin11 ADC, PA2 pin12 LED, PA3 pin13 touch and PA0 pin10 UPDI unchanged. First test standalone with LRS/ADJ/sense disconnected and regulated 5V; no battery/inverter. Then compare ADC and DMM before/after enabling OLED.

## Proposed screens (illustrative, not measured)
- Main: VOUT, target, signed error VOUT-target, duty percent, IDLE/RAISE/LOWER/HOLD/MAX LIMIT/MIN LIMIT/MANUAL/fault.
- FB: PWM command 0..4096, signed last step, remaining command headroom, estimated VGS, actual controller period. With 10k/10k and nominal 5V, VGS_est=VDD*duty/8192. Estimate is not a measurement and is not necessarily instantaneous (RC tau 50ms).
- Stability: measured ADC min/max/p-p over 10s, number of duty changes, number of out-of-band samples, fraction of time in HOLD. ADC 16 samples, 47k/10k, VDDREF, ~27.9mV/raw count at 5V; average can improve resolution but not guaranteed accuracy. Not switching ripple.
- Load steps: retain sampled min/max, max positive/negative deviation, time from disturbance to reacquired HOLD, time at duty bounds and maximum duty. On fault capture last valid ADC/VOUT, triggering sample or ADC error, pre-fault duty and reason before code clears duty/target. Current v4 stops ADC after latch; do not display zero as measured output. Recovery needs a defined start and end; mark ongoing, unavailable or timed out correctly. Reset statistics on new target or explicit diagnostic action.

## Implementation constraints
ATtiny404 4KiB flash, 256B SRAM; 512B full 128x32 framebuffer impossible. Stream glyphs directly from flash to SSD1306 GDDRAM, no full framebuffer or float printf, fixed-width integer formatting; small buffers or none. Prefer static field positions, update changed fields at 2–4Hz, bounded I2C transfers with error/timeout/NACK handling. Full 512B transfer at 100kHz needs at least 46ms plus addressing/commands, too long for current nominal 10ms delay plus ADC fast loop. Split transfers into short chunks and preserve control/fault checks and touch timing; verify actual scheduling using hardware timer or measured timestamps, not assumed 10/200ms. No display dependency for PWM or protection. Keep v4 standalone known-good build; separate optional OLED build, use -DBENCH_AUTO=1 -DGATE_PULLDOWN_KOHM=10 and measured VREF_MV. Keep existing touch semantics (short target increment, long PWM/target reset); use automatic screen cycling or a fixed main page initially, no new UI gesture changing regulation. No new hardware or software protection claimed.

## Next measurements
Priority: target 13V, load steps 0/3.5/7A within 100W and existing limits, compare PSU terminals and load voltage, verify duty at 7A; record VDD, VGS, VDS and ADJ with DMM externally. OLED cannot currently measure these nodes, current, temperature, or load power. Estimate VGS only, label it as such. Compare timing and stability OLED off/on; fault injection only on safe isolated bench; check unplug/stuck bus behavior, boot/reset and memory/stack margin, AVR build and host tests. Preserve 8V low/13.8V trip, 12–13.5V target and 25/45mV windows. No battery before qualification; no weakening OVP or changing Rlim. DMM/ADC cannot capture fast overshoot, use scope on safe secondary if available. Existing load-step observations are not independent safety evidence.

Sources: [ATtiny404](https://www.microchip.com/en-us/product/ATTINY404), [ADR-0021](../decisions/0021-rev2-hardware-i2c-pinout.md), [ADR-0028](../decisions/0028-rev2-direct-s72-fb-baseline.md), [s72.c](../../experiments/rev2-fb-bench/s72.c). No firmware edited, compiled, flashed or hardware tested for this proposal.

## Superseded
2026-12-12: user accepted event/manual page switching only, two real ADC sense points and a separate button. See [implementation and wiring](fb-bench-oled.md); this proposal is historical.
