# Rev.2 — черновой BOM и соединения

**Not the MVP BOM:** the W1 link below reflects the previous direct charge path. [ADR-0064](../decisions/0064-mvp-relay-disconnect.md) accepts the relay principle but not a relay part, driver, fuse or wiring. See [MVP artifact readiness](mvp.md#schematic-and-assembly-readiness).

Дата 2026-12-07, источник [ADR-0021–0026](../decisions/README.md), [FB](lrs100-fb-actuator-calculation.md). Не монтажная карта; не разрешение подключения батареи. FB baseline ADR-0028 accepted, полная квалификация открыта, номиналы предохранителей TBD. Старые производные EasyEDA/SVG/CSV и монтажные файлы с LM258 устарели; до регенерации не использовать для сборки. Нумерация деталей рабочая. Схема использует net labels, все одинаковые имена обозначают один электрический узел. Контакты J_* могут быть площадками, порядок механически уточняется. [JSON](rev2-draft-netlist.json), [SVG](rev2-draft-connectivity.svg).

| Ref | Номинал/тип | Место | Выводы | Статус |
|---|---|---|---|---|
| PSU1 | LRS-100-12 | external | +: PSU_POS; -: GND; ADJ: ADJ; RET: GND | accepted |
| BAT1 | 12V battery bank | external | +: BAT_POS; -: GND | accepted |
| F1 | TBD DC fuse | near battery | 1: ACS_OUT_POWER; 2: BAT_POS | open |
| F2 | TBD DC branch fuse | near PSU source | 1: PSU_POS; 2: PSU_AUX | open |
| F3 | TBD DC branch fuse | near BAT source | 1: BAT_POS; 2: BAT_AUX | open |
| W1 | Removable power link | external | 1: PSU_POS; 2: ACS_IN_POWER | accepted |
| J_PWR | 3-pin pads/header | board | 1: PSU_AUX; 2: BAT_AUX; 3: GND | accepted |
| D1 | 1N4007 | board | 1: PSU_AUX; 2: VIN_OR | accepted |
| D2 | 1N4007 | board | 1: BAT_AUX; 2: VIN_OR | accepted |
| U1 | L7805CV / LM7805 TO-220 | board | 1: VIN_OR; 2: GND; 3: VDD5 | accepted |
| C1 | 330nF / 50V | board | 1: VIN_OR; 2: GND | accepted |
| C2 | 100nF / 16V+ | board | 1: VDD5; 2: GND | accepted |
| C3 | 10uF / 16V+ | board | 1: VDD5; 2: GND | accepted |
| U2 | ATtiny404 SOIC-14 | board | 1: VDD5; 2: V_PSU_ADC; 3: NTC; 4: V_BAT_ADC; 5: I_ACS_ADC; 6: FB_PWM; 7: HW_FAULT; 8: I2C_SDA; 9: I2C_SCL; 10: UPDI; 11: UART_TX; 12: UART_RX; 13: CHARGE_EN; 14: GND | accepted |
| C4 | 100nF / 16V+ | board | 1: VDD5; 2: GND | accepted |
| J_UART | 4-pin pads/header | board | 1: GND; 2: UART_TX; 3: UART_RX; 4: VDD5 | accepted |
| J_UPDI | 3-pin pads/header | board | 1: GND; 2: UPDI; 3: VDD5 | accepted |
| J_TWI | 4-pin pads/header | board | 1: GND; 2: VDD5; 3: I2C_SDA; 4: I2C_SCL | accepted |
| J_PROT | 4-pin pads/header | board | 1: GND; 2: VDD5; 3: CHARGE_EN; 4: HW_FAULT | accepted |
| R1 | 4.7k | board | 1: VDD5; 2: I2C_SDA | DNP |
| R2 | 4.7k | board | 1: VDD5; 2: I2C_SCL | DNP |
| R3 | 15k | near PSU source | 1: PSU_POS; 2: V_PSU_ADC | accepted |
| R4 | 4.7k | board | 1: V_PSU_ADC; 2: GND | accepted |
| C5 | 100nF | board | 1: V_PSU_ADC; 2: GND | accepted |
| R5 | 15k | near BAT source | 1: BAT_POS; 2: V_BAT_ADC | accepted |
| R6 | 4.7k | board | 1: V_BAT_ADC; 2: GND | accepted |
| C6 | 100nF | board | 1: V_BAT_ADC; 2: GND | accepted |
| J_SENSE | 2-pin pads/header | board | 1: V_PSU_ADC; 2: V_BAT_ADC | accepted |
| U3 | ACS712 SOIC-8 (variant TBD) | external module | 1: ACS_IN_POWER; 2: ACS_IN_POWER; 3: ACS_OUT_POWER; 4: ACS_OUT_POWER; 5: GND; 6: ACS_FILTER; 7: ACS_RAW; 8: VDD5 | accepted |
| C7 | 100nF | external module | 1: ACS_FILTER; 2: GND | accepted |
| C8 | 100nF | external module | 1: VDD5; 2: GND | accepted |
| J_ACS | 3-pin pads/header | board | 1: VDD5; 2: GND; 3: ACS_RAW | accepted |
| R7 | 1k | board | 1: ACS_RAW; 2: I_ACS_ADC | accepted |
| C9 | 100nF | board | 1: I_ACS_ADC; 2: GND | accepted |
| R8 | 10k | board | 1: VDD5; 2: NTC | accepted |
| C10 | 100nF | board | 1: NTC; 2: GND | accepted |
| J_NTC | 2-pin pads/header | board | 1: NTC; 2: GND | accepted |
| TH1 | NTC 10k B3950 | secondary heatsink | 1: NTC; 2: GND | accepted |
| J_FB | 2-pin pads/header | board | 1: ADJ; 2: GND | accepted |
| R9 | 4.7k | near PSU ADJ | 1: ADJ; 2: GND | accepted |
| R10 | 2.2k | PSU-adjacent FB zone | 1: ADJ; 2: FB_DRAIN | accepted, bench range only |
| Q1 | S72 SOT-23 N-MOSFET | board | G: FB_GATE; S: GND; D: FB_DRAIN | accepted, actual pinout verify |
| R11 | 10k | board | 1: FB_PWM; 2: FB_GATE | accepted |
| R12 | 10k | board | 1: FB_GATE; 2: GND | accepted |
| C11 | 10uF / 10V polymer Low ESR | board | 1: FB_GATE (+); 2: GND | accepted |

## Сводный BOM (первая стендовая сборка, без внешних источников/проводов/разъёмов)
| Компонент | Количество | Примечание |
|---|---:|---|
| ATtiny404 SOIC14 | 1 | адаптер 7×7 |
| LM7805 TO-220 | 1 | маркировка проверить |
| ACS712 | 1 | диапазон подтвердить, существующий модуль |
| S72 | 1 | accepted, pinout экземпляра |
| 1N4007 | 2 | OR |
| 15k | 2 | V-sense |
| 4.7k | 3 | 2 V-sense + 1 FB R0; ещё 2 DNP TWI |
| 10k | 3 | NTC + 2 FB |
| 1k | 1 | ACS RC |
| 2.2k | 1 | FB Rlim, current bench limit |
| NTC 10k B3950 | 1 | радиатор вторичной стороны |
| 100nF | 8 | 2 ACS existing (filter/bypass), 2 V-sense, 1 ACS ADC, 1 NTC, 1 MCU, 1 regulator |
| 330nF/50V | 1 | regulator input |
| 10uF/16V+ | 1 | VDD bulk |
| 10uF/10V polymer Low ESR | 1 | FB_GATE, positive to gate |
| F1/F2/F3 | TBD | по проводке/отключающей способности; F2/F3 не дублировать достаточную защиту |

## Проверки и открытые решения
- Pinmux U2 сверена Microchip table 5-1; U4 — onsemi LM358/D rev36 стр.1 (графически); U3 — Allegro ACS712 rev22 стр.1 (текст, screenshot недоступен). Источники: https://onlinedocs.microchip.com/oxy/GUID-5A56DB3A-31E1-4F46-984F-39186535C84E-en-US-7/GUID-EAB649E9-6BCF-4013-9A95-AB5D1E79EE29.html ; https://www.onsemi.com/pdf/datasheet/lm358-d.pdf ; https://www.allegromicro.com/~/media/files/datasheets/acs712-datasheet.pdf .
- Программно проверены уникальность обозначений/выводов, наличие >=2 концов каждого net, все физические выводы U2/U3/U4, направление ACS, отсутствие прямых силовых nets на MCU, полярность FB. Это не полный EDA ERC, не проверка корпусов/сборки и не динамическая симуляция.
- FB baseline принят ADR-0028: S72 напрямую от PB3 через RC, R0 4.7k, Rlim 2.2k. Проверка cold start/Hi-Z/потери 5V, температурного дрейфа, нагрузки и устойчивости обязательна. Rlim у ADJ; при удалённой FB зоне согласовать физическую компоновку. Не считать статическое ограничение независимой OVP; диапазон 14.4V не утверждён.
- Фактические корпуса S72, ACS модуль и LM7805, соединение RET, предохранители, монтаж и доступ к контрольным точкам открыты. Не проверены паразитное питание, точность, тепло, переходные процессы. Нет firmware build/flash. Схема не включает AC и не предписывает работу с открытой сетевой частью.

## Исторический baseline LM258 (2026-12-10, заменён ADR-0028)
[ADR-0027](../decisions/0027-rev2-parallel-fb-validation.md): proposed номиналы FB использовать в схеме/BOM и компоновке как рабочее допущение, не ждать отдельной наладки. Не считать это утверждением номиналов или аппаратной проверкой. Результаты отдельной сессии синхронизировать с JSON/SVG/BOM и монтажной картой. Интерфейс +5V/GND/PWM/ADJ, резерв и доступ к компонентам по ADR-0016; J_FB остаётся ADJ/RET. Проверки безопасности до АКБ обязательны.

## Историческая редактируемая схема (2026-12-10, устарела)
[Комплект EasyEDA Standard, SVG, CSV и генератор](schematic/README.md) построен из текущего netlist без электрических изменений. FB baseline по ADR-0027 заменён ADR-0028; файлы нужно регенерировать до монтажа. F1–F3 и физические корпуса открыты. Импорт/ERC редактора и визуальный рендер не проверены.

## Актуальный baseline (2026-12-11)
[ADR-0028](../decisions/0028-rev2-direct-s72-fb-baseline.md), [протокол](../measurements/2026-12-11-s72-10k-validation.md). JSON обновлён: 45 позиций, 26 nets, проверены уникальные ref/pin, минимум 2 конца сети, неизменность всех non-FB компонентов. Не EDA ERC. U4/RV1/R13/R14/R15/C12 удалены из baseline, нумерация остальных сохранена. EasyEDA, SVG, CSV и монтажные представления требуют регенерации; не использовать старый FB для сборки. Исторические результаты проверки U4 относятся только к старой схеме.
