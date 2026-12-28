# Independent diagnostic hardware — qualification gates

Status: NOT READY FOR CONNECTION TO DUT. The software and pin assignments remain prototypes.

## ATtiny404 SOIC-14 pinout

Physical pin 1 VCC (+5 V); 2 PA4/AIN4 future; 3 PA5/AIN5 future; 4 PA6 USART0 TX (requires 5 V to 3.3 V level translation); 5 PA7 unused; 6 PB3 unused; 7 PB2 unused; 8 PB1 unused; 9 PB0 unused; 10 PA0/UPDI programming (must preserve); 11 PA1/AIN1 first ADC input; 12 PA2/AIN2 second ADC input; 13 PA3 unused; 14 GND. Mapping checked against KiCad ATtiny404-SS symbol inheritance, not yet cross-checked against package datasheet.

Supply requires a separately regulated +5 V, local 100 nF and bulk decoupling. Dedicated regulator is NOT galvanic isolation. The existing firmware's AIN1/AIN2 inputs are generic; DO NOT connect PSU output or ACS712 without a validated signal conditioner.

## ADS1015IDGS 10-pin mapping

1 ADDR, 2 ALERT/RDY, 3 GND, 4 AIN0, 5 AIN1, 6 AIN2, 7 AIN3, 8 VDD, 9 SDA, 10 SCL. Pin map checked against KiCad Analog_ADC library, but the user's physical breakout pinout and pullups have not been verified. Use a verified 3.3 V module, and keep analog inputs between GND and VDD regardless of PGA configuration.

## Axon

UART3 PA13/PA14 and PWM0 PA5 are reserved. Candidate UART2 PA0/PA1 and I2C0 PA11/PA12 require authoritative physical header mapping. Axon has device nodes /dev/ttyS2 and /dev/i2c-0, but its boot overlays currently include pwm i2c0 and custom UART3 only; no UART2 overlay confirmed. Do not alter overlays on the running DUT without approval.

## Wiring gates

1. Verify exact regulator, source, reverse-power behavior, decoupling and measurement-ground return topology.
2. Qualify a 5 V to 3.3 V UART TX translator including edge timing at 1 Mbaud, worst-case logic levels and power-off backfeed. A 1k/1.8k divider is an unapproved calculation only.
3. Document min/max and transient voltage for each analog node, protection, divider tolerances, anti-alias RC, acquisition impedance, clamp current, and ground offsets. No mains-primary connection.
4. Verify ADS1015 breakout wiring, pull-up rails, input limits, I2C address and header pin numbering.
5. Create native KiCad schematic with footprints, ERC, exported netlist pin-contract verification and visual inspection. This step is still outstanding.
6. With DUT disconnected, verify rails and ADC channels using low-voltage known signals. Flash only after authorization. Measure ADC mux settling, UART CRC/loss, clock drift, and acquisition cadence before using the DUT.

## Known implementation limitations

The firmware is two-channel 10 ksps aggregate nominal, not target six-channel 26 ksps. Static SRAM 131/256 B is not a stack-usage guarantee. ADC mux changes immediately before conversion and can yield channel carry-over. The internal missed counter is not transmitted. UART throughput and timer jitter are not physically verified. ADS1015 timestamps are independent from MCU clock. Qt threshold freeze is not a full pre/post trigger recorder. TCP client loss reporting is incomplete.

No loaded release tests before independent hardware qualification and earlier overshoot/VDD-collapse diagnosis.
