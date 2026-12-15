# Sampled mean-current integration — offline continuation
15.12; branch feature/axon-battery-surrogate, parallel checkpoint feature/axon-supervisor @ 6216e28fe2288327822dcfe15a1a8d0be5b9adb2. No merge/cherry-pick or changes to parallel files.

## Audit
The new mean128-10ms-v1 acquisition measures ~10ms at 500Hz, not the entire inter-frame interval. Baseline cadence was ~60ms; new cadence/latency/STOP timing unverified. Host receipt timestamp and reported fixture duty are not acquisition timestamps/readback. The original battery_feedback.Window requires contiguous, command-aligned interval means, which this stream cannot directly supply. Do not stretch a 10ms measurement into an asserted exact 60ms window. Do not use current_ma, substitute demand, or claim current_peak_ma is a conservative peak bound. See parallel docs/rev.2/current-mean-acquisition.md and monitor/opi/pwm_current_feedback.py at pinned checkpoint.

## Decision for offline prototype
Add battery_sampled.py alongside the strict continuous-window regression. No GPIO/UART/GUI/charger imports. Explicit Sample: seq (uint16), start_ms/end_ms (actual acquisition bounds, same monotonic domain as receipt/command time), vout_mv, zero-corrected mean_ma (integer), applied_duty (verified command held across the entire aperture, not readback), peak_bound_ma (independently qualified full-ON instantaneous bound), full_on_ma (qualified same-condition mean at full duty for gain scale, distinct from peak bound), qualified, guard_ok. Capture windows must be ordered/nonoverlapping, 1..250ms, gaps and capture-to-receipt delay bounded <=250ms; sequence wrap allowed; no missing/duplicate frames. Only synthetic or normalized offline samples currently available. A later source must establish aperture bounds, session, command epoch, baseline correction, actual cadence and independent limits; current decoder alone cannot attest these. If unavailable, do not enable actuator.

Charge accounting: credit measured window mean * window length; between consecutive qualified settled samples at unchanged command, estimate gap integral using trapezoidal interpolation of endpoint means. Mark these milliseconds estimated, not measured. Across command transitions/settling, or before first sample, do not fill gap; track excluded time explicitly. No claim excluded charge was zero or that SOC is an exact/lower-bound physical quantity. No integration across invalid sample, loss or unqualified coverage. Model charge cap unchanged. Existing conservative rejection of mean above model cap retained; no clipping. Separate decision cadence >=250ms from measurement cadence; after a duty change wait a configurable settling interval before credit/control (synthetic default 60ms, not hardware validated); zero demand overrides decision period. In-flight old-command windows do not drive new decisions; discard them and account as excluded; inconsistent known command is a fault. For offline only assume command applied at receipt; real integration must acknowledge actual apply time and requalify boundaries.

Regulation: inject a stepper implementing parallel pwm_current_feedback.feedback_step keyword interface (target_ma, delivered_ma, full_on_ma, duty, max_duty, qualified, deadband_ma, max_step -> duty/status/stop). No duplicate production regulator or import from unmerged branch. Offline test double can be used for contract tests; after explicit integration use parallel primitive and its own tests. Below-minimum stop from primitive is a reported limitation, not successful battery charge; latch OFF, no dither or restart. Existing one-channel, 14.2V, 10A and 105W instantaneous maximums unchanged; no permission to use these maxima physically. Independent guard/owner must stop immediately; sample controller only returns requested duty. Never use charger phases as input. Strict window path retained for reproducible existing replay.

Next: test delayed/old/overlapping/invalid captures, counter wrap, estimator accounting, independent voltage/current response and charger interaction offline. Actual physical alignment and calibration require parallel measurements and separate approval.

## Implementation and offline results
- `battery_sampled.py`: sequence, aperture, receipt-clock and command checks, explicit measured/estimated/excluded durations, separate decision and settling timers, fail-latched OFF, injected stepper. `BatterySurrogate.skip_to` reanchors explicitly without crediting missing charge. Off samples must be within baseline deadband; no charge credited from OFF noise. The strict-window implementation remains available unchanged.
- `battery_sampled_sim.py`: memoryless synthetic resistive load with nonlinear duty transfer and independent current-limited voltage source. Optional actual existing ChargeProfile as DUT; its state is only output/diagnostics, not battery input. Synthetic current_adc_sum generated from synthetic mean solely for the existing profile kernel interface; not a live conversion of old short current. Synthetic capture/receipt boundaries are known; never infer them from live receipt. No S72 dynamic response, heater thermal model, ripple, overshoot or physical stability claim.
- `test_uart_battery_sampled.py`: contract tests with explicitly marked test double; full prior CI [49524718397](https://github.com/naked-singularity/charge-05/actions/runs/49524718397) PASS on d0585d5 (123 UART/Python regression tests, 9 Qt tests, existing host/AVR checks). After default tuning, CI49525144583 failed three old test expectations (5pp instead of 1pp); fixed explicit scenario parameters and added conservative-step regression at 9241a84. Final CI49525496053 to be checked independently.
- Local cross-branch offline experiment: exact Git blob bytes reconstructed and verified via git hash-object (network git clone unavailable due DNS). battery_sampled ce8d3eeeedab5560d5f4b523f88c3c9b67b971b3; battery_sampled_sim 04bf7bb2597e372c152d054e57b276230865465f; battery_surrogate 1c707121fba31a08e1aff248cbd3b4408c087411; parallel pwm_current_feedback 930a307bc8e91d93813e708436c1e7274f7304ce from 6216e28. No parallel source committed/copied into branch, no merge. Ran actual Python primitive and adapter locally, no hardware.
    
| Synthetic source limit | Max step pp | SOC at 180s % | Excluded time % | Mean absolute current error, settled 20–60s mA | Estimated charge / synthetic true integral at 60s % |
|---:|---:|---:|---:|---:|---:|
|1000mA|1|96.89|25.48|268|65.1|
|1000mA|5|52.28|39.69|2259|57.9|
|1800mA|1|99.99|13.02|90|70.8|
|1800mA|5|99.99|12.28|490|67.2|
|2500mA|1|99.99|11.55|81|72.8|
|2500mA|5|99.99|8.25|62|74.8|
|3000mA|1|99.99|11.79|91|71.5|
|3000mA|5|99.99|4.28|31|88.9|

Default model30mAh, synthetic 14.2V setpoint, plant full-on3A at14.2V, 60ms cadence/25ms delay, settle60ms, decision>=250ms. All 8 runs complete without controller fault. True synthetic integral computed by summing mean times preceding 60ms command-hold intervals and subtracting last 25ms after capture; valid only for this memoryless fixed-voltage experiment. Excluded time produces substantial systematic under-credit during duty changes; do not report SOC as accurate real charge. The 1A limit case still exhibits quantized current/voltage oscillation; no stability proof. Slower 1pp reduces oscillation and improves charge coverage versus 5pp in strong current limiting; choose max_step=1 as conservative **offline** default (explicitly overridable), not a new physical limit or change to parallel primitive. With adequate source headroom 5pp responds faster. No PID, model/charge-phase coupling or fixed duty correction added.

Reproduce in a temporary offline directory with four exact modules above (do not merge branches automatically):
    from battery_sampled_sim import experiment, Plant
    from battery_sampled import SampledConfig
    from pwm_current_feedback import feedback_step
    from statistics import mean
    for lim in (1000,1800,2500,3000):
        for step in (1,5):
            fb, rows = experiment(feedback_step, seconds=180,
                plant=Plant(current_limit_ma=lim), config=SampledConfig(max_step=step))
            valid = [r for r in rows if 20000 <= r["end_ms"] < 60000
                     and r["status"] != "SETTLING"]
            print(lim, step, fb.model.soc, fb.excluded_ms,
                  mean(abs(r["mean_ma"]-r["demand_ma"]) for r in valid), fb.fault)

## Live integration gates / handoff
1. Mean acquisition physically qualified against independent reference, baseline/noise characterized, no current_ma fallback. Full-on gain reference and conservative instantaneous bound must be known separately at allowed voltage/temperature; observed current_peak_ma is not guaranteed bound. No need to command full ON at an unqualified point.
2. Capture time/aperture not currently in new wire payload. Need actual bounded capture-to-receipt latency and command apply timestamps, sequence/boot/session checks; conservative settling must exclude in-flight or mixed-command windows. Current offline adapter deliberately stops on overlap (it does not classify unknown/mixed captures as qualified). Decide how to represent intentional transition discard before live use; do not set fabricated exact timestamps from host receipt. Max-gap250ms is candidate stricter than existing .75s host guard, verify measured cadence/jitter; no weakening existing guards.
3. Evaluate quantized duty minimum/tail limitation and charge-estimator under-credit (65–89% of known integral at 60s in these examples); adjust acquisition coverage/estimator based on actual evidence, not to force BULK/ABS/FLOAT. No calibrated physical full-range/current-limit stability result yet.
4. Explicit review/merge, one shared duty primitive, one Remote fixture owner, immediate OFF on guard/STOP/lease/client loss, no competing test or direct GPIO. Physical adapter not implemented. No real battery/inverter or unattended operation.
