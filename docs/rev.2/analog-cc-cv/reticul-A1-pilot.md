# reticul-A1 — пилотный независимый диагностический модуль Charge-05

**Решение 2026-12-28:** имя модуля **reticul**; первая монтажная ревизия **reticul-A1**. Основной ATtiny404 стенда **остаётся на 5 В**. Актуальные исходники: [`reticul-A1.kicad_sch`](reticul-A1.kicad_sch), [`CV-A2.kicad_sch`](CV-A2.kicad_sch), PDF [`reticul-A1.pdf`](reticul-A1.pdf), BOM [`reticul-A1-bom.csv`](reticul-A1-bom.csv), `tools/generate_independent_diagnostic.py` и `tools/reticul-pilot.sh`. Исторические файлы с Independent-Diagnostic-A1/A2 и CCCV-A2 не являются монтажным источником для текущего CV-A2 стенда.

## Обязательная карта

**Основной CV-A2:** ATtiny404 U3 VDD=5V, PA5 **SOIC14 pin3** = ACS712 OUT через исходные R11/C9, PA7 **pin5** = VS_PA7 через R10/R15. PB1 **pin8** = CV PWM, PB2 **pin7** = UART TX; PB3 **pin6** = UART RX. Текущая прошивка: `cv-retained-adc`. Второй PWM PB0 **pin9** понадобится только при переходе на отдельную схему CCCV-A2, сейчас он не включён.

**reticul:** U1 VDD=5V от отдельного LM7805CV, SOIC14 pin1/14; PA4 **pin2** = J21 VS_PA7; PA6 **pin4** = J23 V_CMD; PA7 **pin5** = J24 ADJ_SENSE; PA1 **pin11** = J25 GATE; PA2 **pin12** = J26 VDD_MAIN; PA5 **pin3** не подключён. PB2 **pin7** = open-drain USART TX с R50=1k на Axon 3V3; PA0 **pin10** = UPDI. J11 V_SET, J12 CV_NEG, J13 CC_SET (только для **будущего CCCV**, на текущем CV-A2 **не подключать**), J14 AUX_0_24V (резерв, не подключать). На CV-A2 нет CC_SET как физической сети. ADS1015 — внешний модуль, питается от Axon 3V3, ADDR=GND, 0x48, SCL/SDA I2C0. J1 логический, Axon physical header 1/6/5/3/11 для J1.1..5 соответственно. UART3 Axon и PWM0 не изменять.

**Питание:** J5.1 = внешний 12V/0.5A, J5.2 = GND; U2 LM7805CV TO-220 front view pins 1 IN, 2 GND, 3 OUT; C12 330nF и C14 10uF на входе, C13 100nF на выходе; J3.1 = 5V, J3.2 = GND. C11 10uF: плюс к 5V, минус к GND. C14 10uF: плюс к 12V, минус к GND. Учитывать тепловыделение ~7W/A и обеспечить общий измерительный GND. Нельзя подавать DUT сигналы при отключённом reticul/Axon питании.

## Программная подготовка (без изменения живого стенда)

`./tools/reticul-pilot.sh check` — ERC, XML netlist, обе AVR сборки и host интеграционные тесты. Для прошивки соответствующего ATtiny404 через проверенный 5-вольтовый UPDI-программатор: `./tools/reticul-pilot.sh upload-cv --port /dev/ttyUSB0 --confirm-hardware-ready` и затем (после физического переключения программатора на второй MCU) `./tools/reticul-pilot.sh upload-reticul --port /dev/ttyUSB0 --confirm-hardware-ready`. Это **не** команда для одновременного программирования двух MCU; порт и разводку проверить перед каждой загрузкой. Скрипт не запускает upload при `check`.

Axon: `./monitor/scripts/reticul-axon.sh check axon` — прочитать доступность UART2/I2C0 и overlays; если `uart2` не включён в pinmux, потребуется отдельная контролируемая настройка Armbian и перезагрузка (скрипт её не делает). После проверки физических 3.3V/5V уровней и земли: `install`, `start` (в отдельном терминале, opt-in, только UART2/I2C0), `tunnel` (отдельный SSH терминал). В штатном `./monitor/run` выбрать Settings > **reticul scope**. Axon UART3, существующий монитор 8765 и PWM0 остаются без изменений. `start` в пилоте по умолчанию включает ADS1015; при неподключённом модуле будет ошибка ADS, но MCU UART продолжит работать.

## Статус и реальные ограничения

Проверка KiCad/сборки/host тесты не равны аппаратной верификации. Не подтверждены: стабильность UART2 1Mbaud, фактический pinmux, частота/полнота ADC reticul, тип установленного ADS1015/ADS1115, точность и пропускная способность, реальная полоса RC и поведение при переходных выбросах. Это измерительные ограничения пилота, а не основание требовать заранее осциллограмму неизвестных выбросов. До проверки питания и защит не подключать опасные DUT сигналы. Запуск с нагрузкой, имитация опасного сброса нагрузки, изменение PWM и прошивка подключённых устройств без явного разрешения не выполнялись.
