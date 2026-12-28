# CC/CV implementation gates — 2026-12-28

Status: **engineering assessment only; no new CC/CV schematic, firmware, or physical release**. This note records the verified repository constraints and the unresolved implementation boundary, so a subsequent agent must not mistake a conceptual CC design for a validated circuit.

Source baseline: feature/analog-cc-cv-az324 at 0f8117196b910385395f3d226724ef0a7302249e; main at 396b543cdce6dcdb60682f231939322e3c162d0c. Read the current branch heads again before editing. Primary documents: AGENTS.md, docs/decisions/0064-az324-analog-cc-cv-feasibility.md, 2026-12-27-minimal-cc-cv-decisions.md, 2026-12-27-cc-design-calculations.md, 2026-12-27-cv-to-cc-handoff.md and CV-A2.kicad_sch.

## Established requirements

- Preserve CV-A2.kicad_sch unchanged; create a complete, independent CCCV-A1 schematic after electrical net/pin review.
- Analog CC: AZ324P-E1 channel B, ACS712-20A; retain the existing CV channel A and local ADJ channel D and existing diode-selector concept unless actual connectivity invalidates it.
- S72 inhibit is approved as a later step **after** ordinary CC/CV tuning. No installation or activation authorization here. Independent power-path disconnect and reverse-current blocking are a separate later design stage.
- Existing R8=10k passive ADJ path is retained pending measured need to change. The operator removed obsolete R1/R2 and reports CV setpoint attainment restored; PA3 ADC discrepancy is diagnostic, not a CC blocker.
- Minimum permitted load voltage is 10.5 V; passive PSU target approximately 10.0 V. No battery/inverter experiments authorized.

## Quantitative feasibility bounds (not measured performance)

ACS712-20A nominal positive sensitivity is 100 mV/A. With a separate 1:2 branch, the CC comparator sees nominal 50 mV/A: 1 A = 50 mV above its *measured and appropriately scaled* zero. A 5 mV comparator offset corresponds to 0.10 A input-referred current error before sensor drift, reference mismatch, resistor tolerance, noise and gain errors. Do not generate CC setpoint as a ground-referenced 0–0.5 V without accounting for the ACS zero near VDD/2. An absolute 2.5 V zero assumption is not calibrated and not rail-ratiometric. The existing PB0 ADC current observation must not be loaded by the new analog filter.

At the proposed 10.0 V passive output and 10.5 V load, nominal voltage difference is only 0.5 V **before** branch wiring, ACS conduction loss and supply tolerances. For a hypothetical total series resistance of 0.1 ohm, 5 A would consume 0.5 V; this is an illustration, not a validated operating point. At lower load voltages or higher series losses the CC loop may saturate with S72 off while current remains above its setpoint. Software STOP and S72 off are not power-path disconnection. The LRS OLP does not establish a selectable charge-current limit.

## Design/validation gates remaining

1. Extract actual CV-A2 connectivity and full symbol pin mappings. Validate AZ324 A/B/D, supply pins, S72 gate, existing diode orientation and CV compensation before introducing any CC net. Review ACS physical module, FILTER population, direction, loading, supply and output path.
2. Select CC PWM/setpoint source **only after** verifying available S72/ATtiny pins, UART, ADC and firmware command budget. Preserve the current CV command/protocol and monitor Tests conventions.
3. Implement offset-tracking reference and bounded CC setpoint; document analog filter and compensation with calculations and actual passive inventory from the live components repository. Check startup, missing ACS, rail failure and open-circuit behaviour. Do not claim fail-safe without measured evidence.
4. Implement full independent KiCad schematic and compare to unchanged CV-A2; run actual kicad-cli ERC/netlist and review connectivity. Run firmware build and host/monitor regression tests. Do not claim these checks ran when they have not.
5. For first physical tests: no battery/inverter, disconnected power and continuity/pinout verification first, then isolated low-energy setpoint/ACS stimulus with S72/PSU disconnected, then only an independently limited resistive load under separately authorized conditions. Test CC regulation, CC-to-CV and CV-to-CC transitions, fault cases and thermal behaviour before contemplating a battery.

## Verification in this session

GitHub branch and source documentation were read through the connected GitHub API. Container git clone failed because github.com DNS was unavailable; no local KiCad CLI, compiler or host tests were executed. No new CC schematic or software is claimed. The note is an explicit incomplete-work handoff, not a design approval or physical build instruction.
