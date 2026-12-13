# 2026-12-13 — Adaptive FB v1: без нагрузки и под нагрузкой

Источник: пользователь подтвердил первый тест без нагрузки, второй с нагрузкой. Файлы s72-20261213-074628-531761.jsonl и s72-20261213-075429-960081.jsonl, соответствующие -hold.jsonl. Локально прочитаны все 15787 кадров и 64 sidecar records; raw logs не коммитятся. По контексту Adaptive v1 (72747d9), R0=10k, Rlim=2.2k, calibrated ADC; точный SHA flashed HEX, ток/тип нагрузки в этих новых тестах, DMM, температура не подтверждены. Не приписывать автоматически 450mA прежнего LED эксперимента, тем более при 13.5V. Время UTC OPI, interval extrema — отсчёты MCU, не осциллограф.

| Параметр | Без нагрузки | С нагрузкой |
|---|---:|---:|
| Начало UTC | 05:46:28.558 | 05:54:30.017 |
| Длительность, s | 388.198 | 537.956 |
| Frames | 6628 | 9159 |
| Median frame interval, ms | 58.812 | 58.822 |
| VDD, mV | 5070–5084 | 5070–5083 |
| Full interval min/max, mV | 9678–13490 | 9524–13457 |
| FAULT / seq_gap / boot | 0 / 0 / 0 | 0 / 0 / 0 |
| CAL true | all | all |
| Long reset | 6 | 3 |

## 12V: acquisition и HOLD

| Run | No load, s | Load, s |
|---|---:|---:|
| 1 | 11.500123 | 11.761790 |
| 2 | 11.525300 | 11.995237 |
| 3 | 11.735195 | 11.052466 |
| 4 | 24.931704 | — |
| 5 | 11.522870 | — |
| Median | 11.525300 | 11.761790 |

Reference Auto v4: earlier repeat 34.331s (load not independently stated), known LED loaded 34.785264/35.028285s, median 34.906775s. Adaptive median ~2.98x vs earlier repeat, ~2.97x vs prior LED-loaded median (new load current unspecified). Seven of eight 11.05–12.00s. Nominal synthetic 10.81s comparable, not proof of full model.

12V HOLD aggregate: 1375/748 frames, mean OUT 11977.32/11976.76mV, interval min/max 11940–12018/11956–11999mV (PP 78/43mV), median duty 2682/2684. Max 12V target segment extrema 12018/12005mV including ramp. No-load 1 REHOLD at 12V 0.706271s; loaded none at 12V. HOLD band bias near lower edge expected from one-sided approach and existing hysteresis; no new calibration conclusion.

Slow fourth no-load run 05:48:12.564: initial PWM +48,+48,+82,+82; from 0.919s 260 counts/9932mV to 1.154s 292 counts/9905mV. Previous step was positive, measured change -27mV. Then +32/33 counts for many ticks. Consistent with wrong-sign fallback gain>=32 triggered by dv>24mV; flat evidence cannot re-enable fast search if gain>16, and flat pairs do not reduce gain. Actual internal gain/early_mv not transmitted, so causal diagnosis inferred from exact code and commands, not directly measured. At 14.10s duty2085/9925mV, 17.87s duty2602/10827mV, 19.75s duty2678/11903mV, 20.69s duty2681/11975mV, first HOLD 24.932s. Quiet-window/near-target noise may add delay; not proven. Recommendation (not implemented): require multiple contradictory pairs or noise-aware recovery from false high gain using verified flat response, retain bounded steps, add regression replay/synthetic noisy plateau.

## Upper range

Times for completed sequential +100mV setpoints, first HOLD (s):

| Target V | No load | Load | Median HOLD duty no load / load |
|---:|---:|---:|---:|
| 12.1 | 1.871 | 2.083 | — |
| 12.2 | 1.848 | 2.341 | — |
| 12.3 | 2.107 | 2.106 | — |
| 12.4 | 1.636 | 1.859 | — |
| 12.5 | 1.636 | 1.871 | 2711 / 2715 |
| 12.6 | 1.636 | 1.871 | — |
| 12.7 | 1.636 | 1.859 | — |
| 12.8 | 1.635 | 2.095 | — |
| 12.9 | 2.083 | 2.083 | — |
| 13.0 | 2.083 | 2.554 | 2743 / 2750 |
| 13.1 | 2.553 | 3.260 | — |
| 13.2 | 3.282 | 5.402 | — |
| 13.3 | 4.930 | 9.638 | 2784 / 2822 |
| 13.4 | 11.024 | 31.295 | 2830 / 2949 |
| 13.5 | 33.868* | no HOLD, LIMIT | 2966 / 4096 (LIMIT) |

* No-load 13.5V commanded during rapid multi-click sequence from 12.5V; 9 superseded commands 12.6–13.4V, starting 13.5V timer at VOUT=13187mV, not a comparable +100mV step. Earlier 12.0/12.1 superseded in separate multi-click sequence. No-load 13.5 first HOLD 33.868s, REHOLD 4.930s, interval max 13490mV; HOLD mean 13478.4mV, duty2953–2966. No-load never LIMIT. Loaded 13.5 target t=05:58:46.402 UTC to reset at 06:03:21.446 (~275s), no HOLD. 13.4 HOLD reached at 2949 counts, then 13.5:

| Elapsed s | Duty | VOUT mV | GATE mV | ADJ mV |
|---:|---:|---:|---:|---:|
| 0 | 2949 | 13375 | 1787 | 277 |
| 10 | 3023 | 13409 | 1831 | 277 |
| 60 | 3237 | 13429 | 1961 | 268 |
| 100 | 3407 | 13449 | 2066 | 267 |
| 200 | 3832 | 13449 | 2323 | 264 |
| 260 | 4087 | 13449 | 2473 | 266 |
| 262.130 (first LIMIT) | 4096 | 13449 | 2478 | 262 |

220 LIMIT frames (~12.94s), OUT mean 13448.70mV, range 13436–13449mV, GATE mean2478.05mV range2475–2483, ADJ mean263.73mV range261–273, VDD mean5079.9mV. Full 13.5 interval peak 13457mV. No fault. Exact DMM and scope absent, but actuator is at command limit and additional software PWM unavailable. ADC +51mV shortfall vs 13.5 (measured negative error -51mV). Gain collapses near top: no-load median duty difference 13000→13300 +41 counts (~7.3mV/count), 13300→13400 +46 (~2.2mV/count); loaded +72 (~4.2mV/count), then +127 (~0.79mV/count), based on targets and median commands, not calibrated static slope. 13.5 plateau nearly unchanged over hundreds of counts. R0||Rlim≈1803Ω in ideal fully-on case; earlier reconstructed model predicted ~13.52V unloaded/ideal, actual loaded maximum near 13.45V consistent with hardware headroom loss, not proof of exact cause. Gate approaches 2.48V, ADJ approaches 0.264V; if R0/Rlim actual and Q fully enhanced, VADJ/Rlim ≈120µA (estimate, not measured), no basis to claim Q faulty. Need DMM terminal OUT/ADJ/GATE, actual load I and measured R0/Rlim before changing hardware. Do not reduce Rlim/change threshold without agreement.

Firmware issue distinct from physical limit: <=100mV error cap=1 count per ~235ms, so 1147 count travel from 2949 to 4096 takes minutes; no qualified slope pairs for steps <8, and existing LIMIT only at hard rail. Recommendation (not implemented): detect low accumulated response over multiple steps/quiet windows, bounded larger upward steps when response remains low and safe margin exists, report low response/saturation separately from HOLD, retain original OVP and never declare HOLD for unattainable target. Avoid guessing smaller Rlim until desired range/headroom and hardware measurements agreed.

## Reset and remaining validation

9 long resets all target=0/PWM=0, no fault; first-second interval min no-load 9678–9779mV, load 9524–9792mV; after ~1s OUT 9903–9940mV. Loaded 13.5 saturation reset produced lowest sample 9.524V, above low fault threshold 8V but notable transient; compare with earlier baseline minima ~9.7–9.8V, different starting targets. Scope needed to bound physical transients. No evidence of overshoot >=13.8V in sampled data, not independent OVP qualification. New load type/current/voltage rating unknown; do not repeat above 12V if LED rating unverified. No battery/inverter, no full-load, temperature, cold/warm, dynamic load removal or 5V-loss qualification. Code/thresholds/hardware unchanged in this measurement commit.

## Уточнение пользователя после разбора

Нагрузка та же, 450mA (прежняя LED, рабочая оценка при 12V; ток при 13.5V отдельно не измерен). Перед этими тестами керамика 100nF возле LM7805 заменена полимерным 10uF low ESR; 100nF между выводами 1/14 МК оставалась. После тестов добавлены 330nF к полимерному и 330nF у МК; TUI теперь ~5.09V. Сторона LM7805 (IN/OUT) явно не указана. Это уточнение не доказывает снижение шума; повторные измерения нужны при новой конфигурации.
