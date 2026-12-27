# CV-A2 — J2 closed, no-load and pulsed-load physical trials (2026-12-27)

## Provenance and limitations

Operator supplied two original monitor ZIP archives (not committed by repository policy):
- `s72-20261227-092947-370732-20261227-093019-589.zip` — `cv_closed_no_load`, 32.157 s, complete.
- `s72-20261227-093036-854794-20261227-093043-937.zip` — `cv_closed_load`, 7.011 s, terminated by existing 14.7 V diagnostic excursion guard.

These observations imply a physically connected CV/J2 trial, **not** satisfaction or retroactive approval of the prerequisites in [closed-loop-tests](../rev.2/analog-cc-cv/closed-loop-tests.md) and ADR-0064. Actual J2 position, independent protections, load current and commanded physical load state were not independently measured in the reports; operator should confirm those conditions before further powered work. No battery or inverter authorized. Installed hardware/firmware binary identity not independently verified; archive metadata and commands identify the reported test modes. Bridge timestamps mark receipt/commands, not exact ADC aperture or physical switching.

## No-load CV staircase (J2 connected per test context)

Report: `cv-1798356619588005088.summary.json`, `status=complete`, four ~8 s steps 12 -> 11 -> 13 -> 12 V; firmware command echo observed, but echo itself is not proof of physical response.

| Target V | Frames | Median V | Median minus target | Final 2 s mean range V | Descriptive settling to observed final envelope |
|---:|---:|---:|---:|---:|---:|
| 12.000 | 585 | 12.012 | +0.012 | 12.012–12.039 | 0.6772 s |
| 11.000 | 587 | 11.031 | +0.031 | 11.004–11.058 | 0.7045 s |
| 13.000 | 587 | 12.611 | −0.389 | 12.583–12.638 | 0.3746 s |
| 12.000 | 586 | 12.012 | +0.012 | 11.984–12.066 | 0.6365 s |

- At 11 and 12 V, reported medians are within +31 mV of commanded values; return to 12 V reproduces 12.012 V median. The 13 V target is **not reached**, by 389 mV; ceiling/headroom is a hypothesis, not established cause. Do not increase setpoint or force full drive to diagnose it.
- PA2 V_SET in first 12 V step 2162–2166 mV; last 12 V step reported 2161–2348 mV **across the entire step including the preceding 13 V transition**, so the latter is *not* an established steady-state ripple range. C10-open artifact is not reproduced in first steady 12 V step.
- The report's heuristic `sampled_sustained_oscillation_candidate` is true at 11, 13 and final 12 V; this is a quantization/aliasing-sensitive heuristic, **not** verified sustained oscillation. Descriptive settling times measure entry into an *observed final 2 s envelope*, not voltage accuracy or an acceptance threshold.
- No new CRC errors (initial/final 1/1), no new sequence gaps (0/0). Window extrema may include transitions: at 11 V, ADC max 12.393 V; at 13 V, max 12.692 V. Do not treat stage-wide extrema as settled amplitudes.
- Complete means command sequence completed, not hardware safety signoff; no independent DMM cross-check of actual PSU voltage in this pair of archives.

## Pulsed-load CV (J2 connected per test context)

Report: `cv-1798356643936370387.summary.json`, `status="existing 14.7 V diagnostic excursion guard"`, step 2 of planned 5. Initial unloaded 12 V period approximately 6 s: 440 frames, median 12.008 V, first-step measured means 12.008–12.035 V, ADC window extrema 11.981–12.090 V; final 2 s means 12.008–12.035 V. PA2 V_SET stayed at 2165 mV in the baseline report. No new CRC errors (1/1) or gaps (0/0).

At elapsed 6.012553 s the bridge issued 20% load duty command. The report recorded an echo of the 12 V CV target (firmware echo only). At elapsed 7.010724 s (~0.998 s later) the existing diagnostic excursion guard stopped the script, issued load OFF, and marked `physical_off_confirmed=false`; `physical_off_verified=false`, `psu_power_disconnected=false`. The intended 50% and unloading/recovery stages **did not execute**. This is not a complete or accepted transient trial.

The final offending telemetry frame in the original session JSONL reported approximately: PSU averaged output 12.035 V, 64-conversion ADC-window minimum 11.435 V, maximum **14.710 V**, span 3.275 V; PA2 V_SET ~2165 mV, CV_NEG ~2165 mV, VDD ~5039 mV. These are *sampled ADC readings*; the mean staying near 12 V does **not** establish absence of a short physical overvoltage. Conversely, the sampled maximum alone does **not** prove a real 14.710 V PSU output. ADC has blind intervals and bridge-receipt timestamps cannot align the maximum to the exact load edge. The separate session diagnostic summary's worst burst pp is not a substitute for this trigger frame. Investigate the discrepancy instead of relaxing/raising the existing guard.

## Interpretation and next decision

**Physically observed:** analog CV direction and no-load command tracking around 11–12 V, reproducible return to 12 V; 13 V plateau short of target; load test terminated soon after a 20% PWM load command on an extreme ADC sample. **Not established:** stability under dynamic load, accurate real transient peak/duration, sufficient upper-range actuator authority, actual physical fixture OFF, safe startup/reset/host-loss behavior, independent current/power limiting and output cutoff.

Competing explanations for the extreme sample: genuine switching/load-release overshoot or ringing, ADC/MUX/ground coupling, supply/measurement return disturbance, or acquisition artifact. The available 64-sample min/max is insufficient to distinguish them. No compensator or PI change is justified yet.

### Next minimal and safe sequence (proposal, NOT permission to energize)

1. **Physical safety gate before any repeat:** keep load disabled and PSU power physically isolated; confirm test wiring, J2/ADJ/RET/GND routing, fuse, independently bounded current/peak power, hardware overvoltage path, proven physical PSU/output cutoff and load OFF by measurement rather than GPIO command. Resolve the outstanding connected operation requirements in ADR-0064; software diagnostic stop is not a physical cutoff. Do not use battery/inverter or repeat the 20% transient unchanged.
2. **Offline correlate existing raw data first:** inspect frames around `load_command` and guard trigger, raw PSU ADC-window counts/min/max/mean, sequence and reference, PA2/PA3, CMD/ADJ/gate, ACS, known PWM phase fields and bridge time; identify how many consecutive frames/extrema exceed the guard and whether evidence exists for a sustained excursion. Evaluate guard triggering and telemetry parsing against originals. Record both positive and negative excursions; timestamps alone cannot prove causality or reconstruct an oscilloscope trace.
3. **Decide from offline evidence:** if artifacts likely, prepare a targeted passive/isolation ADC/ground check without energized PWM load; if a physical overshoot remains plausible, obtain an independently trustworthy fast voltage/peak measurement or validated hardware protection before repeating. No increase to guard threshold, no bypass of OVP, no live reset/power-cycle, no full-on/13 V headroom probing.
4. **Only after separate hardware release:** run the smallest uniquely informative, independently bounded load edge test with verified physical OFF and safe cutoff; correlate with a suitably fast independent instrument where available. Restore broader staircase/50% testing only after understanding the abnormal excursion and qualifying actual load cold peak/current.
5. Defer 13 V headroom/calibration investigation and PI compensation changes until the unsafe transient question is resolved; collect corroborating physical measurements before changing calibration or parts. Reuse previously passed 11–12 V no-load evidence rather than repeating entire tests without a defined reason.

Unfinished: hardware authorization/safety qualifications, original waveform identity, verified physical load disconnect, targeted transient diagnosis; **no code, firmware, schematic, calibration or limits changed** in this documentation entry.

## Offline frame correlation follow-up

Original load trial sidecar contains 513 frames, of which 73 follow the 20% command. Sequence 6345–6417. PSU mean min/median/max 11953/12008/12062 mV; V_SET constant 2165 mV, CV_NEG 2156–2170, CMD 615–655, gate 1811–1831, VDD 5039 throughout. Two exceptional positive maxima: seq6360 at +0.225 s (mean12062, min11790, max14682 mV) and seq6417 at +0.998 s (mean12035, min11435, max14710 mV). All other maxima <=12226 mV. Negative minima 11244 mV at +0.110 and +0.182 s. No evidence of sustained mean-output oscillation in this short interval; real short switching transients versus measurement coupling remain unresolved. Next proposed diagnostic is passive comparison with J2 open and independently qualified bounded load/cutoff, only after hardware release; compare raw PA7 extrema and load-phase correlation against connected evidence. No PI changes or guard relaxation. No new physical test performed.
