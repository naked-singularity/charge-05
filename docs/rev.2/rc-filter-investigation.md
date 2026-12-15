# ACS712 RC-filter anomaly — standalone investigation dossier

Status: experimental localization confirmed 2026-12-15; physical cause not established; deferred at user request. Working device takes priority. All numerical evidence below comes from existing recorded bench reports, not a new test. Raw ZIPs were supplied in chat and are not committed (AGENTS.md); filenames in source reports identify them. Do not treat this dossier as production qualification.

## Configuration and chronology

- ACS712-20A, OUT to ATtiny404 PB0/AIN11 (SOIC-14 pin 9), nominal 1k series resistor and external ceramic 225 (2.2uF), common reference ground. Orange Pi PA5 carrier measured ~500.018Hz, 50.0235% on GPIO; exact gate/analog phase not simultaneously measured. FB output passive in diagnostics. L298N gate driver and UF3205L, one heating strip at a time, ~8.7–8.9V.
- Early short ADC averages severely underestimated PWM current; DMM at A50% ~1.5A vs ADC ~0.45–0.55A. Continuous 198-conversion / 10ms diagnostic preserved the low mean (~0.501A) while greatly reducing variance; aliasing was real but not the cause of mean deficit.
- v6 sampled 40 raw conversions at ~60us intervals, first post-MUX retained separately. Sawtooth ramp and reset observed in individual samples; A/B slopes ~1.25/1.26A/ms. Additional 1k parallel G-S on A did not eliminate anomaly.
- User reported moving capacitor from OUT to ADC side of 1k: same sawtooth and corrected A50 mean ~0.430A. ACS OUT measured 2.53/2.58V at OFF/50%, VCC 5.07V, ACS–MCU GND differential 1.5mV at both; component ground to VOUT− ~20mV. These are DC meter readings, not dynamic waveforms.
- User then explicitly confirmed removing only external 225. Same v6, same configured 500Hz, rectangular full-current pulses restored. A50 full-period corrected mean 1.538A, A25 .852A; static 2.758A, earlier DMM ~1.50/.80A. Subsequent A/B tests with capacitor absent and extra1k removed: A/B 50% means 1.530/1.350A, static2.755/2.435A; normalized 55.53/55.45%. No demonstrated causal advantage of added gate resistor. No deliberate reinsertion after removal; exact physical topology and component values were not independently verified.

## Quantitative constraints

With ideal unloaded linear RC, tau=1k*2.2uF=2.2ms, fc=72.3Hz. For a periodic rectangular signal of amplitude2.797A, T=2ms, D=duty:
- Imax=I*(1-exp(-D*T/tau))/(1-exp(-T/tau)); Imin=Imax*exp(-(1-D)*T/tau); Imean=I*D.
- At 25%: min .482, max .952, mean .699A. At 50%: 1.086,1.711,1.399A. At 75%:1.845,2.315,2.098A. Periodic linear RC preserves mean; no near-zero reset at50/75%.
- Measured after capacitor relocation, baseline-corrected means .144/.430/.875A, peaks .839/1.412/2.033A at25/50/75%. Rise slopes ~1.24A/ms; apparent fall tau ~37–40us, return to baseline ~182us. Global peak increments .573/.621A per 0.5ms more ON. Peak proximity to I*D at50/75% is not precise universal mapping (25% ~20% high); slope and period are coincidentally near I_full/T.
- For 104mV/A, observed rise ~.129V/ms; at genuine2.2uF this implies ~.284mA. Sample 541->519 in61us at stable5.07V implies ~109mV fall, ~3.9mA. For genuine 1k/2.2uF, even setting OUT=0V from 2.68V gives only ~73mV drop in61us. A normal ACS output step produces far less. Therefore a different effective circuit, driven capacitor reference, or voltage/reference measurement effect is required if nominal components and readings are accurate. Apparent tau is not direct scope measurement.
- A reconstructed ramp plus rapid exponential reset, with measured peak and slope, reproduces means .159/.430/.874A (observed .144/.430/.875); it is a descriptive fit, not proof of a particular physical mechanism.

## Hypotheses and limits

Excluded as sole cause: host math/rounding, UART decimation, ordinary aliasing, constant ADC gain/offset, normal symmetric linear RC. Repeated same-channel raw captures weaken MUX-settling artifact. Correct PA5 carrier does not prove exact EN/VGS duty. G-S change and capacitor removal strongly weaken a MOSFET-only cause. DC ground/power readings weaken stable DC offset/supply explanations, not brief transients.
Remaining: unexpected R/C topology or effective value; nonlinear discharge path or moving return; ACS output-buffer instability/overload or defective module, combined with actual topology; dynamic VDD/ground/reference changes. Normal ADC S/H alone weak given 1k source and repeated AIN11. Component capacitance derating or ordinary leakage alone cannot explain strong asymmetric reset and low mean. No confirmed defective capacitor, clone, damaged ADC or exact clamp.
Allegro ACS712 direct OUT capacitance max10nF (2.2uF directly is 220x), FILTER internal 1.7k, nominal 80kHz/3.5us with specified1nF. Series 1k changes direct capacitive loading; initial wrong placement followed by no improvement after relocation prevents attributing all evidence to direct OUT capacitance alone. Sources: [ACS712 datasheet rev22](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf), [ATtiny202/204/402/404/406 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/ATtiny202-204-402-404-406-DataSheet-DS40002318A.pdf). See detailed source notes in [hypotheses](pwm-ramp-hypotheses.md).

## Deferred investigation and present disposition

Leave external 225 absent and 1k series retained. Keep existing module VCC bypass/FILTER components. Digital mean acquisition is candidate; separate short CC/CP input and observed peak, not guaranteed instantaneous protection. Do not insert a large analog averaging capacitor to force average; if noise later justifies it, evaluate small 1–10nF after series1k and requalify step response, calibration and fault timing. FILTER pin6 is available per datasheet; verify actual module before modification.
If investigation resumes: first power off, check actual R, C, continuity and reference node; scope OUT and PB0 relative to local ground, VDD and PWM phase together with appropriate isolated/safe references on low-voltage secondary only. Compare same load and independent series DC current with/without capacitor; no battery or inverter, no unsupervised tests. Repeat only if worthwhile; do not conflate evidence with separate firmware timing fault.

## Evidence index

- [Original raw A/B with capacitor](../measurements/2026-12-15-adc-raw-ab.md)
- [DC measurements and capacitor placement](../measurements/2026-12-15-rc-placement-retest.md)
- [Detailed hypotheses and calculations](pwm-ramp-hypotheses.md)
- [Raw diagnostic method](adc-raw-trace.md)
- [Rectangular recovery, intervention confirmed](../measurements/2026-12-15-rectangular-current-retest.md)
- [A/B comparison after removal](../measurements/2026-12-15-rectangular-ab-resistor-retest.md)
- [Final same-channel comparison](../measurements/2026-12-15-gate-resistor-removal-final.md)
- [Original short-measurement autotest](../measurements/2026-12-15-pwm-autotest-baseline.md)
- [Frequency diagnostic, unused for final recovery](adc-frequency-experiment.md)
- [Digital mean candidate](current-mean-acquisition.md)
