# LRS-100-12 — план расширения диапазона до ~15 V

13.12.2026. User agrees to start upper-range research, replace Rlim first, requests options for existing parallel resistor and temporary NTC removal. This is a bench proposal, not approval of 15V continuous operation, new charging setpoints or relaxed OVP. No parts changed or measurements made in this commit.

## Evidence and corrected assumptions

- [Photoanalysis and prior physical measurements](../measurements/2026-12-10-lrs100-fb-photo-analysis.md): 7502=75k, 1542=15.4k, likely LA431 Vref=2.495V; prior added resistor measured 1030k parallel to 1542. Four output capacitors replaced with 1000uF/35V (photo), C110 100uF/35V, C35 47uF/50V. Earlier handoff generic 16V capacitors referred to original output caps, not current four. Remaining secondary ratings, ESR/ripple/temperature and voltage stress still unqualified. OVP unchanged; prior 14.7V with series220 and 14.80–14.81V with series82 at no load, 14.7V at reported2.5–3A. Previous 7–7.5A at14.55V exceeded project100W; do not repeat.
- Current bench R0=10k, Rlim=2.2k, direct S72 and gate RC10k/10k/10uF. Whether prior series82 remains in common ADJ path is unknown: verify with power off, not assumed removed. [ADR-0028](../decisions/0028-rev2-direct-s72-fb-baseline.md). Firmware unchanged at LAST_MV=13500/TRIP_MV=13800, LOW8000. NTC telemetry only, not protection. [Simplified baseline](fb-simplification.md).
- [Official Mean Well specification](https://www.meanwell.com/Upload/PDF/LRS-100/LRS-100-SPEC.PDF), page2 visually checked, rev2025-04-07: LRS-100-12 rated adjustment10.2–13.8V, OVP13.8–16.2V (shutdown, re-power). 15V is outside rating and may activate existing OVP. No modification/bypass. A rated 15V supply is preferable for sustained operation if a safe modified envelope cannot be demonstrated. 100W/15V=6.67A arithmetic only.

## Calculated static candidates

Rlow=15400||Rpar, Rext=10000||(Rlim+RDS), plus Rseries if actually common. Vout=2.495*(1+75000/(Rlow+Rext+Rseries)). Ideal fully-on RDS=0, omit reference current and tolerances. Prior Rseries82→220 measurements validate local slope but not guaranteed absolute ceiling; model 14.761V vs measured14.80–14.81V (~+40–50mV). Do not apply correction as universal. New full-on S72 actual ceiling unknown.

| Rlim ohm | Rpar1030k V | With additional common82 V |
|---:|---:|---:|
|2200|13.518|13.465|
|1500|13.851|13.795|
|1000|14.131|14.071|
|680|14.331|14.270|
|470|14.473|14.411|
|330|14.573|14.510|
|220|14.655|14.591|
|100|14.748|14.682|
|82|14.762|14.696|

For Rlim470, compare standard Rpar alternatives and retain current R0:
| Rpar k | no common82 V | common82 V |
|---:|---:|---:|
|1030|14.473|14.411|
|680|14.561|14.498|
|470|14.677|14.613|
|390|14.754|14.689|
|330|14.836|14.770|
|270|14.955|14.887|
|240|15.037|14.968|
|220|15.103|15.034|

Prefer staged candidates with margin (330k before 270k if Rlim470 and no extra82; first confirm measured static response). 240k and 220k may exceed 15V, not first trial. If final Rlim220, Rpar470k/390k/330k yield ideal14.866/14.945/15.030V; do not choose until first stage data. Parallel addition to existing1030k: add 680k ->409.6k, 470k ->322.7k, 390k ->282.9k. Physical component tolerance and Rseries matter. Rpar changes passive voltage as well: remeasure PWM0 and startup. No nominal selected for permanent modification.

## First stage

Power off, unplug and verify safe discharge; closed PSU for energized tests, only external secondary-side connections, no battery/inverter. Verify location/presence of prior82 and resistor values, confirm output component ratings. On external FB board propose 1k first, then 470 if results justify. Keep Rpar and R0 unchanged, current firmware and all thresholds intact. With existing regulated targets12–13.5V only, log passive output (PWM0), start12V, HOLD and reset; then no-load 13.5V (only if earlier stable). Stop on fault, unexpected voltage/oscillation/heating; no forcing PWM100%, deliberate OVP, loaded out-of-range tests or disabling protection. No software target above13.5V until separately reviewed safety/measurement conditions. Existing firmware cannot measure static full-on ceiling while protecting at13.8V; do not claim this test validates 15V. Actual ceiling characterization and extended firmware contract separate stage requiring agreement/appropriate independent limits. Do not open powered PSU, do not probe mains; solder only safely discharged. NTC can be disconnected with power off from PA5/pin3 (NTC-to-RET branch), leave 10k pullup to 5V on ADC node; rail invalid temperature becomes null. Keep ADC/NTC firmware as-is, reconnect for later load/thermal qualification, no deliberate heating. Record DMM terminal VOUT, reported VOUT, PWM and observations; current optional for no-load, ACS unchanged.

No hardware or firmware changes yet; await physical observations. No new ADR until selected values verified/approved.

## User selection 13.12 — current trial

[ADR-0046](../decisions/0046-s72-upper-range-145.md) supersedes the initial 1k step: direct Rlim470, R0=10k, current Rpar1030k stays. Common82 not visible/recalled by user; model without common82 used, not independent continuity confirmation. NTC disconnected with pullup retained. Future Rpar220k not installed; modeled ceiling15.103V, review before change. Firmware target14.5V and trip14.8V preserve previous 300mV margin, ADC/calibration/control unchanged. First test manually without load, closed PSU and DMM at terminals; verify PWM0 then12V/13V/13.5V, step100mV with HOLD and DMM check to14.5 only if stable, stop on LIMIT/fault/abnormal output; then optional auto. No forced PWM or deliberate fault, no battery/inverter. Physical result pending.

## First 470Ω result

[Manual unloaded trial](../measurements/2026-12-13-s72-470r-145v-unloaded.md) passed acquisition of 14.5V target: mean14.476V, PWM3084, 29.8s stable, zero fault/LIMIT/gaps. CI49129074256 PASS. Actual ceiling and terminal DMM comparison open. Rpar remains1030k; no new change.

## Final FB qualification planning

User proposes Rpar220k for ~15V actuator headroom, future battery target maximum14.2V. Prefer270k for modeled14.955V (220k15.103V), final selection/installation pending. See [completion plan](fb-completion-plan.md). No change to OVP or firmware limits, no forced 15V target.

13.12 latest selection: Rpar220k (270k unavailable) approved by user, actual installation pending; modeled full-on ceiling15.103V, not a hard limit. See [ADR-0048](../decisions/0048-fb-final-load-autotest.md) and [completion plan](fb-completion-plan.md). No OVP/firmware limit change.

User confirmed Rpar220k installation; [clean 14.5V regression](../measurements/2026-12-13-s72-220k-145v-autotest.md) passed. Actual fully-on ceiling not measured; no need to force it. Stage1/2 complete.
