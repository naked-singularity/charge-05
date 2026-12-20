# ADR-0061 — Independent charge-only battery surrogate
Status: user-directed experimental development on feature/axon-supervisor; offline model implemented, physical actuator integration blocked by PWM qualification.
Date: 2026-12-15.
## Context
Existing GPIO Profile + GPIO switches/tapers according to the tested charger state and its absorption timer; this cannot independently test charge termination. [500Hz test](../measurements/2026-12-15-manual-pwm-500hz.md) shows severe duty/current mismatch. User asks to proceed with battery emulation and increase PWM to 1kHz if test satisfactory. Retain existing500Hz pending physical qualification, existing manual/automatic fixture policy and all protections.
## Decision
Separate virtual charge-only model with effective acceptance voltage E = E0+(Efull-E0)*q/Q and requested current I=max(0,min(Imax,(VOUT-E)/R)). E is not real lead-acid open circuit voltage, SOC is accelerated virtual state. Integrate only qualified interval-average delivered current, not a command, not isolated ACS712 sample, not charger stage. Candidate offline defaults E0=12.0V,Efull=14.2V,R=0.55ohm,Q=30mAh,Imax=3A, configurable within one-channel model bounds; these are model parameters, not charging settings or approval of physical current. First version cannot source current, simulate resting battery terminal voltage, discharge or meaningful rebulk. No GPIO/UART/ChargeProfile imports. Independent model output demand only; explicit separate calibrated actuator adapter will be needed. Do not pass model demand back as measured current in physical tests. Existing AVR local limits and host guards stay authoritative.
## Alternatives
Scripted taper retained as regression baseline, rejected as independent battery model. Full electrochemical model and bidirectional source/sink deferred; not needed for first charge-only experiment.
## Verification
Offline tests voltage response, integral, invalid/stale data, taper at fixed14.2V and no reverse. CLI ideal current preview. Physical gates: valid waveform and calibrated mean current/duty transfer at chosen frequency, qualified single channel, supervised low-voltage tests, independent limits, then separate emulator integration and tests. No PWM frequency or hardware changes in this commit.

15.12: [ADR-0063](0063-mean-current-acquisition.md) and [physical mean128 retest](../measurements/2026-12-15-pwm-autotest-mean128.md) close the passive current measurement gate for the tested 500Hz configuration. User delegates live integration to separate battery-surrogate session. Remaining actuator and safety gates unchanged; no blanket authorization for high-voltage/BOTH or real battery.

## Offline surrogate evidence (source `c083a78`)

The [offline feedback contract](../rev.2/virtual-battery-feedback-contract.md) preserves the independent bounded integer-duty controller, qualified windows and latched OFF. The [sampled-current contract](../rev.2/virtual-battery-sampled-contract.md) distinguishes measured apertures from estimated charge between samples and records the conservative 1 percentage-point per 250 ms minimum-interval candidate for offline experiments only. No physical actuator or change to the acceptance law was validated by those tests.

## Staged integration (15.12)
[Integration and first physical qualification](../rev.2/virtual-battery-integration.md): retain model and phase independence, combine source snapshots on separate integration branch. A single common duty primitive is used. First physical qualification is opt-in single-channel passive fixed-current feedback; no ARM/SET, no active model command before evidence. Offline receipt-based integration of qualified means including transition intervals is an explicitly estimated SOC candidate, not measured charge coverage. Existing exact-window model retained. No safety/firmware/charger-policy change.
