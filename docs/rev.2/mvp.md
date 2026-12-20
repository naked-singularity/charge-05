# Rev.2 supervised MVP — decision and evidence register

This is the entry point for the proposed supervised MVP. It is not a wiring guide, a production release, or authorization to connect a battery or inverter. The active `s72-uart` bench is not a charger. Its wiring, thresholds and calibration do not replace the production contracts. The linked source snapshots preserve the work of the parallel documentation branches; recommendations and candidate values in those snapshots are not approvals.

| Area | Disposition | Open before integration |
|---|---|---|
| Charge disconnect | **Accepted principle:** normally open relay in the positive charging branch, de-energized after mains loss; common return retained. [ADR-0064](../decisions/0064-mvp-relay-disconnect.md) supersedes the deferral of the MVP relay in ADR-0019 only. [Design and risk review](mvp-power-safety.md). | Select and verify the relay and driver, coil supply, release despite battery backfeed, DC interruption, contact welding, fault and STOP response, no automatic re-arm, fusing and independent manual isolation. PWM zero is not physical isolation; a closed relay does not block reverse current. |
| Measurements | **Proposal:** [measurement ADR draft](../decisions/mvp-measurements-proposal.md) and [design/calibration handoff](mvp-measurements.md). ADR-0021–0023 still govern the existing design; the C9 DNP and actual NTC beta proposals do not change the BOM. | Calibrate both voltage readings, identify the sensor and quantify current error across range and temperature; verify absence of unsafe backfeed and behavior on sensor faults. Charge-branch current is not net battery current when other paths conduct. |
| Cooling | **Proposal:** [fan, NTC and thermal gates](mvp-cooling.md). ADR-0044 establishes the priority, not the fan supply, thresholds, or actuation. | Resolve the fan's dependence on source-side isolation, verify sensor mounting/lag and fan-loss response, and qualify the thermal envelope in the intended enclosure. |
| Control and qualification | **Plan:** [parallel work and supervised MVP sequence](mvp-parallel-sessions.md); [full release proposal](release-roadmap-proposal.md) is a longer-term plan, not a second source of decisions. | Qualify local control and independent safe stop before integrated testing; Axon and the virtual battery are bench tools, not proof of a real battery cycle or autonomous operation. |

[ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md) still governs the project envelope: 105 W project ceiling, independent 10 A current ceiling, 14.5 V PSU setpoint ceiling, 14.2 V future battery target ceiling. These are not hardware qualifications or permission to use the modified PSU beyond its validated limits.

## Schematic and assembly readiness

| Artifact | Readiness |
|---|---|
| [Draft logical netlist](rev2-draft-netlist.json), [draft BOM](rev2-draft-bom.md), [connectivity drawing](rev2-draft-connectivity.svg) | Direct S72 design draft under ADR-0028. The W1 link still bridges the positive path; the accepted ADR-0064 relay principle is **not implemented** in these artifacts. They are not a current MVP assembly package. |
| [Editable EasyEDA Standard schematic and generated SVG/CSV](schematic/README.md) | Historical LM258 topology, stale for ADR-0028 as well as the MVP. Do not use for assembly. |
| [Perfboard variants A–D](perfboard/README.md) | Historical layouts; no validated placement or routing for the updated S72 and MVP. |
| [FB intermediate checkpoint](fb-intermediate-baseline.md) | Physical evidence for a specific S72 bench configuration and test scope. Not the production schematic, nor evidence that the relay, fan, sensors or fault response are qualified. |

Design work is deferred. The relay/driver implementation, mains-loss detection, reverse-feed protection and fan supply remain undecided. This register preserves their status for future design review; it does not schedule a design step or change hardware or firmware.
