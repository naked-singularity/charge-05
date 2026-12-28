# Physical ADS breakout identification — 2026-12-28

Operator supplied a close-up photograph of the actual board and product listing https://arduino.ua/prod2617-modyl-4-kanalnogo-acp-12-bit-ads1015 .

## Observed versus unverified

Photo: purple narrow PCB, two mounting holes, one inline header, silk "HW-ADS1115/ADS1015", 10-pin ADC IC, three small SMD parts near the header. The shared PCB silk **does not establish** which ADC die is populated. Seller describes the item as ADS1015 (12-bit, up to 3300 SPS) and links TI ADS1015 datasheet https://cdn-shop.adafruit.com/datasheets/ads1015.pdf . No legible IC top marking in the photograph. Board-side header silk order was subsequently confirmed from a second photograph (see below); solder jumpers, resistor markings, exact resistor connections and ADC identity remain unverified. Do not equate the PCB's HW-ADS1115/ADS1015 silk with a verified ADS1015 IC.

Seller comments indicate onboard I2C pullups; **verify by unpowered resistance measurements** between SDA/SCL and VDD before connecting to Axon. Intended board supply is 3.3 V to avoid I2C level translation, subject to confirmation that all I2C pullups go to that rail. Do not connect analog voltages outside 0..3.3 V operating range. TI ADS1015 datasheet absolute maximum AIN: GND-0.3 V to VDD+0.3 V, not a recommended operating range. PGA full-scale +/-6.144 V does not override the input rail limits.

TI datasheet SBAS473C (linked by seller): ADS1015 12-bit, max aggregate 3300 SPS, four multiplexed single-ended inputs; pinout DGS MSOP-10: 1 ADDR, 2 ALERT/RDY, 3 GND, 4 AIN0, 5 AIN1, 6 AIN2, 7 AIN3, 8 VDD, 9 SDA, 10 SCL. IC package pin numbers are **not** the breakout header positions.

## Hardware qualification

1. **Header silk order visually confirmed from operator's second photograph (2026-12-28):** top-to-bottom along the ten solder pads: `V`, `G`, `SCL`, `SDA`, `ADDR`, `ALERT`, `A0`, `A1`, `A2`, `A3`. These are **module header positions**, not ADS1015 IC pins. Silk identity is confirmed; electrical continuity between each pad and the IC has not been checked. Before connecting to Axon, verify actual 3.3 V supply/pullups and ground, and identify address strap.
2. Measure unpowered pullups SDA->VDD, SCL->VDD and identify ADDR strapping; do not measure powered resistance.
3. With board isolated from DUT and Axon, power at 3.3 V, confirm VDD, no excessive current; scan 0x48..0x4B on dedicated known-safe I2C bus only after approval.
4. Read config/conversion and identify whether populated chip is ADS1015 versus ADS1115 by documented resolution/data-rate behavior; silk and product listing alone are insufficient.
5. Apply only safe known low-voltage sources before DUT hookup; verify conversion gain, input limits and channel mux.

No hardware action performed. Existing controller and Axon unchanged.
