# T1 и мониторинг

9600 8N1, ASCII LF:
```text
T1,ms,seq,vraw10,iraw10,tap_before,tap_after,mode,flags,vspan,ispan
```
ms/seq uint32, wrap допустим, seq увеличивается на каждую попытку. raw×10 (0..10230); tap_before относится к измерению, tap_after к следующей уставке; mode 0 ABSORB/1 RECOVERY/2 PULSE; flags bits 0 overcurrent, 1 ADC rail, 2 limited, 3 pulseUp. Spans — max−min десяти ADC чтений, не высокочастотные пульсации. До 5 попыток/с, пропуски при занятом UART видны по seq; CRC отсутствует. Human logs могут блокировать UART. Калибровка: calibration.md.

monitor.py только читает и не управляет PA6. Сохраняет samples-YYYY-MM-DD.csv и events-YYYY-MM-DD.jsonl по UTC, host_monotonic_ns/session/ms/seq/missing, raw и преобразованные величины. --charge-sign +/-1 после проверки знака. Переподключение 2–60 s, silence/resume по умолчанию 10 s. Баннер помогает отличить restart от rollover, но не гарантирует. Flush 2 s без fsync; нет автоудаления. Оценка 40–75 MB/сутки, следить за местом. Служба: /var/lib/charge05-monitor-USER/. Не коммитить реальные логи.

План наблюдений 24–72 ч, включая отключения/возвраты сети. Изучить V/I/tap/режимы/шумы/пропуски, обратный ток и собственные Ah после проверки знака. Инвертор наблюдался ~14.2 V → 13.4–13.5 V, Charge-05 может скрыть float. Тишина UART не означает отсутствие сети. Нет I инвертора, суммарного I АКБ и SOC; восстановление модели инвертора однозначно невозможно. Реальных логов пока нет. Не менять алгоритм на основании гипотетических графиков.
