# CV-A2 diagnostic migration and independent 12V -> 5V supply

Status: schematic and offline netlist verified; **physical rewiring not performed**. The existing physical bench still has the old diagnostic connections until the operator removes them. Source of truth: `CV-A2.kicad_sch` (the actually assembled CV-only bench), not CCCV-A2. The new power block is in `Independent-Diagnostic-A1.kicad_sch`.

## Removed from CV-A2

| Former diagnostic path | Removed parts / wiring | Retained functional nodes |
|---|---|---|
| `V_CMD` -> U3 PA4 (SOIC14 pin 2) | R12 10k and MCU diagnostic stub | U1A output, R4, CV command and local feedback |
| `ADJ_SENSE` -> U3 PA6 (pin 4) | R13 10k and MCU stub | PSU ADJ feedback, R3/R7/R8 |
| `GATE` -> U3 PA1 (pin 11) | R14 10k and MCU stub | S72 gate drive, R5/R6/J3 |
| ACS712 OUT -> U3 PA5 (pin 3) | **Retained unchanged by later user decision**: R11 1k, C9 2.2u, ADC_I | U4 ACS712 and main MCU PA5 current feedback |
| `VS_PA7` -> U3 PA7 (pin 5) | **Retained by later user decision** | R10 10k / R15 2.2k divider, R23, U1A CV feedback and main MCU PA7 |
| `V_SET` -> U3 PA2 (pin 12) | MCU branch only | R21/R22/C10/R24 analog setpoint circuit |
| `CV_NEG` -> U3 PA3 (pin 13) | MCU branch only | U1A inverting input, R24/R25/C12 compensation |

The **control UART3**, UPDI, CV PWM, load gate driver, power supplies and protection remain unchanged. The retained MCU now has five unused ADC pins shown as NC. The existing firmware and Qt monitor still expect the old telemetry: until software is adapted, their former ADC values are **not valid measurements** and must not be used for protection or decisions. Do not assume a powered-on old controller is ready for loaded tests solely because this schematic was edited.

## Independent diagnostic power block

`J5` input: pin1 **+12V** from a separate **12V / 0.5A** switching PSU; pin2 GND. `U2` LM7805CV TO-220: pin1 IN, pin2 GND (tab), pin3 OUT. `C12` 330nF (marked `334`) and `C14` 10uF/50V input decoupling. `C13` 100nF (`104`) output decoupling; existing `C10` 100nF and `C11` 10uF near U1 provide local bulk/decoupling. `J3` pin1 +5V regulated, pin2 GND. `J2` ADS1015 remains **3.3V supplied by Axon**, not the 5V rail. Shared signal GND is required for UART/ADC, so the system is not galvanically isolated. **Never parallel the new 5V with the old CV-A2 5V or Axon 3.3V.**

The 0.5A PSU rating is **not** a permissible continuous 7805 output current without heatsinking. Dissipation is approximately `(12-5)*Iout`: 50mA -> 0.35W, 100mA -> 0.70W, 200mA -> 1.4W, 500mA -> 3.5W. For illustration, at an assumed 50 C/W thermal resistance to ambient, 0.7W raises junction temperature by ~35 C; 3.5W by ~175 C and is not acceptable without appropriate thermal design. Measure actual 5V current and regulator case temperature before prolonged operation; do not equate the PSU's 0.5A limit with a thermal safeguard. Ceramic input bypass and bulk capacitor are near U2; check actual electrolytic polarity and voltage ratings before powering. Regulator tab is electrically GND.

## Offline validation

`kicad-cli sch erc` returned **0 errors** for each edited schematic (existing CV-A2 off-grid/library warnings remain; new power schematic has off-grid warnings). Independent XML-netlist comparison checks 441 retained CV-A2 pin-pair relations, five removed MCU ADC connections, regulator input, output and ground. Run `python3 tools/verify_cv_diag_removal.py /tmp/cv-a2-before.xml /tmp/cv-a2-after.xml /tmp/diag-power3.xml` with fresh before/after exports for regression. KiCad PDF plots exported and visually inspected. No hardware energization, load test, firmware upload or rewiring performed.

## Superseding correction: main ADC retains current and voltage (2026-12-28)

The user's later decision overrides the initial removal: original R11=1k/C9=2.2u/ADC_I to main MCU PA5 **pin 3** is restored exactly, and VS_PA7 remains connected to main MCU PA7 **pin 5**. The independent module's J22/R82/C22/PA5 channel is removed. Independent diagnostic UART wire v3 samples VS_PA7 ten times per 14-slot cycle and four other fast inputs once; no independent ACS samples are claimed. Main controller firmware profile `cv-retained-adc` keeps PA5 and PA7 measurements and PWM/USART control, omits removed ADC pins and emits explicit marker `77` (the decoder marks removed channels unavailable). Old firmware must not be used after physically disconnecting its other ADC inputs. No physical flashing performed.
