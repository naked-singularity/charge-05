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
