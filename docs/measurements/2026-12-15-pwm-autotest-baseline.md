# Original short acquisition baseline — 2026-12-15
Source user ZIP s72-20261215-115329-744074-20261215-115806-047.zip, Python read directly. 4619 v4 test frames, 276.181s, 16.7209Hz, loop increments5 throughout, all seq_gap0, fault NONE, TEST_START/TEST_END present, 37 stages complete, launch DONE/passive_off_confirmed true. Full session raw 4620 frames. 500Hz, original 10k G-S both, external225 absent, original four-sample acquisition. VDD5070–5075mV, NTC EST27.556–27.666C (not FET temperature), max indicated2.973A/25.980W. Exclude first1s each stage; baseline mean of OFF stage means76.94mA. Corrected means subtract mean of immediately preceding/following OFF stages. Normalize to average of channel's two corrected 100% runs. All mA:
|ch|duty|n|mean raw|SD raw|corrected|normalized %|
|---|---:|---:|---:|---:|---:|---:|
|A|100|150|2832.0|37.1|2750.2|101.35|
|A|75|151|2262.8|950.7|2184.5|80.50|
|A|50|151|1564.1|1268.4|1487.4|54.81|
|A|25|151|911.6|1187.8|832.1|30.66|
|A|10|151|503.7|887.6|422.5|15.57|
|A|5|151|425.1|794.1|348.7|12.85|
|A|1|151|198.3|407.4|125.2|4.61|
|A|50 repeat|151|1644.0|1300.7|1571.6|57.92|
|A|100 repeat|151|2746.1|34.6|2676.9|98.65|
|B|100|151|2514.3|37.8|2444.6|101.72|
|B|75|151|2017.9|848.6|1940.5|80.74|
|B|50|151|1372.5|1096.4|1292.7|53.79|
|B|25|151|861.8|1061.5|786.2|32.71|
|B|10|151|530.3|904.1|454.5|18.91|
|B|5|150|237.4|435.1|161.0|6.70|
|B|1|151|234.6|422.6|156.4|6.51|
|B|50 repeat|151|1415.7|1140.9|1337.5|55.65|
|B|100 repeat|151|2442.2|31.4|2362.0|98.28|
Static drift A -2.67%, B -3.38% after offset subtraction; repeat50 means A +84mA, B +45mA. At50%, former full-period v6 A1.530/B1.350A; baseline long-stage corrected averages A1.5295/B1.3151A close, but individual bursts SD1.1–1.3A, high alias and low-duty nonlinearity. B1/5% differ only5mA at this sample count: no reliable fine control calibration. No independent simultaneous series ammeter, high voltage or both-channel PWM qualification. No calibrated duty correction. Test proves software sequence/ZIP and passive single-channel hardware operation only. 
