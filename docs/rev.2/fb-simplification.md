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
