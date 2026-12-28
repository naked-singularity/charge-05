# Independent diagnostics — engineering design candidate, 2026-12-28

Status: **software/design candidate only**, not a wiring instruction or physically verified acquisition rate. Preserve existing UART3, PWM0, control firmware, protections and existing CV-A2 wiring.

## Host and connector

Axon Orange Pi One H3: operator confirms PA13/PA14/PWM0 occupied, others free. Kernel confirms UART2 PA0/PA1, UART3 PA13/PA14, I2C0 PA11/PA12, PWM0 PA5. Device enumeration confirms /dev/ttyS2 and /dev/i2c-0; no /dev/spidev*. Proposed diagnostic UART on H3 PA1 RX, PA0 TX (receive-only is sufficient); ADS1015 SDA PA12, SCL PA11. **Physical header pin numbers and overlay mapping must be checked against Orange Pi One board revision before wiring**; UART2 device presence is not proof of stable 1 Mbaud. Existing UART3 remains untouched. ADS1015 power at 3.3 V with shared ground, only for inputs conditioned to 0..3.3 V. Confirm breakout pull-ups and I2C address; no probe writes to a connected module yet.

## ADC and transport budget

Microchip ATtiny404: 4 KiB flash, 256 B SRAM, 10-bit ADC, 20 MHz only with >=4.5 V VDD. 10-bit ADC clock max 1.5 MHz for full resolution; choose 20 MHz /16 = 1.25 MHz ADC clock. A normal conversion takes 13 ADC clocks = 10.4 us plus trigger/settling/mux overhead, ideal 96.15 ksps ceiling. Thus 26 ksps aggregate is a plausible **target**, not measured. At 26 ksps, CPU has 769 cycles/sample; 6-channel multiplexing and UART ISR must be benchmarked. USART fractional baud formula BAUD=64*fCLK/(S*baud): at S=16 and 20 MHz, BAUD=80 for 1 Mbaud and BAUD=40 invalid (<64) for 2 Mbaud; 2 Mbaud requires S=8 (BAUD=80) with reduced RX margin, and clock error evaluation. Device TX 1 Mbaud with 8N1 yields 100 kB/s wire maximum. Six-channel 26 ksps x 2 B =52 kB/s before framing; group sample blocks and minimize SRAM. For first firmware milestone use single-channel 10 ksps and verify timing before expanding to multiplexed 26 ksps. Neither UART throughput nor ADC speed proves analog bandwidth.

ADC pin assignment must follow ATtiny404 SOIC-14 datasheet pinout, not historical S72 wiring. Reserve PA0 physical pin 10 for UPDI; use hardware USART TX pin verified against actual portmux. Tentative measured nodes: VOUT divided, ACS712 OUT, VDD_MAIN divided, CV_CMD, ADJ_SENSE, GATE; all are high-impedance **read-only** taps and require individual range/impedance/protection review. Do not connect gate or sensitive op-amp feedback directly. ADC channel-to-physical-pin mapping remains pending schematic and datasheet review.

## Front end candidate

Independent 5 V regulated analog supply and local 100 nF + bulk decoupling; share only a deliberate measurement ground reference, not a galvanic barrier. A nominal VOUT divider 30k upper / 10k lower maps 20 V to 5 V, with 1% resistors worst-case gain deviation approximately +/-1.5%; **no overvoltage headroom** at 20 V and therefore unsuitable for direct connection without redesign. Prefer a lower ratio to leave headroom (e.g. 39k/10k gives 20 V -> 4.082 V) and add a low-leakage input protection/RC network after verifying source impedance and ADC sample-and-hold acquisition. A 39k/10k divider has 7.96k Thevenin source resistance; 1 nF gives ~8 us RC time constant (19.99 kHz pole), 10 nF ~79.6 us (2.0 kHz pole), so anti-alias and source impedance require deliberate selection; **these are examples, not approved BOM**. 5 V MCU UART TX must be shifted to <=3.3 V Axon RX, preferably fast qualified unidirectional buffer, with safe power-off behavior. Never connect 5 V directly to H3 IO.

## ADS1015

TI ADS1015 is 12-bit signed, 3300 SPS maximum **aggregate**, single-cycle settling; four channels ideal 825 SPS each, real lower due to mux/I2C overhead. Single-ended inputs must remain between GND and VDD irrespective of PGA setting. At PGA +/-4.096 V nominal LSB 2 mV; at +/-2.048 V nominal LSB 1 mV. Use separate host timestamps, not assume phase alignment with AVR. ADS1015 is supplementary and cannot prove microsecond transients.

## Open checks and implementation gates

1. Inspect component inventory before final BOM; no availability claimed.
2. Validate official ATtiny404 package pinout, acquisition time, ADC source impedance, USART routing and actual clock fuse/prescaler; verify physical Orange Pi One header mapping.
3. Validate UART2 sustained transport and packet loss on disconnected/loopback safe fixture, then 5 V -> 3.3 V translator; no connection to DUT before power-off/backfeed check.
4. AVR build, host synthetic protocol test, SRAM/stack headroom, timestamp monotonicity and rate validation before any upload.
5. No dangerous loaded test, fuse changes, UART3 service restart, overlay edits or changes to control MCU.

Sources: Microchip DS40002318A (ADC clock/conversion timing, USART fractional generator); Microchip ATtiny404 product and DS50002687A (115 ksps headline, speed grades); TI ADS1015 datasheet/product page; Orange Pi board schematic/pinout must be confirmed for the specific board revision.
