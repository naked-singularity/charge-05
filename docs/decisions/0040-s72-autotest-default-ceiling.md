# ADR-0040 — Default autotest ceiling 13.5V

2026-12-13, accepted/implemented by explicit user instruction after [two successful v3 runs](../measurements/2026-12-13-s72-adaptive-v3-autotest.md). Supersedes default12V only in ADR-0038. platformio.ini and header default 13500U; CI builds 13.5V and 12V and rebuilds default for artifact. Operator sets 12000U (or suitable supported ceiling) for lower-rated load before flash. Same regulator, OVP, setpoints, manual mode, wiring and test timeout. Autotest remains attended, no battery/inverter. CI separately verified.
CI 49081427115 PASS; default remains 13500U in v4.
