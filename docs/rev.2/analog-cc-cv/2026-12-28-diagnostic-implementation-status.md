# Independent diagnostics software checkpoint — 2026-12-28

Offline prototype only: `src/independent_diag.c` with separate `platformio.independent-diag.ini`, and `monitor/opi/independent_diag_wire.py` with CRC16, resynchronization and sequence-gap tracking. AVR build succeeded: 560 B flash, 11 B static SRAM. Three synthetic decoder tests passed. Existing controller firmware unchanged.

**DO NOT UPLOAD OR CONNECT TO DUT.** Current timer ISR increments pending slots; blocking UART transmission means ADC conversions may occur late in bursts. The tick field represents consumed slots, NOT measured aperture time. Overflow count is not transported. This is a bring-up prototype, NOT a verified 10 ksps recorder. Required next: event/timer-driven ADC with accurate sample timestamp, bounded ring and overflow reporting, non-blocking UART, multi-channel scheduler, timing and rate tests.

Protocol v1: A5 5A sync, version u8, channel u8, sequence u16 LE, tick u32 LE, period u16 LE, count u8, samples u16 LE, CRC16 CCITT-FALSE LE over body. Missing: calibrated clock, ADC calibration, actual timestamp guarantees and overflow reporting.

Open: physical header mapping, component inventory and BOM, KiCad schematic/ERC, ADS1015 service, Qt scope, hardware validation. No upload, service restart, wiring, pinmux or load test performed.
