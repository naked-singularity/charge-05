# ADR-0064 — AZ324 analog CC/CV feasibility gate

Status: **proposed; isolated ADJ surrogate implemented in KiCad and simulated; connected regulator, active firmware and GUI tests not released.** Scope: `feature/analog-cc-cv-az324`, branched from the user-confirmed local `axon-batterry` at `60c1eee`. Does not replace ADR-0028, the existing Axon work, the production pin map or accepted safety limits.

## Decision and reason

Retain the AZ324P-E1, S72, ACS712-20A, two 1N4148 selectors and LRS-100-12 as the engineering candidate. Qualify only the local ADJ direction, static headroom and compensation on an independently powered passive emulator first. The existing ADJ network only raises VOUT above its passive floor. It cannot disconnect the power branch or guarantee commanded low/zero current into a sink below that floor. Rgs and the existing OVP do not address that limitation. The present direct branch does not establish a physical `CHARGE_EN` function. The proposed cathode-OR selector additionally requests higher VOUT if both amplifiers are low or lose their outputs.

## Alternatives

- Direct selector-to-S72 removes the local loop but retains the same floor and the measured S72 nonlinear/temperature-sensitive gate response; not a safety fix.
- A default-off actuator inhibit plus independent hardware limiting is the smallest candidate for the no-battery bench. Require separate approval for this implementation; no guards are removed.
- A normally-off series disconnect with reverse blocking and an enable envelope that excludes operation below available ADJ authority is the minimum charging architecture candidate. It does not supply continuous CC below the floor; if required, controlled precharge/current limiting needs a distinct agreed design.
- Keep the proven direct S72/digital path on all existing branches. No automatic integration.

## Acceptance gates

[Design, calculations, isolated BOM, netlist and stage gates](../rev.2/analog-cc-cv/README.md). Before a connected implementation: prove actual AZ324/S72 range and startup behavior; agree physical inhibit, independent limits and charge path; characterize a bounded LRS step response; qualify ACS and sensor failure detection; then implement the isolated firmware and existing Qt Tests integration with no live default. Active CC/CV crossover and physical fail-safe require separate approval and evidence. No battery, inverter or exposed-mains work under this ADR.
