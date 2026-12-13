# S72 FB simplification — stage 1 (candidate)

13.12.2026. Feature branch `feature/fb-simplify`, parent and immutable full v5 reference [2c45bc7](https://github.com/naked-singularity/charge-05/tree/2c45bc714f8e1e23d0f9059eb5e67405469009a7). Physical evidence: [v5 tests](../measurements/2026-12-13-s72-adaptive-v5-thermal-load.md), [handoff](bench-handoff.md). This is not yet a qualified replacement or a new charger algorithm.

## First change

- Group mutually exclusive upper-window and ordinary slope evidence, remove redundant clearing of valid/boost/flat across branches. Preserve the 8-count window, gain bounds, reverse-pair handling, caps and all observation anchors.
- Group normal-cadence decision before the fast-cadence condition. Same 10/15/20-loop contract; no fixed cadence, no changed acquisition or early response criteria.
- No changes to hardware, calibration, ADC/fault cadence, limits, HOLD hysteresis, PWM, UART, current/NTC diagnostics, button, autotest timing or profiles.
- Frozen header `test/host/baseline-v5/s72_control.h` is an exact copy of the parent header. CI compiles a deterministic 100k-step state trace and the existing ramp/upper/load models against both headers and compares exact output; existing tests are retained. The trace is a host regression, not proof for all states or hardware.
- CI captures section/symbol sizes and disassembly for both AVR profiles. v5 reported Flash 3918/4076 B and static SRAM 70/71 B; candidate sizes and stack/cycle bounds not measured at commit time. Runtime stack cannot be inferred from static sections alone.

## Gate

Do not integrate into rev-2 or upload based only on source review. Require all existing tests plus v5 exact comparison and successful AVR builds. Review actual Flash deltas and disassembly; reject changes that add size without a justified simplification. Subsequent algorithmic removals (gain adaptation, upper evidence, scheduling) must be isolated and compared to v5 for time to HOLD/REHOLD, extrema, saturation, and oscillation, not just v4. Retain approved limits. Use the existing handoff physical regression, no battery or inverter, no new thresholds. CI results pending; no physical tests or upload.

## First CI results

[Run 49116234983](https://github.com/naked-singularity/charge-05/actions/runs/49116234983), firmware commit [8ca862b](https://github.com/naked-singularity/charge-05/commit/8ca862bb284eb3dc110a3bdf2036eb0105c05641): all C/UBSan/100k exact trace and model comparisons, Python, Qt, Markdown and four AVR configurations PASS. Main 3898 B (−20 vs v5), auto13.5/12 both 4052 B (−24), static SRAM 70/71 B unchanged; calibration locked 2442 B (+8). Overall run failed only at the new resource audit: PIO config switching deleted the manual ELF before inspection. Fix: copy ELF/HEX immediately after respective builds, use saved paths for audit and HEX artifacts. No firmware change in fix. Full audit/re-run pending; runtime stack/cadence and physical regression unmeasured. Exact equality applies only to stage 1; later non-identical candidates need bounded matched comparison against frozen v5, not relaxed safety tests.

## Stage 2 trial: discrete slope

Stage 1 corrected CI [49116384943](https://github.com/naked-singularity/charge-05/actions/runs/49116384943) PASS including resource artifact (manual .text3882/.data16/.bss54, auto .text4036/.data16/.bss55). Stage 2 replaces variable slope division and ordinary step division with 16/32/64 upper bins and shifts. Increase immediately, decay at most one tier per qualified consistent pair; retain reverse-pair response, dead-zone gain12, flat counter, upper window and cadence. This is a behavior-changing trial, not exact v5. Existing C tests retained; exact differential stage 1 was verified, now use matched v5 gate (24 ramps, 3 upper cases, 144 load cases) and wider repeated load model (80 cases, gains 5.5–64 mV/count). Tolerances: per ramp/upper/load delay ≤1s; peak increase ≤50mV with existing absolute gates; load medians ≤0.3s; wider cases cannot regress completion/fault/peak materially. These are host screening criteria, not measured acceptance. Stage 2 CI/physical tests pending. No changes to production thresholds or hardware.

Stage 2 [CI49116953626](https://github.com/naked-singularity/charge-05/actions/runs/49116953626) PASS, all models including 80 wider repeated-load cases with zero baseline/candidate failures, max ramp delay 0.823s, 13V load medians +0.088/+0.089s. Rejected for size: 3948/4096 B main/auto vs stage1 3898/4052, SRAM unchanged. Revert actual header to stage1 while isolated alternatives run; experiment-only headers in test/host, no additional PlatformIO environments or physical changes. Compare candidate sizes and matched tests before selection.

## Isolated trials, CI49117139432

[Run](https://github.com/naked-singularity/charge-05/actions/runs/49117139432) PASS on stage1; isolated models/build results (main/auto bytes): stage1 3898/4052; quantized with division 3908/4060; fixed gain 3716/3850; two-state gain 3872/4012; shared delta 3890/4056; simpler scheduler 3886/4032. Direct probe representation trials failed host compilation on signedness, not model behavior; corrected casts and repeat with combined candidates. Fixed gain is most promising but removal of slope adaptation requires stronger non-linear/staircase/drift screening before selection. Add 96 sequence cases (including intentionally steep knees, not physical measurement); report reference failures explicitly. Static inspection of stage1 disassembly: main prologue allocates 22/26 B plus two saved registers; deepest observed normal chain main→read_mv→adc_mux_sum→adc_sum→read_adc, six/three/three register saves, two-byte return addresses, startup call included: estimated 46/50 B stack, no indirect calls or sei found. Not a measured high-water mark. Static SRAM70/71. This does not qualify runtime cadence or hardware.

## Wider sequence gate, CI49117415951

[Run](https://github.com/naked-singularity/charge-05/actions/runs/49117415951) PASS for stage1. The 96 matched staircases (24 reference-shape cases and 72 synthetic steeper knees) reveal regressions missed by earlier models. Frozen v5 completes 78/96 full staircases, no model faults; 18 incomplete synthetic cases are disclosed, not qualified. Fixed gain and simplified slope estimates complete 78/96 but exceed peak/elapsed gates on steep 48/64mV/count knees (e.g. 37.101→196.072mV peak, 35.433→246.070mV). Simplified cadence loses HOLD dwell under drift (e.g. 4491→3345 of 5106 groups) and reduces completion on some steep cases. Reject these changes without relaxing gates. Direct probe storage passes but size increases to3906/4062; shared voltage delta3890/4056 passes, mixed size. Further exact-state representation and compiler code-shape trials: merge mutually exclusive lower flat and upper boost evidence (tagged by valid), preserve slope estimator and timings; clear inactive evidence at saturation. No new safety policy.

## Selected candidate — shared evidence and voltage delta

[CI49117688343](https://github.com/naked-singularity/charge-05/actions/runs/49117688343) PASS (stage1 and isolated comparisons). Candidate sizes main/auto bytes: shared evidence3896/4062; shared evidence + common voltage delta3876/4046; shared evidence + direct probe3918/4072; shared evidence + exact arithmetic3894/4062; arithmetic3904/4052; inline error3924/4064; separate scheduler3926/4088; separate controller build failed; gain helper3918/4064; shared evidence + gain helper3908/4074; shared evidence + fast cap3910/4046. Choose shared evidence + common voltage delta for simpler state (8 vs 9 AVR bytes), both profile reductions, retained response and model gates. No other trial controller remains in active tree; scripts/headers remain retrievable from feature history. Exact command/state trace normalizes inactive evidence and runs identical model output comparisons (24 ramps, 3 upper, 144 load, 80 repeated local, 96 staircase incl drift); original v5 unit tests frozen too. Existing gain, caps, hysteresis, cadence, upper window, ADC/fault and telemetry unchanged. Final candidate CI pending, no upload. 3.5KiB planning target not met: don't trade validated regulation for arbitrary space. Future CC/CV resource audit separately, ATtiny804 only if agreed.

## Physical regression gate (user participation)

Do not merge into rev-2 or connect battery/inverter before physical comparison; use feature branch for candidate and rev-2/2c45bc7 for v5. Same R0/Rlim/RC, calibration, ACS/NTC and previously rated load, no intentional heating, no new voltage/current limits. Save raw JSONL and HOLD reports locally; don't commit raw logs.

1. If v5 is still installed, record one 5–10min natural-temperature 13V/~3A HOLD with the previously tested rated load, no new high-power test. This is the missing long-HOLD reference.
2. Candidate s72-autotest, no load, default 13.5V ceiling, all 18 nonzero stages DONE. For any connected load its rating must cover the selected ceiling; no loaded 13.5V test required.
3. Candidate s72-uart: no-load 12V startup and long button reset; repeated three connect/remove cycles at 12V and 13V with the already-tested load (~2.44/~3A). Record a separate New session per voltage, include unloaded start, wait for HOLD and stable dwell ~15–20s before each transition. Test loaded startup/reset at 12V only with previously validated rated load; finish 13V natural HOLD 5–10min under comparable conditions.
4. Monitor current, voltage, PWM, NTC, FAULT/LIMIT, seq gaps, time to HOLD/REHOLD and sampled extrema. Stop on abnormal voltage, heating, persistent oscillation or fault. Do not deliberately inject OVP/short or power faults. No scope peak or production safety claims. Compare v5 evidence and same-condition long HOLD, not v4 timings as if v5 data. Report raw and -hold JSONL plus autotest summary; if failed return to v5.

Before each upload disconnect direct Orange Pi UART PB2 (SOIC14 pin7); keep PA0 UPDI (pin10); no fuse writes; safe bench/no battery or inverter. Reconnect UART after upload and use existing ./monitor/run; firmware protocol and decoder unchanged. No automated hardware action by assistant.

## Final software gate — PASS

[CI49117956890](https://github.com/naked-singularity/charge-05/actions/runs/49117956890), firmware [cb07a50](https://github.com/naked-singularity/charge-05/commit/cb07a501c5e239d1a823ca9ec0b5b1bcd58fdb3b). All host, original frozen v5 unit tests, UBSan, ADC/UART/autotest, Python/Qt, links and four AVR builds PASS. Normalized state/command trace 100,000 steps and all matched model output files byte-identical (24 ramps + 3 upper cases, 144 load cases, 80 repeated local, 96 sequence/drift). Max model delay 0, 78/96 complete staircases both, zero model faults. The 18 incomplete steep synthetic cases remain a limitation of both versions, not a new regression. Header and frozen original unit tests Git blob SHAs equal v5 source. No claim of exhaustive equivalence across all possible hardware states.

| Profile | Flash v5 | Final Flash | Free Flash | Static SRAM |
|---|---:|---:|---:|---:|
| s72-uart |3918|3876|220|70|
| s72-autotest (13.5/12V) |4076|4046|50|71|
| calibration-locked |2434|2440|1656|70|

Static resource artifact [16678121135](https://github.com/naked-singularity/charge-05/actions/runs/49117956890/artifacts/16678121135) downloaded and inspected; .text3860/4030, .data16 each, .bss54/55. Main frame 22/26 B +2 saved registers; deepest visible normal chain main→read_mv→adc_mux_sum→adc_sum→read_adc, six/three/three saved registers and two-byte call returns including startup call. Estimated 46/50 B stack (same as stage1); static+estimated stack116/121 of 256 B, remaining140/135 B. No sei or indirect calls found. This is disassembly-derived normal call-chain estimate, not measured stack high-water or cycle timing. Firmware HEX artifact [16677339595](https://github.com/naked-singularity/charge-05/actions/runs/49117956890/artifacts/16677339595). All hardware, calibration, UART, ADC/OVP/LOW handling, RC, PWM bounds and timing contract unchanged; actual cadence and physical qualification pending. No automatic upload, no merge. The only next gate requires user physical tests above. Documentation-only follow-up does not change the verified firmware/tests.

## Physical gate evaluated

[Measured regression](../measurements/2026-12-13-s72-fb-simplified-regression.md) accepted for diagnostic bench integration under ADR-0044/0045. Dedicated v5 long baseline not identified; candidate long HOLD and prior v5 load measurements provide practical, not controlled A/B comparison. No new firmware changes, no full qualification or permission to connect battery. Feature work complete.
