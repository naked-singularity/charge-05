# Charge profile kernel — Bulk / Absorption / Float

14.12.2026. User requests implementing Float while physical load/temperature trials continue, preliminary load tests successful per user; raw results not yet supplied. Implemented a reusable C profile kernel `include/s72_charge.h` in `feature/map-feedback-next`, not linked into the running bench firmware. No merge, upload, or battery/inverter permission. Keep `feature/map-feedback-simple` d28db14 untouched. Scope is algorithm implementation and host tests; no claim of active charger firmware or confirmed battery settings.

## Design

Based on [existing state-machine proposal](charge-state-machine-proposal.md), [low-gassing discussion](low-gassing-charge-discussion.md), [ADR-0025](../decisions/0025-rev2-power-budget-charge-profile.md) and [ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md). One state machine returns a voltage target, not a second PWM controller. Future integration passes it through existing map regulator and a single CC/CP constraint; 14.2V battery-target ceiling, 14.5V PSU target ceiling, independent safety unchanged. No conversion of branch current to SOC or automatic tail-current termination. Fixed timers as a first configurable prototype; adaptive absorption remains a separate future tuning decision. No battery temperature compensation using S72 NTC.

| Parameter | Host test fixture ONLY |
|---|---:|
| Absorption target | 14.2V |
| Float target | 13.6V |
| Rebulk threshold | 12.8V |
| Absorption voltage band | ±50mV |
| Bulk-to-Absorption qualified voltage | 10s |
| Valid absorption time | 7200s (2h) |
| Maximum absorption wall time | 14400s (4h) |
| Continuous below rebulk | 60s |

These are the previous proposed parameters, not accepted operational settings. User has not provided exact battery models or inverter settings here. Actual qualified Vbat, temperature/permission, high-current calibration, control reserve, independent disconnect/backfeed protection and profile settings must be settled before activation. Current bench ADC measures VOUT, not an independently validated Vbat channel. Do not feed its values into the profile as actual battery measurements without verifying the topology. No automatic startup.

`ChargeProfile`: two uint16 second counters plus state and reason (6B on tested host ABI), no heap, float arithmetic, EEPROM, temperature model, extra gain estimator or independent actuator. Config 8 uint16 fields (16B), caller supplies explicit immutable configuration; no default operating parameters compiled in. `charge_start` only explicit authorization edge, from OFF; choose FLOAT if Vbat>rebulk, BULK otherwise, avoiding repeated full absorption after reset. Bulk reaches Absorption after qualified voltage duration even if another source supports Vbat. Absorption accumulates valid seconds only at target band with own positive current above qualified noise, pauses on valid off-target/zero-current conditions; separate wall timer bounds duration. Complete vs timeout reasons differ; neither proves full SOC. Float returns constant lower target; low Vbat must persist for rebulk interval, transient dips reset counter. STOP requests zero, unsafe/stale/invalid permission latches INHIBIT; STOP or periodic calls cannot clear inhibit or re-arm. Physical disconnection is not implied by zero target. Explicit reset/commissioning and power loss policy outside kernel. Caller must evaluate permission every sample and provide exactly one tick per real elapsed second with whole-second qualification; no loop-count time approximation, replay or catch-up. Tick generation, ADC validity/NTC/true current/permission wiring, state telemetry and MCU resource integration are NOT implemented yet. Counters support 65535s (18h12m15s) max per configured interval; no wrap at maximum under normal transition.

## Tests

`test/host/test_s72.c`: real kernel transitions, 2h accumulated and 4h wall timeout, interrupted qualification, external source without own current, 60s continuous rebulk, reset/stop/inhibit, invalid config/ADC sentinel, no timer reset by repeat start, boundary counter65535, immediate unsafe priority without second tick. Three synthetic unloaded PSU map-model transitions14.2→13.6V at lags2/4/8 (not actual battery qualification). Candidate ee60e95; CI pending at writing. No claim about additional Flash cost in active AVR: unlinked host kernel. Prior active next-branch retarget build3536B, running test branch3322B. Further integration must measure actual combined Flash and stack budget. Prior current reserve CI49182377520 passed characterization, not operating qualification: synthetic working90/95/100/105W exceeded nominal105W in0/1/2/3 of3 lags, only2/3 final in band each; no working margin selected. No new safety thresholds or real charging commands.
