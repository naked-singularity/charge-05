# RC/contact retest, 15.12
Source s72-20261215-054006-158327-20261215-054405-652.zip, directly parsed 2294 JSONL records, empty HOLD file. User confirms current R=1kohm C=2.2uF ceramic; tried 4.7uF electrolytic and 10uF polymer with unsatisfactory results, restored ceramic and corrected contacts. Exact mapping of individual tests to capacitor changes unknown.
One 102.330357s source timestamp gap from 03:41:04.268965 UTC to 03:42:46.599322 UTC (05:41:04 to 05:42:46 Kyiv), seq1125->0, loop5626->1, boot true on next 40 records. MCU restart observed; cause not proven. No other seq gaps. The computed seq_gap64410 at reset is not literal lost-frame count. Nine active segments, six full ten-second runs. Time in Kyiv, sample arithmetic mean includes transition frame:
|Start|Duty|Frames|Elapsed first-last (s)|Mean A|Min..max A|
|---|---:|---:|---:|---:|---:|
|05:40:14|50|168|9.997|0.226|-0.012..0.621|
|05:40:31|100|79|4.668|2.744|0..2.866|
|05:40:42|50|168|9.993|0.227|0..0.621|
|05:41:01|50|41|2.395|0.219|0..0.609|
|05:42:56|100|30|1.736|2.742|0.024..2.890|
|05:43:03|50|168|9.996|0.451|0..1.337|
|05:43:20|75|168|9.994|0.899|0..1.994|
|05:43:37|25|168|9.994|0.163|0..0.740|
|05:43:53|100|168|9.994|2.697|0.012..2.806|
All active segments mask A, 500Hz. Last ~80 frames of final100% run mean2.691A, min2.675 max2.722. Last ~80 of final50% run mean0.458A, min0 max1.337; 75% mean0.919A, min0.012 max1.994; 25% mean0.155A, min0 max0.728. ROLLING 5s in uart_gui.py uses s.bounds(key), shows min/max and peak-to-peak, not average. Thus stable full-on reading good, fractional sample means still substantially below prior DMM 1.50/2.15/0.80A, not a new simultaneous reference. The log is internally readable and has one reset; cannot conclude all user-intended tests were recorded during gap or which hardware configuration was used at each time. Confirm final RC with a fresh single uninterrupted session, simultaneous DMM series current and DC PB0 voltage. No code/threshold/frequency changes.