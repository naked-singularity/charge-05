# ADR-0043 — S72 Adaptive FB v5 и NTC telemetry

Accepted by user 13.12.2026, implementation in branch rev-2; physical qualification pending. Supersedes regulator of ADR-0041; preserves thresholds, ADC/fault cadence, UART v2 and ACS calibration. Details and measured CI/model comparison in [v5](../rev.2/adaptive-fb-v5.md). Diagnostic PA5/pin3 NTC TTC05103 nominal B4050 replaces PA4/pin2 VGS slot, flagged bit4; preserve old decode compatibility, no MCU temperature arithmetic or protection. Choice to replace VGS rather than increase frame avoids bandwidth/Flash cost. No production pinout or thermal safety change. No automatic heat control. Flash improvement not attained; defer further complexity until physical data.

Physical tests: [thermal/load](../measurements/2026-12-13-s72-adaptive-v5-thermal-load.md). Partial qualification only. No temperature compensation/protection change. Retain current v5; high current/long13V/scope remain open.
