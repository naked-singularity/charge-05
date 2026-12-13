# ADR-0039 — Adaptive FB v3

2026-12-13, implemented by explicit user instruction. [Details](../rev.2/adaptive-fb-v3.md), [v2 measurements](../measurements/2026-12-13-s72-adaptive-v2-bench.md). 15-loop interval instead of 20; four acquisition samples retain confirmation duration, autotest times rescaled. Bounded upper gap <=4 counts on qualified evidence, unchanged HOLD hysteresis and fault thresholds. Fixed interval first rather than dynamic 10–20 loops to enable attribution; no new profiles or hardware. CI and physical verification separate.
