# Independent-Diagnostic-A2 — Charge-05-specific module, implementation checkpoint

Status: **A3 supersedes earlier A2 wiring tables below**; offline engineering candidate, not approved for live DUT wiring or flashing**. This document supersedes the generic IN0..IN3 concept in `independent-diagnostic-A1-design.md`. The generated KiCad filename remains `Independent-Diagnostic-A1.kicad_sch` for compatibility; its title/revision identifies A2. Source of truth: `tools/generate_independent_diagnostic.py`. See [complete plan](independent-diagnostic-implementation-plan.md).

## Physical diagnostic inputs

The existing controller's observer already measures these nodes; the independent module does not modify that firmware or reuse its ADC pins. These are **additional parallel high-impedance taps** on the actual named nets, with explicit separate return terminals. All pin numbers below are diagnostic ATtiny404 **SOIC-14 physical pins**.

| Charge-05 net | Diagnostic input connector | Front end | Diagnostic MCU pin / ADC mux | Target |
|---|---|---|---|---|
| VOUT (`VS_PA7` DUT net) | J21.1 signal / J21.2 GND | R81 4.7k, C21 1nF | PA4 pin 2 / AIN4 | 10 ksps |
| ACS_RAW (ACS712 OUT before ADC_I filter) | J22.1 / J22.2 GND | R82 4.7k, C22 1nF | PA5 pin 3 / AIN5 | 10 ksps |
| CV_CMD (`V_CMD` DUT net) | J23.1 / J23.2 GND | R83 4.7k, C23 1nF | PA6 pin 4 / AIN6 | 2 ksps |
| ADJ_SENSE | J24.1 / J24.2 GND | R64 47k / R74 10k, R84 4.7k, C24 1nF | PA7 pin 5 / AIN7 | 2 ksps |
| GATE | J25.1 / J25.2 GND | R65 47k / R75 10k, R85 4.7k, C25 1nF | PA1 pin 11 / AIN1 | 2 ksps |
| VDD_MAIN | J26.1 / J26.2 GND | R86 4.7k, C26 1nF | PA2 pin 12 / AIN2 | 2 ksps |
| V_SET | J11.1 / J11.2 GND | R13 4.7k, C1 1nF | ADS1015 A0 / J2.7 | 500 sps target |
| CV_NEG | J12.1 / J12.2 GND | R23 4.7k, C2 1nF | ADS1015 A1 / J2.8 | 500 sps target |
| CC_SET | J13.1 / J13.2 GND | R33 4.7k, C3 1nF | ADS1015 A2 / J2.9 | 500 sps target |
| AUX_0_24V | J14.1 / J14.2 GND | R41 100k / R42 10k, R43 4.7k, C4 1nF | ADS1015 A3 / J2.10 | 500 sps target |

MCU: J5 external 12V/0.5A DC to U2 LM7805CV with C12=330nF/C14=10uF input, C13=100nF output; J3 regulated 5V/GND output, J4 UPDI/GND, U1 pin1 VCC, pin14 GND, PB2 pin7 TX open-drain with R50 1k to Axon 3V3. J1 **logical** pins: 1 3V3 (Axon physical 1), 2 GND (physical 6), 3 SCL (physical 5), 4 SDA (physical 3), 5 UART2 RX (physical 11). ADS breakout J2: 1 3V3, 2 GND, 3 SCL, 4 SDA, 5 ADDR=GND, 6 ALERT NC, 7..10 A0..A3. No Axon UART2 TX needed. Separate power is **not** galvanic isolation.

## Preliminary electrical calculations and remaining hardware gates

- ADJ_SENSE and GATE 47k/10k: gain 10/57 = 0.175439; 20V -> 3.509V nominal on 5V ADC; nominal 5V input corresponds to 28.5V. 1% resistor worst-case output gain varies ~1.6% relative. Rth ~8.25k + 4.7k; with 1nF tau ~12.95us, fc ~12.29kHz. At 20V, input divider current ~0.351mA. These are *powered nominal* figures, not surge limits.
- ACS_RAW, CV_CMD, VDD_MAIN: 4.7k series / 1nF -> tau 4.7us, fc ~33.9kHz **for low-impedance sources**; input 0..5V only while diagnostic MCU VCC is present. ACS_RAW at 0A nominal ~2.5V, 10A ~3.5V; avoid existing slow `ADC_I` branch, which has a separate filter.
- ADS A0..A2: direct wire + 4.7k / 1nF, nominal 0..3.3V **only**; do not connect signals above 3.3V, below GND, or while ADS unpowered. AUX uses 100k/10k ratio 1/11 with ~13.8us RC tau, powered 0..24V nominal; no surge clamp.
- All paths lack verified transient, reverse-voltage and unpowered injection protection; the ADC input's internal protection structures are **not** an approved external clamp. Shared ground may disturb sensitive CV/CC feedback. Confirm true ranges of ADJ_SENSE, GATE, V_SET, CV_NEG, CC_SET, cable loading, return wiring, module supply sequencing and actual component inventory before connection. If real ranges differ, redesign the individual path, not the DUT.
- The user reported 20V theoretical PSU maximum with OVP, **not** a measured guarantee of all node transients. The 5V VDD_MAIN signal is close to ADC VDD; external supply mismatch and VDD variation affect reference accuracy. There is no independent precision VREF yet; voltage figures are nominal and uncalibrated. An independent VREF/absolute accuracy budget and input safety qualification remain open.

## Component availability checked against `naked-singularity/components` main `9b10159`

The current inventory records 47k, 10k, 4.7k and 1k THT resistor kits (20 each, seller-reported, actual pieces not verified). Therefore 47k/10k was selected for VOUT and ADJ instead of the earlier 39k example. The 100k resistor inventory entry is ambiguous (`100m?`); **AUX divider R41 requires confirmation or an alternative**. The catalog does not confirm a stock of **ten 1nF capacitors** C1–C4/C21–C26; these are BOM procurement items, not claimed available. A PCB Parts JLCPCB lookup confirmed a commercially available 39k 0805 alternative (C25826), but it was not selected because 47k is already listed locally. No inventory reservations or quantity changes were made. This is a **provisional BOM**, not a physical stock verification.

## Firmware and host protocol v2

ATtiny404 scan is 14 timer slots per cycle at 20MHz/714 (~28,011.2 aggregate sps, ~2,000.8 cycles/s). Slot mux sequence: `4,5,4,5,4,5,4,5,4,5,6,7,1,2`; 5 VOUT and 5 ACS_RAW samples per 14 slots, other four one each. This is a **multiplexed** ADC; 10ksps means average per-channel density, **not uniform 100us spacing** (alternating 71.4us and longer 214.2us gaps). Firmware is an unqualified scheduling candidate and its CPU/ADC/USART concurrent timing must be instrumented before asserting lossless 28ksps.

Wire v2 (little endian): sync `A5 5A`, version byte `02`, `seq:u16`, `tick:u32` first slot, `dropped:u16`, fourteen `adc:u16`, `crc16-ccitt-false:u16` over version through samples. 41 bytes/cycle -> ~82 kB/s at 2000 cycles/s; 1 Mbaud 8N1 theoretical max 100 kB/s. CRC/USART CPU overhead, 20MHz clock tolerance and UART edge integrity remain unqualified. Host decoder accepts both legacy v1 and v2. Axon JSONL v2 row has `source=attiny404_cycle`, sequence, tick, dropped and 14 `[mux,raw]` pairs; monitor plots raw codes against nominal 28.011k slots. ADS host timestamps are separate; no false cross-device phase claim.

## Offline checks and blockers

- KiCad ERC and XML netlist pin-contract tests are mandatory after each generator change; schematic visual review still needed.
- AVR build and decoder regression must pass; host/Qt end-to-end and synthetic stream stress still needed. ADS1015 now has a separate host acquisition thread so UART blocking reads do not serialize the two sources; actual 500 sps/channel still requires measurement. Qt v2 VOUT threshold trigger retains nominal 2 s of post-event data and ~0.5 s prehistory in the 30k-sample/channel ring; raw CSV remains available. Displayed volts use nominal 5V MCU reference and divider ratios, **not calibrated**.
- **Not yet ready for assembly:** physical source taps and analog ranges have not been independently qualified, protection and VREF/accuracy not resolved, component inventory and mount instructions not final, high-speed throughput not measured. No physical operations performed.

## Reuse-first correction (2026-12-28)

The first A2 generator had two mismatched DUT net names (`VOUT` instead of existing `VS_PA7`, `CV_CMD` instead of `V_CMD`) and used a direct 0R/4.7k path for `GATE` without first confirming its maximum voltage. The corrected generator uses the existing *conditioned* `VS_PA7` sensing net (no second divider), actual `V_CMD`, and a provisional 47k/10k GATE divider. These corrections do **not** claim that the new analog front ends replicate the working observer: that comparison and measured range qualification remain open. See `AGENTS.md` reuse-first rule; avoid repeatedly revalidating unchanged existing firmware.

**VOUT tap correction:** `VS_PA7` is already a *divided sensing node* on the existing DUT, not the raw PSU output. J21 uses that existing conditioned node directly through R81=4.7k/C21=1nF; R71 is not populated. The actual source-to-VOUT scaling must reuse the existing DUT divider and calibration, not add a second 47k/10k divider. This preserves the known working path and avoids unnecessary resolution loss.

## 2026-12-28 offline acquisition/transport continuation

- ADC: reuses the working observer's `ADC_PRESC_DIV16_gc`, `ADC_REFSEL_VDDREF_gc` and `ADC0.SAMPCTRL=12` sample-time choice. Each mux is now selected immediately after the previous conversion rather than at the next timer ISR, leaving the remaining interval to settle without consuming a second conversion slot. **This is a candidate, not proof of absence of crosstalk**; the main observer's 17-conversion average/discard cannot be copied at 28ksps without changing the rate budget. Bench comparison is needed only for this actual changed condition.
- Axon read-only server now maintains bounded pending bytes per TCP client and handles partial nonblocking writes without truncating JSON lines. Slow clients are disconnected when their backlog exceeds 512 KiB; the UART acquisition thread remains independent of the optional ADS reader. Delivery to a disconnected client is not guaranteed; raw capture must use a connected receiver.
- Qt scope counts v2 sequence gaps and uses a min/max bucket envelope for rendering; spikes are preserved in raw ring/CSV and on plots even when the window contains more than 4000 samples. Six focused protocol/envelope tests and offscreen scope startup passed; AVR build 1078B Flash / 87B static SRAM passed. No hardware touched.
- Remaining real gates: explicit wiring map for physical probes, ADC/USART measured timing, per-node ranges and analog transfer calibration, host end-to-end sustained-load test, ADS sample-rate test, safe assembly and live qualification. The existing DUT's working measurements are not treated as defective or as needing replacement.

## Physical tap audit and time-alignment checkpoint

The actual DUT netlist contract is [independent-diagnostic-DUT-tap-map.md](independent-diagnostic-DUT-tap-map.md); it identifies `VS_PA7`, `ACS_RAW`, `V_CMD`, `ADJ_SENSE`, `GATE`, `VDD_5V`, `V_SET`, `CV_NEG`, and the *proposed* `Net-(U1B--)` CC error input. The original design label `CC_SET` does not exist on the DUT; `CC_PWM` is a different net. J13 must not be treated as a verified CC_SET tap. Host UART rows now carry `host_receive_ns` (monotonic batch-receive timestamp) for coarse cross-device correlation with ADS `host_monotonic_ns`. It is not an ADC aperture timestamp and does not prove submillisecond alignment.

## Offline schematic verification and raw archive

A2 KiCad CLI ERC: 0 errors / 0 warnings; XML netlist contract PASS for six fast channels, four ADS, UART2, UPDI and power. This is connectivity, not physical qualification. `python3 -m monitor.opi.independent_diag_archive capture.jsonl capture.zip` packages existing read-only JSONL into ZIP with original JSONL, raw CSV and metadata. It does not start acquisition or calibrate volts. Eleven host tests and AVR build PASS.

## Layout-only KiCad A2 cleanup (2026-12-28)

- `tools/generate_independent_diagnostic.py` now produces a single A2 landscape sheet (KiCad 10.0.9) with two functional input banks: six fast channels grouped at top, four ADS1015 channels below. Each J2x/J1x connector is wired directly through its series resistors and local RC branch; local divider-to-ground and filter-to-ground branches use visible T junctions. ATtiny404 is next to fast channels, ADS breakout next to slow channels, separate 5V decoupling/UPDI/UART pullup beside MCU, and Axon interface to the right. Only remote ADC, shared power and bus signals use net labels. Connector value captions are hidden to avoid collision with actual pin names; BOM values remain intact.
- Independent before/after XML netlist check: **54 components, 48 nets, identical component values, footprints and (reference, pin) memberships**. KiCad ERC `--exit-code-violations`: **0 violations**. `tools/verify_independent_diagnostic_netlist.py`: **PASS**. PDF exported with KiCad and rendered/inspected for overlaps. See [A2 schematic PDF](Independent-Diagnostic-A2-layout.pdf). The editable source is `Independent-Diagnostic-A1.kicad_sch` (legacy filename).
- This was **layout only**: input safety, accuracy, CC_SET alias and physical build status are unchanged. The user's unrelated local KiCad `.kicad_pro` changes were not modified or staged.

## 2026-12-28 removal of unnecessary placeholder resistors

At the user's request, R11/R21/R31/R61/R62/R63/R66 (0R links) and R12/R22/R32 (disconnected DNP footprints) were removed from the generated KiCad schematic. All seven 0R positions are replaced by continuous wires; the three unconnected DNP components are removed outright. Existing series 4.7k resistors, 1nF capacitors, and functional dividers remain unchanged. The original 54-component candidate is reduced to **44 components**. This is a simplification of equivalent electrical paths, not a qualification of the signal ranges or the provisional CC_SET physical tap. The KiCad generator and netlist pin contract were updated together.

## 2026-12-28 preassembly offline verification checkpoint

The reproducible 44-position KiCad BOM, complete connector/pin wiring map, analog range/bandwidth/ADC/USART budget, inventory comparison and safe post-assembly test order are in [preassembly dossier](independent-diagnostic-preassembly.md). Source `VS_PA7` divider is R10=10k/R15=2.2k, so the Qt VOUT nominal ratio is corrected from 5.7 to 12.2/2.2. The 10uF supply capacitor C11 now uses a provisional polarized radial THT footprint and the schematic explicitly marks +5V/GND polarity; verify the actual package before fitting. The Qt envelope X/Y mismatch is fixed and tested; optional raw JSONL capture and ZIP export were added, with a 256MiB capture cap. The ZIP exporter streams CSV rather than buffering the full dataset. Synthetic read-only UART2/ADS1015 TCP integration was tested without accessing hardware.

**Actual blockers before physical mounting:** 1nF ×10 required but only 3 catalogued, and the physical ADS breakout pin layout, supply, adapters, connector bodies, and component values must be checked. This is not hardware qualification or permission to connect the DUT.

## User-directed capacitor substitution and local power layout (2026-12-28)

C21/C22/C25=1nF (three catalogued); C23/C24/C2/C3=2.2nF (four catalogued); C26/C1/C4=10nF (three catalogued). The substitutions retain high-speed channels VOUT and ACS_RAW at 1nF, preserve GATE at 1nF and minimize added capacitance on CV_NEG and CC error input. See [preassembly](independent-diagnostic-preassembly.md) for recalculated time constants. The actual ADS1015 header photo and measured 10k pullups are already documented and are not unknowns. R50 is directly wired to U1 PB2, C10/C11 share a short local power rail wired to U1 VCC. User owns perfboard mounting; transient discovery is the purpose of the instrument.

## A3 superseding correction

ACS712 and original R11/C9 filter remain on CV-A2, and its main MCU retains PA5 current and PA7 voltage. Independent J22/R82/C22 are removed, U1 PA5 is NC, and independent firmware/decoder use wire v3 with ten VOUT samples (instead of five VOUT plus five ACS). Original v2 decoder compatibility retained. New main firmware candidate `cv-retained-adc` samples only main PA5/PA7, emits explicit retained-ADC wire marker 77, and host parser distinguishes unavailable channels. Source of truth: current KiCad netlist, firmware, and regression tests; older channel tables above are historical.
