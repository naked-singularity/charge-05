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

## Third photograph: component-side close-up

The user supplied a sharper component-side photograph on 2026-12-28. It shows a three-terminal SMD network near the header, marked approximately `103` when oriented appropriately, plus three discrete rectangular SMD components and a decoupling capacitor near the ADC IC. **Do not infer the electrical topology or pullup value from the marking alone**: the three-terminal network's internal connections and the board routing are not established. The exact chip top marking is still not reliably readable. Header silk order from the previous photograph remains confirmed. A safe unpowered multimeter resistance check between header V/SDA and V/SCL remains the decisive next step for I2C pullups.

## Provisional KiCad interface contract (not an assembled or verified schematic)

- Model the physically owned breakout as an off-board 1x10 connector, in exact order: `1 V`, `2 G`, `3 SCL`, `4 SDA`, `5 ADDR`, `6 ALERT`, `7 A0`, `8 A1`, `9 A2`, `10 A3`. Do **not** place an additional ADS1015 IC or external I2C pullups on the adapter without verifying the module's onboard circuit.
- `V` to verified Axon 3V3 supply, `G` to verified Axon secondary ground; `SCL` and `SDA` to confirmed I2C0 header pins. Keep `ALERT` disconnected until software needs ready/interrupt; use `ADDR` to GND only after verifying that it is not already strapped internally (target 0x48).
- Expose A0..A3 as **protected low-voltage measurement connectors**, not direct links to 12–15 V output. Divider, RC, overvoltage protection and calibration must be designed per actual source and maximum transient; no values are yet approved.
- The module's footprint is **not** a bare ADS1015 MSOP-10. For a perfboard harness use an appropriately numbered 1x10 2.54 mm mating connector and verify header pitch mechanically.
- Do not connect until 3V3 I2C pullups and ADC die type have been checked. The current software driver assumes ADS1015 12-bit left-justified conversion, which would decode ADS1115 incorrectly.

## Confirmed onboard I2C pullups — operator measurement

Operator measured with module unpowered on 2026-12-28: `V` to `SDA` = **10 kOhm**, `V` to `SCL` = **10 kOhm**. Accept these as the installed onboard pullups; **do not add parallel external pullups** in the diagnostic schematic. When supplied from 3.3 V, their nominal low-level sink current is 0.33 mA per line. This establishes DC resistance, not rise time or physical Axon header mapping. Further pullup resistance measurement is not a prerequisite for the design stage.
