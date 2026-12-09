# Rev.2 — черновой BOM и соединения
Дата 2026-12-07, источник [ADR-0021–0026](../decisions/README.md), [FB](lrs100-fb-actuator-calculation.md). Не монтажная карта; не разрешение подключения батареи. FB proposed, номиналы предохранителей TBD. Нумерация деталей рабочая. Схема использует net labels, все одинаковые имена обозначают один электрический узел. Контакты J_* могут быть площадками, порядок механически уточняется. [JSON](rev2-draft-netlist.json), [SVG](rev2-draft-connectivity.svg).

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
| R9 | 6.2k | near PSU ADJ | 1: ADJ; 2: GND | proposed |
| R10 | 1.5k (initial); 430R (future candidate) | PSU-adjacent FB zone | 1: ADJ; 2: FB_LIMIT | proposed |
| RV1 | 1k trimmer | PSU-adjacent FB zone | 1: FB_LIMIT; 2: FB_DRAIN; 3: FB_DRAIN | proposed |
| Q1 | S72 SOT-23 N-MOSFET | board | G: FB_GATE; S: GND; D: FB_DRAIN | proposed |
| U4 | LM258DR2G SOIC-8 | board | 1: FB_OP_OUT; 2: V_CMD; 3: ADJ; 4: GND; 5: GND; 6: FB_UNUSED_OUT; 7: FB_UNUSED_OUT; 8: VDD5 | proposed |
| R11 | 47k | board | 1: FB_PWM; 2: V_CMD | proposed |
| R12 | 10k | board | 1: V_CMD; 2: GND | proposed |
| C11 | 10uF / 16V+ | board | 1: V_CMD; 2: GND | proposed |
| R13 | 1k | board | 1: FB_OP_OUT; 2: FB_GATE | proposed |
| R14 | 100k | board | 1: FB_GATE; 2: GND | proposed |
| R15 | 4.7k | board | 1: VDD5; 2: FB_PWM | proposed |
| C12 | 100nF | board | 1: VDD5; 2: GND | proposed |

## Сводный BOM (первая стендовая сборка, без внешних источников/проводов/разъёмов)
| Компонент | Количество | Примечание |
|---|---:|---|
| ATtiny404 SOIC14 | 1 | адаптер 7×7 |
| LM7805 TO-220 | 1 | маркировка проверить |
| ACS712 | 1 | диапазон подтвердить, существующий модуль |
| LM258DR2G | 1 | proposed |
| S72 | 1 | proposed, pinout экземпляра |
| 1N4007 | 2 | OR |
| 15k | 2 | V-sense |
| 4.7k | 3 | 2 V-sense + 1 FB proposed; ещё 2 DNP TWI |
| 10k | 2 | NTC + FB proposed |
| 1k | 2 | ACS RC + FB gate proposed |
| 6.2k | 1 | FB proposed |
| 1.5k | 1 | FB initial proposed, 430Ω только будущий кандидат |
| 47k | 1 | FB proposed |
| 100k | 1 | FB proposed |
| 1k trimmer | 1 | FB proposed |
| NTC 10k B3950 | 1 | радиатор вторичной стороны |
| 100nF | 9 | 2 ACS existing (filter/bypass), 2 V-sense, 1 ACS ADC, 1 NTC, 1 MCU, 1 regulator, 1 FB proposed |
| 330nF/50V | 1 | regulator input |
| 10uF/16V+ | 2 | VDD bulk + V_CMD proposed |
| F1/F2/F3 | TBD | по проводке/отключающей способности; F2/F3 не дублировать достаточную защиту |

## Проверки и открытые решения
- Pinmux U2 сверена Microchip table 5-1; U4 — onsemi LM358/D rev36 стр.1 (графически); U3 — Allegro ACS712 rev22 стр.1 (текст, screenshot недоступен). Источники: https://onlinedocs.microchip.com/oxy/GUID-5A56DB3A-31E1-4F46-984F-39186535C84E-en-US-7/GUID-EAB649E9-6BCF-4013-9A95-AB5D1E79EE29.html ; https://www.onsemi.com/pdf/datasheet/lm358-d.pdf ; https://www.allegromicro.com/~/media/files/datasheets/acs712-datasheet.pdf .
- Программно проверены уникальность обозначений/выводов, наличие >=2 концов каждого net, все физические выводы U2/U3/U4, направление ACS, отсутствие прямых силовых nets на MCU, полярность FB. Это не полный EDA ERC, не проверка корпусов/сборки и не динамическая симуляция.
- Принять FB номиналы и начальный Rlim; проверка cold start/Hi-Z/потери 5V и устойчивости на стенде обязательна. Вторая половина LM258 замкнута повторителем на GND. R0 постоянно у PSU, Rlim максимально близко к ADJ; если FB зона удалена, двухконтактный J_FB не позволяет поставить ограничитель у PSU без дополнительной линии стока, согласовать физическую компоновку. Не считать ограничение независимой OVP. Верхний Rlim 430Ω не монтировать до квалификации повышенного диапазона.
- Фактические корпуса S72, ACS модуль и LM7805, соединение RET, предохранители, монтаж и доступ к контрольным точкам открыты. Не проверены паразитное питание, точность, тепло, переходные процессы. Нет firmware build/flash. Схема не включает AC и не предписывает работу с открытой сетевой частью.

## Рабочий baseline FB (2026-12-10)
[ADR-0027](../decisions/0027-rev2-parallel-fb-validation.md): proposed номиналы FB использовать в схеме/BOM и компоновке как рабочее допущение, не ждать отдельной наладки. Не считать это утверждением номиналов или аппаратной проверкой. Результаты отдельной сессии синхронизировать с JSON/SVG/BOM и монтажной картой. Интерфейс +5V/GND/PWM/ADJ, резерв и доступ к компонентам по ADR-0016; J_FB остаётся ADJ/RET. Проверки безопасности до АКБ обязательны.

## Редактируемая принципиальная схема (2026-12-10)
[Комплект EasyEDA Standard, SVG, CSV и генератор](schematic/README.md) построен из текущего netlist без электрических изменений. FB baseline по ADR-0027; F1–F3 и физические корпуса открыты. Импорт/ERC редактора и визуальный рендер не проверены.
