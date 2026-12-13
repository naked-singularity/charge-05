
# Current next step — bidirectional UART bench

Read [ADR-0047](../decisions/0047-s72-host-autotest.md) first. Final software CI49133201916 PASS, active single s72-uart build 3886 B. Old physical test logs use PB3 PWM. Move PWM to PB1/pin8, leave both UART signals disconnected during upload, C945 collector to PB3/pin6 only after verifying firmware. Update axon without overlay and start bridge. Test manual12V, remote SET/STOP, local button override and disconnect expiry at no load, then auto12V and optional upper range unloaded only. ZIP current session via Qt. No new hardware testing performed by agent. Earlier steps below are historical.

# S72: состояние стенда и план продолжения

Дата: 13.12.2026. Актуальная рабочая прошивка — упрощённый Adaptive FB v5, rev-2; исходный v5 — неизменный эталон. Firmware integrated at 21b7324; measurement commit 56aad3f; CI 49110637505 PASS. User confirms upload and physical tests. Это диагностический стенд без АКБ/инвертора, не зарядный контроллер и не допуск к эксплуатации.

## Согласованные приоритеты (13.12, после температурного теста)
- Нагрев S72 — нештатное возмущение, не целевой режим. Пользователь намерен минимизировать нагрев всего устройства, предусматривает управляемый вентилятор. Реализация, точка датчика, пины, управление и пороги пока не согласованы; не переносить температуру корпуса S72 на температуру батареи. Не повторять искусственный нагрев без конкретной причины.
- Сохранить v5 как физически проверенный baseline. Пользователь согласовал упрощение с условием несущественного ухудшения работоспособности. Не добавлять сложность ради скорости VOUT или точного центрирования HOLD. Пределы, защита, ADC, RC, hardware map остаются прежними.
- Цель устройства — управление зарядным током при ограничении напряжения и мощности, полноценный CC/CV+Float (ADR-0025/0026). Текущий voltage-only FB — диагностическая исполнительная подсистема. Ток ACS712 пока рассчитывается на axon, MCU получает raw, но не использует его в обратной связи. Не считать CC реализованным. Конкретные уставки/алгоритм/охлаждение согласуются отдельно.
- Позднее пользователь планирует расширение верхнего напряжения подбором резистора; этап ещё не начат, номинал и новый диапазон не утверждены. Rlim=2.2k текущий, R0=10k стендовый (production ADR-0028 первоначально 4.7k). Паспорт LRS 10.2–13.8V, 16V выходные конденсаторы и OVP 13.8–16.2V — обязательные ограничения для отдельного анализа. Не менять OVP, не подбирать номинал без оценки статического диапазона, допусков и безопасных пределов; при отсутствии подтверждения повышенного диапазона нужен подходящий источник.

## Фактическая конфигурация
- R0=10k, passive output ~9.92V (below rated LRS minimum; only existing bench data), Rlim=470Ω selected for current trial, gate RC=10k/10k/10uF; no RV1.
- ATtiny404 SOIC14: VDD1, GND14; PWM PB3(6); UART OD TX PB2(7), 3.3V pullup at axon; PA1(11) VOUT ADC 6.8k/2.2k/0.1uF; PA2(12) LED; PA3(13) button; PA0(10) UPDI; PB0(9/AIN11) ACS712; PA5(3/AIN5) NTC 10k divider to shared VDD, 0.1uF; PA4(2) former VGS diagnostics no longer sampled, PB1(8) unassigned. PA6(4)/PA7(5) unused on bench. Production pinout ADR-0021 distinct.
- ADC calibration INTREF=2498mV, gain Q14=16262, offset=-20mV, CAL=1. VOUT target12–14.5V, software OVP>=14.8V, LOW<8V outside boot grace. Direct FB fault duty=0 is not physical disconnect.
- ACS712-20A bench Z=2048, G=83.75 sum counts/A. Host signed current; independently checked at .45/.23A after fit at2.10A, +26/+11mA. >2.1A extrapolated; user prefers ACS values in new reports, preserve earlier DMM historical.
- TTC05103 assumed 10k B4050, raw/ohms/temp_mc on axon, estimate of case temperature; no individual calibration or temperature control. NTC replaces VGS word14 (flag bit4); ACS sum word16 (bit3), frame32B 9600 unchanged.
- Main s72-uart 3876/4096B Flash; autotest 4046/4096B; CI49117956890 PASS, static stack estimate only; actual cycle/stack high-water unmeasured. Keep these two profiles only. monitor/run single Qt client, SSH to axon, recording and New session. No Grafana. Do not upload without disconnecting UART PB2(7); no fuse edits. See README for commands.

## Evidence and limitations
- [Voltage calibration](../calibration.md); [ACS calibration](../measurements/2026-12-13-s72-acs712-calibration.md).
- [v4 load steps/power cycle](../measurements/2026-12-13-s72-adaptive-v4-load-steps.md); [v4 dynamic strip](../measurements/2026-12-13-s72-adaptive-v4-heating-strip.md).
- [v5 thermal and load tests](../measurements/2026-12-13-s72-adaptive-v5-thermal-load.md): 14656 frames, no operational faults/LIMIT/gaps. Thermal 27.6–54.6°C EST, PWM min2606 vs2692 initial loaded, 96 REHOLD incl load. At 13V ~3A median REHOLD connect/remove4.979/3.808s vs v4 8.684/4.224s, sampled extrema12.602/13.438V. At 12V ~2.44A first connection missing, first removal repeated HOLD. Not controlled matched A/B. No individual temperature calibration, junction measurement, simultaneous DMM reference or scope fast peaks. Warm zero not captured. Keep raw user logs locally; repository stores derived results and source filenames per AGENTS, not raw JSONL. 
- Prior [v5 implementation and CI](adaptive-fb-v5.md), [proposal history](adaptive-fb-next-proposal.md).

## Ordered remaining work
1. Completed: simplification/resource audit and candidate physical regression; [report](../measurements/2026-12-13-s72-fb-simplified-regression.md), [ADR-0045](../decisions/0045-s72-shared-evidence.md). Dedicated v5 long-HOLD reference absent; candidate first long regression sufficient for current diagnostic decision; do not claim matched A/B or repeat without reason. Higher current/scope/true loaded power-on separate qualifications.
4. Separate upper-range hardware stage when user ready: characterize R0/Rlim and maximum reachable voltage within safe limit, assess LRS rating, output caps, protection, component tolerances and power/thermal margin. Agree target, resistor and test protocol before any modification. Keep existing software ceilings until approved hardware envelope verified. Start with no/small rated DC load, stepwise qualification, then repeat representative dynamic tests. Do not bypass protections or infer 14.4V/100W capability from current tests.
5. Prepare current-first control: evaluate ACS raw MCU conversion and signed/invalid handling, current target -> bounded actuator action constrained by independent VOUT ceiling and P<=allowed budget; maintain CV/Float. Need calibrated V_PSU/V_BAT channels and production pinout, current range validation incl low and higher currents, transient response, safe minimum/saturation (actuator cannot force zero current), reset/fault cases. Separate design and agreement of controller contract; validate current regulation on controlled load before any battery. Do not add CC via Orange Pi, no MCU dependence on monitor.
6. Thermal design: plan fan/temperature sensing at representative hot components, choose drive/pin, power budget, failure response, thresholds/hysteresis separately. Verify natural heating and cooling at progressively higher validated loads, not more artificial S72 stress without need. Temperature compensation of battery voltage requires battery sensor/decision, not NTC on S72. NTC failure must not masquerade as safe temperature; agreed thermal actions before production.
7. Finalize production schematic/BOM/assembly against ADR-0028 and later approved upper range, production V_PSU/V_BAT/ACS/NTC/power interfaces, independent safety/physical disconnect/backfeed/fuses. Develop full charger profile and qualify on DC loads. No battery until explicit safe commissioning review. Higher current 5–7A and upper range are not yet approved or validated; 100W budget not guarantee of safe operation.

## Resume instructions
New chat in Charge-05 project: "Продолжаем Charge-05, rev-2. Прочитай AGENTS.md, docs/status.md и docs/rev.2/bench-handoff.md. Упрощение FB завершено. Следующая задача — согласовать этап верхнего диапазона или current-first управление; сохрани v5 baseline." Verify remote HEAD; if user chooses upper-range stage instead, consult ADR-0025/0028 and measurements, do not modify before agreeing conditions. Read current source/test/CI before code changes. Save any new measurements and accepted decisions in repo; do not rely on long chat memory alone. Local uncommitted changes on user's computer not checked by connector. No raw logs copied into repo.

## Simplification completed

[Audit](fb-simplification.md), [physical regression](../measurements/2026-12-13-s72-fb-simplified-regression.md). CI49117956890 PASS, 3876/4046B Flash; exact v5 host trace/models and partial physical validation. rev-2 accepted for diagnostic bench; v5 preserved at 2c45bc7. 3.5KiB goal unmet, no further unsafe simplification. Next stage requires separate agreement on upper-range hardware or current regulation contract. No firmware/hardware changes beyond verified candidate.

## Current next stage

User selected upper-range research; [calculation and first-stage plan](lrs100-upper-range-plan.md) supersedes only the earlier sequencing. No changed nominal confirmed; current firmware/OVP intact. Four output caps are documented replaced with 35V, remaining ratings/thermal/ripple not fully qualified. Verify common82 and Rlim step before internal Rpar modification. NTC optional for short no-load characterization, required thermal instrumentation for later loaded qualification.

Current trial supersedes earlier bench ceilings: [ADR-0046](../decisions/0046-s72-upper-range-145.md), Rlim470, Rpar1030k retained, common82 not observed/recalled, NTC disconnected/pull-up retained. Default auto14.5V only supervised unloaded; no-load manual DMM steps first. Do not infer actual 14.5V capability or use battery. CI pending.

First 470Ω trial [measured](../measurements/2026-12-13-s72-470r-145v-unloaded.md): CI PASS, unloaded14.5V HOLD achieved mean14.476V at PWM3084, 29.8s stable. Full-on ceiling/absolute DMM accuracy not measured. Current stage optional supervised unloaded auto with DMM; Rpar unchanged until separate review. No battery/inverter.

## Next branch candidate: bidirectional UART

[ADR-0047](../decisions/0047-s72-host-autotest.md): PB1/pin8 PWM, PB3/pin6 inverted RX via C945, OPI remote host and GUI ZIP. Candidate branch until CI verifies resource limits. [Old autonomous auto14.5V completed](../measurements/2026-12-13-s72-470r-145v-autotest.md). First verify electrical levels, new PWM passive/start, manual12V, remote12V SET/STOP and local takeover, actual lease timeout by disconnect, then supervised unloaded auto staircase. Keep 14.8V trip, Rpar and all ADC/control unchanged. Never force PWM or use battery.


13.12: CI [49132740505](https://github.com/naked-singularity/charge-05/actions/runs/49132740505) PASS on 5046b42. AVR manual/remote 3920/4096 B Flash (176 B free), static SRAM 73/256 B; calibration-locked 2448 B/73 B. Exact historical v5 control trace/model comparisons PASS; 32 Python tests including PTY end-to-end command ACK/STOP/disconnect, 4 Qt smoke tests, shell/docs links and C tests PASS. No hardware validation of new PWM/RX/timing/lease. Old manual 3876 B, old auto4046 B; new remote costs 44 B vs manual, saves126 B vs auto. Cosmetic click acknowledgment removed and LED phase runs continuously, state/fault patterns retained. No changes to regulator/ADC/voltage safety limits. Final software candidate accepted for supervised unloaded bench verification; no battery/inverter.

**Final reconciled build**: a01eaa44, [CI49133201916](https://github.com/naked-singularity/charge-05/actions/runs/49133201916) PASS; 3886/4096 B Flash (210 B free), 74/256 B static SRAM, calibration lock2440B/74B. +10B vs old manual3876, −160B vs old auto4046. C/32 Python including PTY/4 Qt/links/shell and exact v5 trace+models passed. Both histories retained, no force. Firmware and OPI/GUI must be upgraded together; prior parallel protocol incompatible. Actual UART RX, stack/cadence and hardware lease still pending. Do not run load/battery tests before the physical gate.

First UART feedback: [measurement and recovery](../measurements/2026-12-13-s72-uart-first-control.md). Retest repeated SET/STOP at12V, remote13V, ZIP during HOLD and disconnect before full auto. Do not assume RX root cause confirmed; inspect new diagnostics. No changes to regulator or circuit.

Final recovery candidate e542f10: [CI49137843513](https://github.com/naked-singularity/charge-05/actions/runs/49137843513) PASS, 3916/4096 B Flash, 75/256 B static SRAM, locked2470B. 35 Python and 5 Qt tests (including live ZIP/confirmation reset and repeat SET/STOP), C parser/ADC/control tests, exact historical v5 comparison, AVR builds, links PASS. Actual RX improvement and hardware retest pending. No regulator/threshold changes.


13.12 clarification: for routine SerialUPDI updates of current s72-uart on already installed PB1 PWM/PB2 open-drain TX/PB3 C945 RX wiring, both UART lines may remain connected if both devices are continuously powered and remote control is stopped (PWM=0 confirmed). Initial migration, unknown firmware, power cycling or OPI reboot still require signal disconnection. User reports prior uploads without disconnection; this clarification does not constitute a new hardware test.

[Latest physical UART recovery trial](../measurements/2026-12-13-s72-uart-recovery-host-autotest.md): manual control and ZIP successful; host auto failed at12.9V due to repeated HOLD loss, not recorded UART errors. Repeat unloaded13.5V auto/manual12.9V dwell before further regulation changes, then disconnect check at12V. No new implementation.

Additional matched-stage analysis in latest UART recovery report: drift and lower required duty precede last RX polling fix; rare ACS spikes also predate fix. Compare repeated unloaded auto and manual12.9V dwell with bridge commands stopped vs remote control, DMM and temperature/secondary scope where available. Do not change RC or widen HOLD solely to pass test.

Second autotest: [report](../measurements/2026-12-13-s72-host-autotest-second-failure.md). User intends relocate C945 emitter from ADJ vicinity to MCU ground; compare identical unloaded auto/manual tests before other changes. HOLD/FAILED is previous result, not fault. No implementation change.

Latest reverse UART loss: [report](../measurements/2026-12-13-s72-rx-loss-ground-trial.md). Verify C945 connections and idle levels before further autotests; remote STOP not working. Manual control still works. No firmware change.

Latest [12V autotests](../measurements/2026-12-13-s72-host-autotest-12v-transients.md): reverse UART operational again in two runs; DONE at12.1V does not qualify stability. Prioritize matched local/remote12V dwell and independent secondary voltage measurement, record actual ground wiring, no further hardware/algorithm changes until isolated.

Latest [clean 13.5V host auto](../measurements/2026-12-13-s72-host-autotest-135v-recovered.md): no voltage-regulation instability in new trial after user's contact check/reconnect, C945 emitter common GND bus. Await 14.5V no-load result; ACS spikes persist, investigate before CC/CV. No code changes.

Latest [clean 14.5V host auto](../measurements/2026-12-13-s72-host-autotest-145v-recovered.md): successful second clean full sequence, no need to tune voltage regulator or RC for this result. Keep current configuration; verify lease disconnect at12V and current measurement/normal-range loads before CC/CV. No loaded upper range or battery.

## FB closure plan

User selects future battery ceiling14.2V and ~15V FB capability. [Completion plan](fb-completion-plan.md) supersedes earlier sequencing, not safety limits; choose/confirm Rpar then unloaded regression, failsafe, staged loads, thermal and closure. No modification confirmed; current configuration unchanged.

Updated [FB completion plan](fb-completion-plan.md), [ADR-0048](../decisions/0048-fb-final-load-autotest.md): 220k selected; stage1 installation confirmation, stage2 clean14.5V archive; fail-safe then guided heating-strip runs. No LED or extra load. Firmware unchanged.

Guided load-test implementation candidate be4363f: update OPI bridge and Qt together only after passing CI; no AVR upload. One strip first, then two parallel. Follow persistent prompts; no manual ACK. Thermal dwell integrated into second run. Actual 220k installation and clean post-change unloaded auto remain pending.

Load autotest software: [CI49148948257](https://github.com/naked-singularity/charge-05/actions/runs/49148948257) PASS on be4363f (39 Python, 5 Qt, C, exact v5 traces/models, AVR 3916/4096 B Flash and 75/256 B SRAM, unchanged firmware). Expanded four-voltage one/two-strip full-sequence test 8156796 [CI49149120185](https://github.com/naked-singularity/charge-05/actions/runs/49149120185): Python regression step PASS, remaining CI pending at documentation time. No physical load-test verification. Update OPI bridge and GUI together; no MCU reflash. Rpar220k installation and post-change auto14.5V still pending.

## Current gate

[Post-220k successful auto](../measurements/2026-12-13-s72-220k-145v-autotest.md): stages1/2 CLOSED; no repeat needed. Next fail-safe at12V unloaded, then guided one/two-strip load tests, thermal dwell. No firmware change.

[Stage3 accepted](../measurements/2026-12-13-s72-220k-failsafe.md): next stage4 guided Load autotest, one heating strip first, then two parallel with integrated thermal dwell; preserve safety limits. No repeat unloaded auto or firmware upload required.

[One-strip guided test passed](../measurements/2026-12-13-s72-220k-one-strip-load.md). Next two strips parallel and integrated thermal dwell; current guard6A unchanged. User already running second test. One strip peak4.155A estimated; no guarantee two stay within6A. No reflash.

Latest [ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md): two-strip attempt hit old6A guard; updated host envelope10A/105W, no AVR changes. Repeat two-strip test within independently limited load/current/power; do not raise guard again merely to pass. Stop on excessive heating/instability, no battery/inverter. [Report](../measurements/2026-12-13-s72-two-strip-6a-stop.md).

Software checks for372b080: [CI49158178719](https://github.com/naked-singularity/charge-05/actions/runs/49158178719) PASS. Physical two-strip retest pending. Update local GUI and axon bridge together; no AVR upload.

13.12 user clarification: normal current/power limiting must reduce effective VOUT on ATtiny and recover without FAULT; true safety faults retain stop. [ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md) updated. Estimated two-strip power at14.2V ~105.6W mean/118W peak from doubled one-strip data, not measured. Proposed finish FB at safe achievable two-strip ceiling (start13V if independently limited), thermal dwell; defer CP-limited14.2V scenario to current-control stage. Existing guards unchanged; no new firmware or stage closure.

[Two-strip 13V interruption](../measurements/2026-12-13-s72-two-strip-premature-connect.md): premature load change during baseline, not power limit. Wait for CONNECT prompt. Local monitor error visibility fix candidate4c373a0; no OPI/MCU update required.

Monitor result visibility 4c373a0: [CI49159481148](https://github.com/naked-singularity/charge-05/actions/runs/49159481148) PASS. No host bridge or MCU changes, no physical GUI retest. Local client update only.

[Stage4 accepted](../measurements/2026-12-13-s72-220k-two-strip-power-limit.md): two strips through13.5V, expected106.353W power stop at14.2V. Next stage5 supervised20min thermal dwell and warm removal; select13V on existing Load autotest for more margin, monitor temperature and independent I/P. No need to repeat full14.2V two-strip test; defer to CC/CP. Stage6 closure pending.

## Current checkpoint — 13.12.2026

All six FB milestone gates accepted within tested scope. [Thermal report](../measurements/2026-12-13-s72-220k-thermal-dwell.md), [intermediate baseline](fb-intermediate-baseline.md) and reference branch `checkpoint/fb-v5-20261213`. Next session user-directed algorithm tuning, then current-control stage. No additional physical tests requested now; preserve limits and distinguish unverified items. No firmware or hardware changes.

## Follow-up after R0 change

[ADR-0050](../decisions/0050-fb-lower-target-lean-telemetry.md), [new unloaded auto](../measurements/2026-12-13-s72-r0-15k-145v-autotest.md): actual R0=14.9k nominal15k, passive8.94V; frozen checkpoint retains old10k. User wants lean UART on axon and remove arbitrary 12V startup. Proposed bench FIRST10V and production V_BAT/current-based start, protocol range change separate. Candidate feature/uart-lean-v3 awaiting CI/size/physical gate; no battery/inverter, no altered limits. Use actual modified PSU measurements, not original adjustment range as current capability.
