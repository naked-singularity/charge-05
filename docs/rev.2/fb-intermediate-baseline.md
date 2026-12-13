# FB — verified intermediate baseline, 13.12.2026

User accepts completion of current supervised FB milestone, wants further algorithm tuning in a separate session before proceeding with charger logic. Preserve this checkpoint as regression reference, do not treat as final production firmware or repeat already accepted tests without a specific reason. Branch `rev-2`, checkpoint branch `checkpoint/fb-v5-20261213` to be created at documentation commit. Source implementation at parent `beb0ca02d684f43d2e95dfdad18738eb0a485964`; AVR recovery implementation e542f10 unchanged by host-only work. Last code CI [49159481148](https://github.com/naked-singularity/charge-05/actions/runs/49159481148) PASS; no new code in checkpoint.

## As-tested configuration

LRS-100-12 modified bench, no battery/inverter. Rpar nominal220k installed per user (previous measured1030k), internal lower15.4k/upper75k, R0=10k, Rlim470, S72 NMOS, gate RC10k/10k/10uF, estimated static full-on15.103V (not measured). Output capacitors4×1000uF/35V per historical measurements. Passive ~10.18–10.20V unloaded; ~10.10V with two strips after STOP. ATtiny404 SOIC14: VDD1, GND14; PB1/pin8 PWM TCA WO1, PB2/pin7 open-drain TX to axon UART0 at3.3V, PB3/pin6 inverted RX via C945 (OPI TX→10k base, emitter common GND, internal collector pull-up), PA0/pin10 UPDI, PA1/pin11 VOUT ADC divider6.8k/2.2k/100nF, PA2/pin12 LED, PA3/pin13 active-low touch/button, PB0/pin9 ACS712-20A/AIN11, PA5/pin3 NTC diagnostic with10k pull-up/100nF, NTC disconnected; PA4/pin2, PA6/pin4, PA7/pin5 free in bench. No production pinout change. Preserve actual bench wiring and prior ADRs; this inventory is not a new manufacturing schematic, no netlist/ERC or physical reinspection performed.

Firmware s72-uart, 20MHz/4096 PWM≈4883Hz, simplified Adaptive v5 exact normalized comparison passed, HOLD entry25mV/exit45mV, 12–14.5V diagnostic target, software trip14.8V. Voltage ADC INTREF2498mV, Q14 gain16262, offset−20mV, existing calibration unchanged. ACS current estimate extrapolated above2.1A; rare no-load spikes ±179mA not resolved. Monitor guided load cap14.2V; host I>10A or U×I>105W abort, interval voltage≥14.7V abort; future battery target14.2V, PSU target ceiling14.5V. No active CC/CP, no true output disconnect, no OVP bypass. Existing protocol, watchdog/lease and local priority unchanged.

## Accepted evidence

| Gate | Evidence |
|---|---|
|1/2 installation and unloaded|[220k auto](../measurements/2026-12-13-s72-220k-145v-autotest.md),31/31 stages,4424 HOLD within±45mV,14.5V steady14473–14480mV, PWM2725, transition1.809s|
|3 fail-safe|[report](../measurements/2026-12-13-s72-220k-failsafe.md), STOP/local takeover/LOW effective PWM0/restart; isolated lease timeout and MCU-only power loss not quantified|
|4 one strip|[report](../measurements/2026-12-13-s72-220k-one-strip-load.md),12 cycles through14.2V, peak58.498W, worst sag−126mV/overshoot+93mV, recovery1.937s|
|4 two strips|[report](../measurements/2026-12-13-s72-220k-two-strip-power-limit.md),9 cycles through13.5V, peak99.563W, worst sag−144mV/overshoot+128mV, recovery2.642s; expected host stop106.353W at14.2V, no MCU fault|
|5 thermal|[report](../measurements/2026-12-13-s72-220k-thermal-dwell.md),13V two-strip dwell1270.927s,21664 HOLD,12963–13033mV, PWM2661 fixed, mean79.726W, warm STOP with load remaining connected|
|6 checkpoint|Documentation and stable reference, user accepts intermediate stage.|

## Next session

Start with user tuning ideas. Compare against current firmware and measured baseline: no-load initial12V median12.325s,14.4→14.5V1.809s, dynamic recovery values above, long dwell no PWM updates. Preserve safety thresholds, test/regression and hardware unless explicit user agreement. Next current sensor qualification and CC/CV/CP+Float with power-first limit per ADR-0049, distinguish working limiting vs FAULT; separate battery safety/disconnect/backfeed/thermal and commissioning. Do not force over-budget test. Outstanding: independent calibrated high-current and fast transient measurements, actual temperatures/thermal plateau and hot disconnect at end of soak, loaded14.2V two strips with active CP, isolated lease/power loss timing, actual absolute full-on voltage ceiling (do not force), production schematic/netlist/BOM verification and complete charger qualification. User accepts these as outside the current checkpoint; not certified continuous105W or safe battery operation.
