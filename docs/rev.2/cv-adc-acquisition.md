# CV-A2: PA2/PA3 acquisition diagnostics (2026-12-27)

## Evidence and scope

User reports CV-A2 assembled, J2 physically open throughout two successful polarity tests.
The reported peak-to-peak range **between averaged V_SET frames** was 207–450 mV.
The raw ZIPs are not present in this repository; these are user-reported observations,
not verified waveform amplitudes or independent measurements of the ADC reference.

| Point | DMM | Existing telemetry / calculation |
|---|---:|---:|
| VDD | 5.03–5.04 V | 5.039 V |
| PSU output | 10.200 V | 10.070 V |
| PA7/pin5 | 1804 mV | ~1816 mV |
| V_SET PA2/pin12 at 12 V equivalent | 2140 mV | 2164 mV calculated |

PSU telemetry is 130 mV low (−1.27%); PA7 telemetry is ~12 mV high (+0.67%).
Nominal divider 61/11 would convert DMM PA7 to 10.004 V; DMM apparent ratio is
10.200/1.804 ≈ 5.654, versus 5.545 nominal. Do not infer a new calibration from
these non-synchronized data. V_SET DMM is 24 mV below nominal (−1.1%).
Reference-compensated VDD agrees at the reported operating point. This does not
establish absolute ADC accuracy, nor distinguish sampling effects from ripple.
No change to hardware, C12/PI, PWM frequency, reference coefficient, divider
coefficient, limits, or command policy. No battery, inverter, load or closing J2.

## Protocol and acquisition

The existing cv-isolated firmware continues its PA7 fast 64-sample min/max/mean,
slow 16-sample comparison, PA2/PA3 normal 16-sample means, INTREF smoothing,
VDD correction, PWM mapping and CRC8. A diagnostic block is acquired after
these measurements and before UART transmission, with the same VDD reference.
After acquisition restore DIV32, SAMPCTRL=12 and INTREF MUX/S&H. The block
adds loop latency, so the reference smoother's wall-clock response changes;
the coefficients and update law do not change. The old polarity test is kept.

PA2/pin12 V_SET and PA3/pin13 CV_NEG, ADC clock 20 MHz/16 = 1.25 MHz, 10 bits.
Each block has 8 retained conversions. For mode 0–53:
- channel = 2 + mode // 27; cfg = mode % 27;
- SAMPLEN = (0,12,31)[cfg // 9];
- predecessor = (target, PA7, other of PA2/PA3)[cfg // 3 % 3];
- discard = (0,1,3)[cfg % 3].
First prime target once. For each retained conversion with a different
predecessor, first convert once on that channel, then switch MUX to target
and discard 0/1/3 conversions. Same-channel series do not re-prime each
sample; discarded samples are also on target. This quantifies settling,
not literal voltage before the mux switch.

Modes 54–61 and 62–69: PA2, same channel, SAMPLEN 0 and 12 respectively,
no discard beyond initial prime; trigger in 8 consecutive phase bins
of the 4096-count single-slope TCA PWM. Read CNT immediately before issuing
STCONV; wait for first 128 counts of each 512-count bin. No timer reconfiguration.
Capture actual pre-trigger CNT for every retained sample. Software polling,
instruction latency and ADC aperture offset must be considered, especially
when comparing different sample times. A phase series reconstructs a
repeatable periodic component only, not single-shot transients.

Legacy CRC-protected extended packet remains supported by the new bridge.
New format adds 20 decimal fields immediately before CRC:
`mode,min_adc,max_adc,sum_adc,x0,t0,...,x7,t7`.
Header, sequence, all existing fields and CRC convention are unchanged.
CRC covers the entire prefix, including added fields. Mean is exact sum/8
(no rounding). Parser verifies bounds, sample extrema/sum, phase tick
windows and CRC before updating sequence continuity; retains exact wire
line in JSON alongside raw codes, ticks, decoded parameters and scaled
min/max/mean using the same reference as the legacy fields. No new binary
command to MCU. Old bridge rejects new length: update bridge and monitor
with firmware as a matched set. New bridge still accepts old firmware;
CVADCTEST capability is present only with a valid new frame.

## Timing and resolution (calculated, not measured)

[ATtiny404 ADC register documentation, SAMPLEN](https://onlinedocs.microchip.com/oxy/GUID-5A56DB3A-31E1-4F46-984F-39186535C84E-en-US-7/GUID-B3D37A9E-AFEC-4FA7-875C-F20ED3ED41B0.html)
and [Microchip ADC clock/timing](https://onlinedocs.microchip.com/oxy/GUID-BB043FE0-2E9D-4920-B643-8893DEB5CC72-en-US-4/GUID-E20F3ABA-769B-4DAF-811C-24DF7C6E1091.html):
nominal ADC conversion 13+SAMPLEN clocks, aperture interval 2+SAMPLEN
clocks (SAMPDLY=0). Estimate at DIV16, excluding software/trigger overhead:

| SAMPLEN | aperture interval | conversion | maximum continuous rate |
|---:|---:|---:|---:|
| 0 | 1.6 us | 10.4 us | 96.15 ksps |
| 12 | 11.2 us | 20.0 us | 50.0 ksps |
| 31 | 26.4 us | 35.2 us | 28.41 ksps |

Actual single conversions are slower. For same-channel/no-discard series,
summary computes mean trigger interval/rate from consecutive CNT differences
modulo 4096 (interval assumed < one PWM period); longer MUX/discard cases
may span more than one period, so those ticks are phase only, not unwrapped time.
At worst one predecessor + three discards + retained conversion reduces
the nominal 28.41 ksps to 5.68 ksps, excluding software.
PWM period 204.8 us, 4882.8125 Hz. Counter LSB 50 ns is NOT physical
sampling resolution: eight 25.6 us bins, trigger window 6.4 us, plus
ADC synchronization/aperture and polling jitter. At 5.039 V nominal
ADC step ≈4.92 mV (PSU referred ≈27.3 mV); repeating samples does not
guarantee sub-LSB absolute accuracy or detect all narrow pulses.

UART 250000 8N1 = 25000 payload bytes/s, 40 us/byte. Worst new line
<180 bytes (~7.2 ms wire time), hard ceiling >138 frames/s from UART
alone, not simultaneous with acquisition. Normal acquisition ~5.7 ms
nominal (150 DIV16 + 68 DIV32 conversions, SAMPLEN12); extra burst
roughly 0.1–1.7 ms nominal plus polling/CPU, so practical estimate
~50–80 frames/s, not guaranteed. Eight new retained samples/frame:
~400–640 extra samples/s across modes, not a uniform waveform stream.
30 s capture gives ~0.033 Hz nominal observation-scale frequency
resolution; actual received timestamps are irregular and may be batched.
Frame-level low-frequency analysis is limited by actual cadence,
aliasing and observation duration; no oscilloscope equivalence.
Summary records received fps, extra samples/s, bytes/s, per-mode
raw statistics, maximum intra-burst spread, inter-burst mean spread,
phase tick stats, phase-bin mean profiles and predecessor-minus-same-channel contrasts, same-channel measured trigger rate, and base PA2/PA3,
PA7/VDD statistics. Separate CV ADC JSONL and complete session JSONL carry monotonic bridge receipt timestamps
(not ADC absolute timestamps), sequence, exact wire frames and every value.

## Operator procedure

J2 OPEN; normal fused PSU-side R10, unloaded LRS, no battery/inverter.
Verify independent limits and physical cutoff. STOP cancels the trial,
not PWM and not PSU power. Do not attach observer PWM to old gate;
disconnect UART for unknown firmware, pin-map changes, power-off or
Axon reboot. Use previous approved wiring. No upload by CI/agent.

1. Stop existing test, end remote session, close monitor; verify J2 open.
2. Update branch with fast-forward only; build `pio run -e cv-isolated`,
   verify success. With known pin map and both ends powered, upload
   `pio run -e cv-isolated -t upload` (check /dev/ttyUSB0).
3. `./monitor/run diag` installs matching bridge on axon, selects diagnostic
   250000 baud and opens single Qt monitor. Check LIVE, no errors/gaps,
   actual safe unloaded PSU output and VDD on DMM. Set 12.000 V equivalent
   if not already echoed (not a request for 12 V PSU with J2 open).
4. Tests → CV J2 open / ADC acquisition and PWM phase.
   Confirm dialog, leave Keep current session unchecked for a clean ZIP,
   Start test. No stimulus change while test runs; 2 s settle + 30 s capture.
   Backend requires recent compatible frames, echo 12000, load OFF,
   exclusive test ownership and client heartbeat. Cycles through all modes;
   complete requires >=3 bursts per mode, no new CRC/sequence errors.
   Loss of data/heartbeat, STOP or changed echo terminates; do not restart
   automatically. This is an acquisition sufficiency criterion, not a
   ripple or voltage acceptance threshold.
5. Wait for automatic Report ready ZIP (monitor/charge05-data);
   Export ZIP also available after test. Include original ZIP, actual DMM
   VDD/PSU/PA7/V_SET and observations. Mark any interrupted capture.
   Do not close J2 after either test.

Interpretation: compare identical channel/time with different predecessor
and discard; convergence suggests MUX/S&H artifact, but not proof.
Compare same predecessor/longer sample time; systematic changes indicate
acquisition sensitivity. Repeatable phase dependence across sweeps suggests
PWM-correlated signal or synchronous ADC interference; higher variance for
short sample time may be settling/noise. Stable phase means with drifting
frame averages suggest low-frequency variation, drift, or aliasing;
compare PA3, PA7 and VDD. No single test proves a real analog waveform:
rail/ground pickup and ADC-induced node disturbance may be phase correlated.
Further hardware decisions require actual ZIP review; J2 stays open.

## Physical capture 2026-12-27 08:56

User ZIP s72-20261227-085630-722038-20261227-085702-853.zip, analyzed without committing raw logs. Firmware/host baseline 42849229 (branch HEAD at analysis; device binary identity not independently verified). CVADCTEST complete, 70/70 modes, 2207 capture frames in 29.999 s, 73.537 fps, 588.56 extra samples/s, 10898.56 UART bytes/s (43.6% capacity). Sidecar 2354 rows, seq 3047–5400, zero reported CRC errors/gaps, load command 0, echo 12000; physical OFF not verified by software. PA2 frame mean 2163.309 mV, range 1932–2383; PA3 mean 2163.064, range 2128–2206; PSU mean 10066.929, range 10065–10112; VDD mean 5010.711, range 5010–5020 mV. PWM counts 2949 or 2943. PA2 all 27 free-running configurations span 488–489 ADC counts; PA3 76–78. No elimination with MUX predecessor, discard or SAMPLEN. PA2 phase bins 0–5 ~2828 mV, 6–7 ~440 mV, phase mean pp 2388.069/2387.861 mV at SAMPLEN 0/12. Same-channel SAMPLEN0 measured trigger rate 58.91 kHz. Strong PWM-correlated measured signal, not proof of physical waveform; frame mean variation likely aliasing. Nominal R21 10k/R22 15k/C10 22uF should strongly suppress PWM; suspect missing/open/miswired C10 or wrong sense node, or synchronous measurement interference. No new calibration or compensation decision. Next proposed check with power removed: verify C10 continuity to V_SET (PA2 pin12) and local GND, actual capacitance/part and R21/R22 routing; do not close J2. No hardware or firmware changes authorized by this result.

## Repeat capture 2026-12-27 09:01

User ZIP s72-20261227-090105-041117-20261227-090137-190.zip: CVADCTEST complete, 70/70 modes, 2195 frames/29.994 s, 73.149 fps. PA2 raw 444–445 across all modes, PA3 443–446. Phase mean pp 4.245/4.549 mV (SAMPLEN 0/12), versus 2388 mV previously. V_SET mean 2168.903 mV, pp 9; CV_NEG mean 2166.745, pp 10; PSU mean 10075.849, pp 61; VDD mean 4990.975, pp 10. Session-wide bridge counters invalid=1, gap events=1; not attributed to capture without further evidence. Anomalous ripple no longer observed; physical intervention not yet reported, so exact root cause unconfirmed. No need to repeat ADC sweep solely for ripple. Absolute PSU calibration and connected CV safety/stability remain unverified; keep J2 open pending commissioning review. No firmware or hardware decision changed.

User confirmed root cause: C10 connection lost contact during assembly; connection restored before repeat capture. No capacitor replacement reported. ADC ripple investigation closed in tested open-J2 scope. Connected commissioning remains pending.

## 2026-12-28 — PA3 PWM-phase diagnostic extension (software ready, hardware pending)

Operator explicitly authorized diagnostic firmware extension and flashing. New firmware `src/adj_observer.c` retains legacy 0–69 diagnostic mode IDs and adds **70–85**: PA3 (AIN3, SOIC-14 pin 13) at 8 PWM phase bins for SAMPCTRL 0 and 12, 8 retained conversions per burst. The old PA2 phase modes 54–69 remain unchanged. The 20 MHz/16 ADC, UART CRC/fields, setpoint/fixture, PWM mapping and protection boundaries are unchanged. Mode cycle length becomes 86, not 70. The host `monitor/opi/uart_bridge.py` accepts 0–85 and validates the new phase timestamps, labels phase profiles by `channel` (2 or 3), and recognizes both 70-mode legacy and 86-mode complete diagnostic sweeps. Added host regression tests for PA3 modes and channel-separated profiles.

**Purpose:** at 13 V with J2 closed and no load, DMM at PA3 pin13 measured 2.27–2.28 V, while ADC reported raw code 470, ≈2.341 V; PA2 ADC also code 470 despite DMM PA2≈2.32 V. New phase profiles can distinguish reproducible PWM-phase-correlated PA3 aliasing from phase-invariant ADC offset. If PA3 is ~470 in all phase bins, PWM-phase aliasing at tested trigger phases is disfavored but neither high-frequency ripple outside the bins nor ADC hardware offset is conclusively excluded. Compare `phase_profiles` for channel 3 vs channel 2 and raw PA3 vs DMM; do not silently correct the ADC scale.

**Validation status:** source published, hardware not flashed, no AVR compilation or host tests executed in this environment (no connected bench, no local checkout/toolchain). Before deployment update **both** bridge and monitor to same branch HEAD, build the existing `cv-isolated` PlatformIO environment (do not use `s72-uart`), flash only after ensuring disconnected battery/inverter, safe physical wiring and previously agreed bench conditions. Run existing Qt Tests → CV ADC diagnostic at **12 V** only if test enforces that precondition; 13 V diagnosis can be captured as passive extended diagnostic ZIP without invoking CVADCTEST if the GUI restricts it to 12 V. Report 13 V PA3 phase modes from raw stream. Do not claim physical resolution until measured ZIP is analyzed.

## 2026-12-28 01:25 — first PA3 phase test after flashing

User reported "many errors" in firmware/monitor and attached `s72-20261228-012519-866649-20261228-012552-101.zip`. Inspect ZIP (raw session JSONL, closed-loop JSONL, diag summary, closed-loop summary): 2335 contiguous session frames seq 906–3240, `diag_errors=0`, `diag_discontinuities=0` throughout; diagnostic summary `bridge_invalid=0`, `bridge_gap_events=0`; all **86** ADC modes present. CV no-load 12/11/13/12 V steps `status=complete`, measured PSU medians 11989/10997/12568/11989 mV; 13 V remains ~432 mV below requested. These counters do not rule out Qt GUI exceptions or user-visible application errors (not included in ZIP); request exact GUI error text/screenshot or terminal traceback before attributing to UART.

At 13 V, new PA3 phase modes 70–77 (SAMPCTRL 0) have raw mean per phase bin ~470.86–470.91 counts; modes 78–85 (SAMPCTRL 12) ~470.88–470.98 counts, phase variation <0.12 count (~0.6 mV) in this short capture; `neg_adc` median 471. Therefore **no evidence of PWM-phase-dependent 12–14-count error** at the sampled phases, and PA3 DMM/ADC discrepancy remains unresolved. Raw phase profiles must be filtered by target/setpoint before comparison because the full session sweeps 11/12/13 V, otherwise phase profiles are confounded by changing PSU voltage. Do not assert GUI errors are UART errors; do not change calibration or hardware on this evidence.

## 2026-12-28 01:29 — confirmed Qt JSONL validation regression, fixed

User screenshot at 13 V after 86-mode firmware update shows `Gaps / invalid 140 / 2224` and repeated `Invalid JSONL record (see raw log)`; plot has microgaps. **Root cause confirmed in source:** bridge `monitor/opi/uart_bridge.py` had been updated to emit new `cv_adc.mode` 70–85, but Qt/TUI shared validator `monitor/uart_tui.py:validate()` still rejected `mode >= 70` with `ValueError('CV ADC burst')`. Thus GUI discarded valid PA3 frames, increasing `invalid` and producing plot gaps, while bridge UART error counters remained zero. Fix: allow `0 <= mode < 86` in client validator, preserving all other structural checks. Added regression coverage for modes 0/53/54/69/70/77/78/85 and rejection of 86. This is a **monitor-only** fix; no MCU reflashing or bridge restart is necessary if both already use extended mode firmware/bridge. Restart/update local Qt monitor to apply. GUI screenshot counters are session-local cumulative and do not reset until a new monitor session; verify on fresh session that invalid count no longer increases and warnings disappear. **Not yet host-tested or bench-verified** in this environment.
