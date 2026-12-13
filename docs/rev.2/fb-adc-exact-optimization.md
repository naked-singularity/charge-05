# Exact ADC arithmetic optimization (isolated experiment)

14.12.2026. User approved proceeding with ADC optimization while prior 14.5V autotest is in progress; do not record its physical result until reported. Work only on feature/uart-lean-v3, merge into rev-2/main only by explicit permission. Starting checked build 85ed20c: 3524B Flash, 69B static SRAM; working rev-2 3916B/75B.

## Arithmetic candidate

Commit 6b4e46c: retain sample counts, reference/ADC configuration, mux/discard/restore, calibration coefficients, validity domains, all control and fault thresholds, UART wire v3 and STOP-only UI. No new modes or reduced measurement precision.

For n=ADC sum * VDD_mV, original base floor((45*n+90024)/180048). Cancel factor3 -> floor((15*n+30008)/60016); 60016=16*3751, so shift numerator right4 then divide by3751 is exactly identical. n<=90024000 and reduced numerator<=1350390008, fits uint32. Shared exact 32/16 unsigned division uses 16 quotient-bit iterations, requires 0<d<32768, with initial high word <d or saturating return65535. Both divisor call sites satisfy this; saturation of invalid INTREF results remains outside valid VDD4500..5500. No ADC calibration or rounding changes. No alteration of FB regulator itself. Lowering wall-clock arithmetic latency is possible but not measured on device.

## Checks

Commit 12c46ea extends existing ADC test to exhaustive 16369 raw sums *1001 VDD values =16385369 combinations per calibration configuration. Independently uses original 64-bit formula and checks calibrated output and fault decisions. All65536 INTREF codes checked against previous formula/invalid handling. Existing tests for calibration replay, reachability and frozen Adaptive v5 retained. CI49170230776 host regression, synthetic model, exact frozen v5 comparisons and UART regression passed; AVR size pending at time of this entry. No upload, merge, or hardware test for this candidate. Keep previous build for rollback. Do not change voltage range or control map in the ADC experiment; those are separate planned steps.
