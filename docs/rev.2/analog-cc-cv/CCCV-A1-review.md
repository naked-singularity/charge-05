# CCCV-A1 — experimental candidate, not an assembly release (2026-12-28)

## Actual scope

This is a **separate** KiCad document, derived from CV-A2 without changing CV-A2. U1A remains the previously exercised CV amplifier, U1D remains the ADJ driver, U1B changes from its former grounded follower to an analog current comparator. Two 1N4148 diodes D2/D3 connect their **cathodes** to V_CMD and their anodes to CV_OUT/CC_OUT. This is a conceptual high-command selector, **not** a qualified safe-start circuit. S72 inhibit, power-path disconnect and reverse-current blocking are not included; their agreed staging is unchanged.

U1B pin 5 (+) is CC_SENSE; pin 6 (-) is CC_SET; pin 7 is CC_OUT. **Detected and corrected drawing mismatch:** the initial exported candidate mistakenly carried CV-A2's ADC_I observer connection to U3.3 (PA5/AIN5, SOIC14 pin 3). CCCV-A1 now moves ADC_I to U3.9 (PB0/AIN11, SOIC14 pin 9) and marks U3.3 unconnected. The real physical wiring must still be checked before assembly. A separate branch R28=10k, R29=10k divides ADC_I by two, C13=1u filters the midpoint (nominal Rth=5k, tau=5ms, fc≈31.8Hz). This assumes the ACS module can drive an additional 20k load, which **has not been verified**. The schematic's pre-existing ADC_I diagnostic branch remains electrically present, but its physical pin assignment is unresolved.

The candidate CC_SET uses a **fixed** VDD-derived divider R30=1k + R31=10k above R32=4.7k; C14=100n across R32. Nominal at 5V: VSET=5×4.7/15.7=1.4968V. For a nominal 2.500V ACS zero and nominal 100mV/A, VSENSE=1.250+0.050×I[A] V, so the *nominal* crossover is **4.936A**. It is NOT an adjustable or calibrated current target. A raw ACS zero change of +10mV shifts the trip by -0.10A; an op amp 5mV input offset corresponds to 0.10A; supply drift and sensor tolerances add further error. The fixed divider is **not** the required zero-tracking reference. This candidate is an electrical topology illustration pending a better reference design, not the complete user-requested controller.

The CC op amp currently has no proven compensation. Its saturating comparator behavior, diode handoff, sensor disconnect, power-up, supply failure, low-load voltage and current limit below passive PSU floor have **not** been validated. Do not connect a battery or inverter; do not mount this revision as a qualified CC limiter. The previously approved S72 inhibit remains a separate post-tuning stage.

## Functional schematic placement (2026-12-28 remote KiCad revision)

The original CV-A2 amplifier U1A and its feedback/compensation are unchanged. The U1B CC amplifier has been relocated as one **functional CC group** to the free lower-right region (U1B at 395,340 mm), together with the local ACS conditioning R28/R29/C13 (335/365 mm) and fixed CC threshold R30/R31/R32/C14 (455/485 mm). Local CC_SENSE and CC_SET label-only joins have been replaced by continuous orthogonal wires with explicit T-junctions. D3 is adjacent to U1B output, and D2 is directly adjacent to U1A output. Only distant ADC_I, VDD_5V, GND and the shared V_CMD are joined by labels. D2/D3 are rotated to make the anode face each amplifier; netlist pin numbers and connectivity are preserved.

Actual KiCad netlist export compared all **39 pin groups** before/after: exact match. KiCad ERC is not clean overall because of pre-existing legacy symbol library registration, off-grid pins and a single original dangling wire at 463,60 mm; the CC group introduces no new dangling wires. Project check.py reports zero field overlaps and passes the CCCV-A1 netlist pin audit. Four dedicated source tests pass. KiCad SVG and PNG render were exported on the operator's workstation for further visual review. This is schematic-layout verification only, **not** approval to build or energize the CC circuit.

## Mechanical/electrical verification

The source was generated through the GitHub API and checked for balanced S-expression parentheses and presence of the new symbol/reference/label text. This **does not** prove KiCad parsing, pin connectivity, field overlap, electrical rules, simulation stability, inventory suitability or physical behavior. A remote workstation with KiCad CLI and Python is now available; the earlier container-only limitation no longer applies. The previous calculation-only host test is not hardware qualification. The schematic's experimental title and this document must not be interpreted as an ERC pass.

## Next engineering gates

1. Run KiCad 10 schematic parser, ERC and XML netlist export on CCCV-A1; compare with CV-A2 and explicitly verify every U1 pin, D2/D3 polarity, all ACS divider nets, no accidental shorts, and every passive value. Fix any connectivity/overlap defects.
2. Replace the uncalibrated fixed CC_SET with a practical zero-tracking adjustable current command using verified available pins/components; establish a command path without changing the proven CV command/ADC map inadvertently.
3. Calculate and validate CC loop compensation and crossover with the actual LRS/ADJ/S72 and ACS dynamics, including fault and startup states.
4. Implement corresponding firmware, bridge, Qt Tests and offline regressions only after a coherent electrical setpoint/interface is established; run compiler/host/CI. Physical trials need operator participation and independent limitations.
5. Leave CV-A2 untouched and do not merge this feature into main without explicit approval.

## Current branch publication

CCCV-A1 was committed to feature/analog-cc-cv-az324 at 57842eddadf679beb9e1dfa3f44fd5b78a4e027b. This is **partial implementation**, not acceptance.

## 2026-12-28 follow-up audit

Actual KiCad 10 export at baseline 29d094d revealed C12.2 disconnected despite the earlier review. Split the U1A-to-D2 wire at (218,234.78) and added explicit junction; the only pin-group change is merging C12.2 into U1.1/D2.2 (pre-selector feedback). Removed an unused dangling CV_NEG wire stub. Netlist comparison after cosmetic edits is identical to the corrected netlist. ERC improved from 1 error/148 warnings to 0 errors/147 warnings (123 off-grid, 21 library, 3 external single-pin labels). Moved overlapping CV note and bottom notes away from title block, corrected obsolete headings and added CC heading. SVG/PNG visually inspected before final heading addition. Full grid/library normalization remains open; no physical validation.

Electrical audit proposals (not approved topology changes): CC threshold nominal 4.94 A, fixed; use a ratiometric adjustable reference with calibrated zero, qualify CC compensation and diode selector output swing/recovery. R30+R31 could be one 11k resistor if suitable stock; preserve ratio. R11/C9 and R28/R29/C13 interact: R11=1k with 20k DC load attenuates ADC_I by about 4.76% relative to ACS output (ignoring ADC leakage), so nominal crossover shifts to about 6.43 A rather than 4.94 A at 5 V. Consider moving CC branch before R11 or buffering; verify ACS loading and recalibrate. C13 1u with 5k nominal Thevenin gives 5ms, 31.8Hz ignoring upstream impedance. Sensor loss, startup, passive PSU floor and independent cutoff remain unresolved. No battery/inverter or loaded release.

Diagnostics: retain PA7 pin5 voltage, PB0 pin9 current, PA2 pin12 V_SET, PA4 pin2 V_CMD, PA6 pin4 ADJ_SENSE for tuning. PA3 pin13 CV_NEG and PA1 pin11 GATE are candidates for later removal after loop/actuator qualification; PA5 pin3 already free. Firmware/protocol not changed. Inventory components main 529dbed: Nippon Chemi-Con KME 1uF 50V radial, 5 available, zero reserved, user-reported stock. Suitable experimental C13 with positive to CC_SENSE, negative to GND; leakage 1uA produces about 5mV or 0.1A nominal error. Prefer low-leakage ceramic X7R if available; no reservation without approval. Datasheet https://www.kondik.cz/user/related_files/datasheet_nippon-kme.pdf .

## 2026-12-28 implementation continuation — verified partial change

At branch ef7902d the R28 input was incorrectly connected to filtered ADC_I, causing extra attenuation through R11. In CCCV-A1 only, relabeled R28.1 to ACS_RAW and attached ACS_RAW to the existing U4.5–R11.1 wire at (330,264.16); netlist now groups U4.5/R11.1/R28.1, while ADC_I remains R11.2/C9.1/U3.9. KiCad CLI ERC remains 0 errors, 147 warnings. No wiring/firmware change on the bench.

**Not yet implemented:** calibrated, adjustable and startup-bounded CC reference; CC compensation and crossover validation; a verified independent PWM pin and command protocol; host/monitor support. The proposed PA5/WO2 routing must not be assumed valid without the ATtiny404 pin multiplexing table and board mapping; TCA0 CMP1 already drives PB1. Do not connect a PWM wire, mount CC additions, or run loaded/battery tests based on this candidate. The previously approved S72 inhibit remains a later stage. Preserve CV-A2 and existing working firmware until the complete electrical and software contract can be checked together.

## 2026-12-28: verified ATtiny404 routing and undivided ACS option

Microchip DS40002318A, table 5-1: ATtiny404 SOIC14 TCA0 WO2 is PB2/pin7 (already USART TX), **not** PA5. PA5/pin3 is TCA0 WO5 or TCB0 WO. Proposed minimal dual hardware PWM: retain PB1/pin8 WO1 CV, PB2/PB3 UART, and use PA5/pin3 WO5 for CC with TCA0 split mode (independent 8-bit low/high counters). This requires rewriting current TCA0 SINGLE 12-bit PWM and timing diagnostics; split mode has no compare double buffering. This is a design proposal, not implemented firmware or verified physical behavior. Source: https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/ATtiny202-204-402-404-406-DataSheet-DS40002318A.pdf

ACS712-20A forward output nominal VDD/2 + 0.100V/A: 2.5V at 0A, 3.0V at 5A, 3.5V at 10A for VDD 5V. Not measuring reverse current does not eliminate its mid-supply zero. Removing R28/R29 halves neither zero nor sensor output; instead it doubles CC comparator sensitivity relative to the divided version and requires new CC_SET range about 2.5-3.0V for 0-5A and revised filter. AZ324P-E1 input common-mode upper bound must be checked against 3.5V at 10A (LM324-family typically VDD-1.5V). Supply variation, zero-offset calibration, startup/fault response and CC compensation remain unverified. Retain R11/C9-filtered ADC_I independently. No physical wiring, firmware or monitor changed.
