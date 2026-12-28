# Independent diagnostics software checkpoint — 2026-12-28

Offline prototype only: `src/independent_diag.c` with separate `platformio.independent-diag.ini`, and `monitor/opi/independent_diag_wire.py` with CRC16, resynchronization and sequence-gap tracking. AVR build succeeded: 560 B flash, 11 B static SRAM. Three synthetic decoder tests passed. Existing controller firmware unchanged.

**DO NOT UPLOAD OR CONNECT TO DUT.** Current timer ISR increments pending slots; blocking UART transmission means ADC conversions may occur late in bursts. The tick field represents consumed slots, NOT measured aperture time. Overflow count is not transported. This is a bring-up prototype, NOT a verified 10 ksps recorder. Required next: event/timer-driven ADC with accurate sample timestamp, bounded ring and overflow reporting, non-blocking UART, multi-channel scheduler, timing and rate tests.

Protocol v1: A5 5A sync, version u8, channel u8, sequence u16 LE, tick u32 LE, period u16 LE, count u8, samples u16 LE, CRC16 CCITT-FALSE LE over body. Missing: calibrated clock, ADC calibration, actual timestamp guarantees and overflow reporting.

Open: physical header mapping, component inventory and BOM, KiCad schematic/ERC, ADS1015 service, Qt scope, hardware validation. No upload, service restart, wiring, pinmux or load test performed.

## Follow-up: timer-driven ISR acquisition candidate

Replaced the earlier foreground ADC polling with TCB0 10 kHz interrupt conversion start, ADC result ISR, 16-slot ring and per-sample slot counters. Foreground UART blocking no longer directly schedules ADC conversion; the ring can still overflow. Discontinuities split packets; the first post-gap sample is carried into the next packet. This improves timing semantics but **does not establish real aperture timestamps**: timer ISR latency, ADC start latency, oscillator accuracy and interrupt priority remain unmeasured. Overflow count is still internal and not reported; explicit loss metadata and channel scheduler are required before qualification. Build PASS: 896 B Flash, 109 B static SRAM; three host wire tests PASS. No upload or physical test. The original warning above describes the superseded initial revision; the remaining limitations here take precedence.

## Timestamp race correction and host continuity validation

The ADC result ISR now records `conversion_slot`, latched in the timer ISR immediately before starting ADC, rather than reading a potentially advanced `slot_counter` at conversion completion. This removes one logical misattribution race but does not measure actual ADC aperture or interrupt latency. The host decoder now counts timestamp discontinuities and inferred missing sample slots separately from missing packet sequence numbers, including uint32 wrap. Five synthetic wire tests pass; AVR build passes at 944 B flash and 113 B static SRAM. No deployment. Next mandatory work: explicit overflow telemetry and fully qualified acquisition timing; multichannel pin map, BOM, KiCad schematic, ADS1015, Qt scope remain open.

## Offline raw capture and CSV export

Added `monitor/opi/independent_diag_capture.py`: accepts a caller-provided binary byte stream, decodes v1 frames incrementally, writes per-sample raw CSV (channel, sequence, uint32 slot, ADC code), and returns CRC, packet-gap and slot-gap counters. Supports finite bounded captures without opening a serial device or modifying Axon. Three new tests cover fragmented input, slot wrap, bounded capture and invalid arguments; combined 8 tests pass. This is a backend building block, **not** live UART integration or Qt oscilloscope. Device ticks are not wall-clock timestamps and 10 ksps remains unqualified. No deployment or hardware action.
