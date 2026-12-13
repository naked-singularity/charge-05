# ACS712-20A: первые измерения тока на S72

13.12.2026, стенд PB0 (SOIC-14 pin9/AIN11), Adaptive v4. User reports successive loads previously measured by DMM as 2.25A and 450mA; DMM not confirmed in circuit simultaneously (thin leads/burden possible). Exact flashed SHA and actual FILTER/ADC capacitor values not established. Source user attachments s72-20261213-123820-002803(1).jsonl and -hold.jsonl; raw not committed. 1680 frames, 98.448678s, median interval58.657ms, zero seq gaps/boot/fault, VDD5080–5091mV. Nominal current_calibrated=false. ADC sum4 repeats between updates (typically 10 loops / ~117ms), frame count is not independent sample count. All times relative first source timestamp.

| Segment | t s | frames | ADC sum mean | I mean mA | min/max mA | SD mA | OUT mean mV | PWM |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| no load | 10–42 |545|2048.369|28.90|-24/86|18.27|11981.81|2678 |
| large load |47–64|290|2252.434|2522.42|2456/2578|22.12|11980.39|2696 |
| no load |68.2–80|201|2048.577|31.46|-12/61|16.86|11982.02|2678 |
| small load |84–91.8|133|2088.188|515.39|464/562|19.90|11967.11|2681 |
| no load |94–98.45|76|2048.737|33.39|0/73|17.44|12021.78|2681 |

Initial apparent zero offset +28.9mA (2.369 sum counts, ~2.94mV at VDD5.08); only correct as zero if physical IP current known zero. Later no-load means31.46/33.39mA, no temperature measurements. Subtract initial mean (offline calculation, not configuration): large2493.52mA (+10.82% vs old DMM), small486.49mA (+8.11%). Reference gain factors .90234/.92499 are NOT accepted calibration: current could differ due to DMM burden and wiring, not simultaneous; do not assume sensor fault. Repeat with both meters in series at same time and stable voltage, record DMM and raw sum, then remove DMM (power off to rewire) and repeat to isolate burden. Zero physical no-load with same sensor supply; use two or more known points. No auto-zero during unknown load. 

Voltage response sidecar: TO HOLD7.732585s; REHOLD after large connect2.288462s, remove3.227811s, small connect1.290815s. Abrupt near-zero current during manual connection (44.188s, 82.789s,83.610s; with changes in VOUT), consistent with contact/open load, not just 20mA noise. No switch timestamps/scope, cannot prove cause. Preserve transients. 

## Noise and filter comparison (offline)

Nominal 100mV/A, one 10-bit raw ADC step ~48.9mA; sum4 step ~12.22mA. Comparable measured peak-to-peak 98–122mA and SD18–22mA across loads, consistent with typical datasheet 11mVpp @47nF CF /2kHz, not proof source (Allegro ACS712 rev22, https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf). VDD readings stable, not scope proof. Current/power numerical labels presently raw; graph EMA tau0.18s. Time-aware EMA offline on every recorded frame, raw repeated values preserved, full trace initialized first sample; tighter settled windows to avoid filter startup/transients:

| Window | raw SD mA | EMA0.18s SD | EMA0.5s SD | EMA1s SD | raw pp mA | EMA1s pp |
|---|---:|---:|---:|---:|---:|---:|
|10–42s no load|18.27|9.49|5.87|4.01|110|24.38|
|51–64s large|21.94|11.53|8.02|6.65|122|28.83|
|87–91.8s small|17.22|9.71|5.17|2.78|98|16.26|

Proposal only: slow current/power numerical display EMA0.5–1s (1s reaches90% in2.3s), keep fast graph/RAW, display two decimal A (not implied accuracy). Optionally adaptive fast response on sustained large step, do not erase actual dropouts. Keep signed raw, no deadband in records, no firmware cadence change needed. No calibration change implemented without simultaneous DMM reference. 

Hardware proposal: verify common regulated VDD/RET, short signal-ground pair, away from PWM/transformer/high current loops; 100nF bypass ACS VCC pin8 to GND pin5. Check CF already present; ACS FILTER pin6 to GND pin5 uses internal 1.7k, 100nF ~936Hz, 1uF ~94Hz. Try 1uF if physically accessible and change approved, one change at a time. Alternatively existing 1k series from ACS VOUT pin7 to ATtiny PB0 pin9 and capacitor on MCU side 1uF (~159Hz), 4.7uF (~34Hz); keep series resistor (datasheet direct output Cload max10nF). Exact parts fitted unknown. Repeat same measurement; not a replacement for future fast independent protection. No hardware or firmware modified. 
