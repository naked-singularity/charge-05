# Independent diagnostic — physical taps from existing CCCV-A2 netlist

Source: `CCCV-A2.kicad_sch` exported with `kicad-cli sch export netlist --format kicadxml`; contract: `tools/audit_independent_dut_taps.py`. These are **electrically connected pads of the actual existing schematic**, not invented generic signal names. Physical pin numbering for ATtiny404 U3 SOIC-14; other IC pad numbers are those in the KiCad symbol and must be compared with the actual package before soldering.

| Independent connector | DUT actual net | Verified accessible DUT pad | Existing path / significance |
|---|---|---|---|
| J21 VS_PA7 (VOUT sense) | `VS_PA7` | U3 PA7 pin 5, R15 pin 1 | Already divided output sense via R10/R15; **do not divide twice**. |
| J22 ACS_RAW | `ACS_RAW` | ACS712 U4 pin 5, R11 pin 1 | Sensor output before existing R11 1k / C9 `ADC_I` filter. |
| J23 CV_CMD | `V_CMD` | R12 pin 1, D2 pin 1 | Actual analog OR command; existing observer measures through R12 10k on U3 PA4. |
| J24 ADJ_SENSE | `ADJ_SENSE` | J6 pin 3, R13 pin 1 | Existing PSU ADJ sense; existing observer measures through R13 10k on U3 PA6. |
| J25 GATE | `GATE` | J3 pin 1, R14 pin 1 | Existing MOSFET gate; existing observer uses R14 10k to U3 PA1. Range must be checked before using a new direct ADC. |
| J26 VDD_MAIN | `VDD_5V` | U3 VCC pin 1, U2 pin 3, C5 pin 1 | Existing regulated 5V, **not** the separate diagnostic supply. |
| J11 V_SET | `V_SET` | U3 PA2 pin 12, R24 pin 1 | Already conditioned CV setpoint from R21/R22/C10. |
| J12 CV_NEG | `CV_NEG` | U3 PA3 pin 13, U1 pin 2 | Existing CV feedback measurement, R24/R25 network. |
| J13 CC_SET (provisional alias) | `Net-(U1B--)` | U1 pin 6, R30 pin 2, R31 pin 2 | **No `CC_SET` net exists** in CCCV-A2. This is the inverting CC amplifier input, shared with R30/R31/R32/C14. The existing MCU outputs `CC_PWM` at U3 pin 9; this is not the same node. Do not attach J13 until the intended measured quantity is confirmed. |

All independent connectors have their own GND return. Existing DUT GND available at J6 pin 2, J3 pin 3, J7 pin 2. Keep return currents low and route locally; no galvanic isolation is claimed. ADS1015 A0–A2 are 3.3V-powered and cannot accept voltages outside their supply rails regardless of programmable full-scale range.

**Reuse-first result:** the original observer's conditioned nodes and actual component values are now directly traceable. The new diagnostic schematic still includes candidate RC paths; before physical assembly, compare each against the existing source impedance and sensitivity. This document is a wiring *map*, not authorization to connect or operate the live bench. The only unresolved alias is CC_SET; selecting the inverting amplifier input is a proposal, not a verified user requirement.

Offline reproduction: `kicad-cli sch export netlist --format kicadxml -o /tmp/cccv.xml docs/rev.2/analog-cc-cv/CCCV-A2.kicad_sch && python3 tools/audit_independent_dut_taps.py /tmp/cccv.xml`.

## A3 correction

`ACS_RAW` is no longer an independent module input; main CV-A2 U3 PA5 pin3 continues to read the original R11/C9-filtered `ADC_I`. `VS_PA7` continues to feed main U3 PA7 pin5 **and** independent J21 in parallel. Historical J22 references are not current wiring instructions.
