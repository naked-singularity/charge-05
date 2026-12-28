# CCCV-A1 — experimental candidate, not an assembly release (2026-12-28)

## Actual scope

This is a **separate** KiCad document, derived from CV-A2 without changing CV-A2. U1A remains the previously exercised CV amplifier, U1D remains the ADJ driver, U1B changes from its former grounded follower to an analog current comparator. Two 1N4148 diodes D2/D3 connect their **cathodes** to V_CMD and their anodes to CV_OUT/CC_OUT. This is a conceptual high-command selector, **not** a qualified safe-start circuit. S72 inhibit, power-path disconnect and reverse-current blocking are not included; their agreed staging is unchanged.

U1B pin 5 (+) is CC_SENSE; pin 6 (-) is CC_SET; pin 7 is CC_OUT. **Detected and corrected drawing mismatch:** the initial exported candidate mistakenly carried CV-A2's ADC_I observer connection to U3.3 (PA5/AIN5, SOIC14 pin 3). CCCV-A1 now moves ADC_I to U3.9 (PB0/AIN11, SOIC14 pin 9) and marks U3.3 unconnected. The real physical wiring must still be checked before assembly. A separate branch R28=10k, R29=10k divides ADC_I by two, C13=1u filters the midpoint (nominal Rth=5k, tau=5ms, fc≈31.8Hz). This assumes the ACS module can drive an additional 20k load, which **has not been verified**. The schematic's pre-existing ADC_I diagnostic branch remains electrically present, but its physical pin assignment is unresolved.

The candidate CC_SET uses a **fixed** VDD-derived divider R30=1k + R31=10k above R32=4.7k; C14=100n across R32. Nominal at 5V: VSET=5×4.7/15.7=1.4968V. For a nominal 2.500V ACS zero and nominal 100mV/A, VSENSE=1.250+0.050×I[A] V, so the *nominal* crossover is **4.936A**. It is NOT an adjustable or calibrated current target. A raw ACS zero change of +10mV shifts the trip by -0.10A; an op amp 5mV input offset corresponds to 0.10A; supply drift and sensor tolerances add further error. The fixed divider is **not** the required zero-tracking reference. This candidate is an electrical topology illustration pending a better reference design, not the complete user-requested controller.

The CC op amp currently has no proven compensation. Its saturating comparator behavior, diode handoff, sensor disconnect, power-up, supply failure, low-load voltage and current limit below passive PSU floor have **not** been validated. Do not connect a battery or inverter; do not mount this revision as a qualified CC limiter. The previously approved S72 inhibit remains a separate post-tuning stage.

## Functional schematic placement

The CCCV-A1 CC sensor divider R28/R29 and its shunt capacitor C13 are placed adjacent to U1B, with a continuous orthogonal wire from their midpoint to U1B pin 5 (+). The CC reference R30/R31/R32 and C14 are also adjacent to U1B, with a continuous wire from their midpoint to U1B pin 6 (-). The D2 diode is wired directly to the U1A CV output, and D3 directly to U1B output, using orthogonal wires. Only the common V_CMD output of the diode OR remains a net label because it serves the separate U1D actuator stage. This is a drawing-only change intended to preserve the original netlist; the hardware CI netlist and ERC are required to verify that invariant.

## Mechanical/electrical verification

The source was generated through the GitHub API and checked for balanced S-expression parentheses and presence of the new symbol/reference/label text. This **does not** prove KiCad parsing, pin connectivity, field overlap, electrical rules, simulation stability, inventory suitability or physical behavior. No `kicad-cli`, `pio`, or simulator executable is available in the present container; GitHub clone DNS also fails. The previous calculation-only host test is not hardware qualification. The schematic's experimental title and this document must not be interpreted as an ERC pass.

## Next engineering gates

1. Run KiCad 10 schematic parser, ERC and XML netlist export on CCCV-A1; compare with CV-A2 and explicitly verify every U1 pin, D2/D3 polarity, all ACS divider nets, no accidental shorts, and every passive value. Fix any connectivity/overlap defects.
2. Replace the uncalibrated fixed CC_SET with a practical zero-tracking adjustable current command using verified available pins/components; establish a command path without changing the proven CV command/ADC map inadvertently.
3. Calculate and validate CC loop compensation and crossover with the actual LRS/ADJ/S72 and ACS dynamics, including fault and startup states.
4. Implement corresponding firmware, bridge, Qt Tests and offline regressions only after a coherent electrical setpoint/interface is established; run compiler/host/CI. Physical trials need operator participation and independent limitations.
5. Leave CV-A2 untouched and do not merge this feature into main without explicit approval.

## Current branch publication

CCCV-A1 was committed to feature/analog-cc-cv-az324 at 57842eddadf679beb9e1dfa3f44fd5b78a4e027b. This is **partial implementation**, not acceptance.
