# Реестр решений Rev.1

Статусы: accepted — явно согласовано; implemented — реализовано, но не обязательно проверено; proposed — предложение; unverified — требует проверки; superseded — заменено.

| ID | Решение | Статус / основание |
|---|---|---|
| ADR-0001 | GPIO UART3, PA6/C945 RESET; не USB | accepted: позднее решение пользователя; точные /dev/ttyS3, gpiochip/offset, baud — unverified |
| ADR-0002 | rev-1 обслуживает текущую Pro Mini; Rev.2 ATtiny404 отдельно, main историческая | accepted |
| ADR-0003 | Сохранить 8 A, 13.8/14.1/13.6/13.0 V и 1.5 A, tap 0..25 | accepted; 7 A/14.5 V и новый CC/CV не приняты для Rev.1 |
| ADR-0004 | Volatile X9C, homing 99→25 без store | implemented; устраняет записи NVM старого драйвера, физическая проверка открыта |
| ADR-0005 | Arduino автономен; Orange Pi только мониторинг и отдельный flash | accepted |
| ADR-0006 | T1, 9600 бод, попытка каждые 200 ms, сырые ADC и seq | implemented; USB-версия logger superseded |
| ADR-0007 | Сначала наблюдения 24–72 ч, затем обсуждение изменения алгоритма | accepted |
| ADR-0008 | Git — источник истины; завершённые изменения коммитить; push в rev-1 разрешён | accepted |

При изменении решения создать отдельный ADR с причиной, альтернативами, статусом и ссылкой на заменяемое решение. Не смешивать accepted, implemented и hardware-verified.
