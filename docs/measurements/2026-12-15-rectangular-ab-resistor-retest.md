# Capacitor-absent A/B gate resistor comparison — 2026-12-15
Source user archive s72-20261215-102945-066546-20261215-112555-277.zip directly read in Python. 20445 total historical frames; final new A/B sequence 09:23:45.969–09:25:55.146 UTC, 822 frames, no gaps or faults. v6 passive, 500Hz configured, external 225 capacitor removed per prior explicit confirmation; A has 1k parallel to 10k G-S (909ohm), B 10k. Different actual loads and channels; not controlled same-channel resistor swap.
Exclude first 3 frames per contiguous segment, first MUX conversion per capture. Pooled OFF baseline from contiguous final OFF segments including preceding long idle=513.808118 ADC codes. Static reference A=571.492644, B=564.882724. For each retained trace, integrate linearly interpolated ADC over each complete 2000us window starting at retained timestamps; average window means, subtract baseline, convert using 20.9375 counts/A. Overlapping windows are not independent. Pulse widths from interpolated crossings of per-channel midpoint (baseline to own static reference); median of complete ON pulses. Edge intervals between nearest enclosing 10/90% crossings within 400us of midpoint, interpolated; resolution ~60us, no direct PA5 synchronization or gate waveform, do not interpret as precise electrical switching times.
|channel|duty|frames|VOUT mV|mean A|normalized %|peak A|width us|complete pulses|rise10-90 us|fall90-10 us|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|A|100|61|8674.262|2.755|100.003|2.970|—|0|—|—|
|A|75|60|8726.117|2.190|79.483|2.970|1615.699|21|49.444|91.902|
|A|50|61|8789.246|1.523|55.262|2.970|1126.439|32|49.386|93.208|
|A|25|61|8850.738|0.841|30.519|2.923|605.608|49|49.386|89.024|
|B|100|61|8695.393|2.440|100.007|2.636|—|0|—|—|
|B|75|61|8762.721|1.827|74.900|2.636|1514.291|22|49.849|50.032|
|B|50|60|8814.883|1.228|50.324|2.588|1029.078|39|48.070|49.032|
|B|25|61|8870.115|0.627|25.698|2.636|513.135|48|48.871|48.871|
Both channels show near-rectangular pulses without old ramp. A extra ON width106–126us, B13–29us. A normalized mean error relative requested duty +22.1/+10.5/+6.0% at25/50/75; B +2.8/+0.6/-0.1%. A apparent falling interval ~89–93us vs B~49–50us; near-sample-resolution rise times indistinguishable. This is opposite simple hypothesis of faster passive gate discharge from lower G-S resistance. Cannot attribute to resistor alone: different MOSFET/driver channel/load, possible wiring and phase timing differences. No direct gate timing or phase reference. Recommended controlled next comparison A alone before/after removing added 1k, same capacitor-absent condition, same load and 500Hz, 100/75/50/25%, OFF between. No hardware or firmware changes by assistant. No production qualification.

[Final same-channel resistor removal comparison](2026-12-15-gate-resistor-removal-final.md): A mean unchanged; B changed too; no causal benefit established.
