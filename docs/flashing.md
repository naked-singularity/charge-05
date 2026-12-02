# Rev.1.1 — GPIO UART: настройка, прошивка, бэкап, мониторинг

Выбранный отладочный интерфейс — GPIO UART3 Orange Pi One. Сборка HEX на рабочей станции, SSH/SCP до Orange Pi, avrdude через UART3, PA6/C945 для RESET. Arduino работает автономно. USB не используется. Профиль PlatformIO pro8MHzatmega328 сохранён.

Параметры по умолчанию: /dev/ttyS3, /dev/gpiochip0, offset 6 (PA6), bootloader 57600, монитор 9600, SSH host glia. Это конфигурационные допущения, не аппаратно подтверждённые факты.

## Подготовка

До подключения проверить уровни UART (3.3 V), землю, отсутствие обхода low-side ACS712, pinout C945 и безопасность RESET. Orange Pi питается отдельным Buck 5 V от VIN+/PSU− до ACS712 (см. hardware.md). Не объединять выход Buck с выходом 7805; проверить 5 V и устойчивость питания OPI при загрузке. При монтаже отключить сеть и АКБ, разрядить конденсаторы; для flash обеспечить безопасное питание MCU отдельно от силовой АКБ. Не работать на открытой сетевой стороне БП.

На Orange Pi из checkout, от обычного SSH-пользователя: `bash scripts/opi/install.sh`. Установщик не сбрасывает MCU, не запускает монитор и не меняет boot config. Добавить uart3 в существующую строку overlays= в /boot/armbianEnv.txt, проверить конфликт SPI1 и перезагрузить. Настроить root-owned /etc/charge05/charge05.env по config/charge05.env.example, переподключить SSH для dialout. Проверить gpioinfo и соответствие GPIO offset реальному PA6.

После безопасного подключения: `sudo systemctl enable --now "charge05-monitor@$USER.service"`. Логи: `journalctl -u "charge05-monitor@$USER.service" -f`, данные в /var/lib/charge05-monitor-ИМЯ/.

## Рабочая станция

`export CHARGE_HOST=glia`, затем make build, make check. Только в безопасном состоянии и после явного решения пользователя: make probe (также сбрасывает MCU), make backup, make upload. Проверка avrdude включена. BACKUP=путь задаёт новый файл, существующие файлы не перезаписываются. Бэкап через bootloader может быть неполным, не включает fuse/X9C NVM. Для ручного make monitor предварительно остановить службу.

## Совместное владение UART

Workstation создаёт приватную уникальную staging-директорию. Root-обёртка сериализует операции отдельным flock, останавливает свой экземпляр monitor, берёт общий uart.lock, проверяет getty/console и fuser. При выходе освобождает UART и восстанавливает ранее активный монитор; ошибка рестарта видна вызывающему. Другие экземпляры мониторинга не останавливаются, при занятом UART операция отклоняется. Не запускать raw avrdude/monitor.py параллельно. Блокировки кооперативные, не гарантируют отсутствие всех сторонних клиентов. Используется интерактивное sudo, без расширения NOPASSWD.

PA6 HIGH 50ms → LOW 50ms → avrdude -c arduino. DTR/RTS и bootloader timing требуют теста; CHARGE_AVRDUDE_EXTENDED=noautoreset допустим только после проверки версии avrdude. Во время RESET управление БП отсутствует. Проверка T1 TX не доказывает исправность обратной линии/reset.

### Проверка HEX и знак тока

Перед SSH upload и повторно на Orange Pi перед RESET проверяется структура Intel HEX, checksum, EOF, наличие данных и диапазон физической flash ATmega328P. Бэкап также проверяется до передачи и после скачивания. Это не проверка совместимости прошивки или полноты backup. Полная копия flash может содержать область bootloader; не считать её готовой к безусловному восстановлению через UART.

После измерения полярности ACS712 установить `CHARGE_SIGN=1` или `CHARGE_SIGN=-1` в `/etc/charge05/charge05.env`, затем перезапустить свой экземпляр службы. По умолчанию пусто: `charge_current_a` не вычисляется. На алгоритм Arduino это не влияет.
