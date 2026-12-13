#ifndef CHARGE05_S72_AUTOTEST_H
#define CHARGE05_S72_AUTOTEST_H
#include "s72_control.h"
#ifndef S72_TEST_MAX_MV
#define S72_TEST_MAX_MV 12000U
#endif
#if S72_TEST_MAX_MV < FIRST_MV || S72_TEST_MAX_MV > LAST_MV || S72_TEST_MAX_MV % 100
#error "Invalid automatic test range"
#endif
/* Default is 12V only, to avoid overvolting an unqualified LED load.
 * Three ramps; intermediate/final idle, then optional 100mV staircase.
 * Durations rounded up in control ticks from v2 fast-loop budgets. */
enum { TEST_READY, TEST_RUNNING, TEST_DONE, TEST_FAILED };
#define TEST_LAST_STAGE (5U+(S72_TEST_MAX_MV-FIRST_MV)/100U)
/* Idle starts at stage entry; HOLD counts first sample as one.
 * Preserve at least 200 idle loops, 780 loops from first HOLD to
 * next target (v2 39*20), and timeout >=5200 loops. */
#define TEST_IDLE_TICKS ((200U+AUTO_TICKS-1U)/AUTO_TICKS)
#define TEST_HOLD_TICKS (1U+(780U+AUTO_TICKS-1U)/AUTO_TICKS)
#define TEST_TIMEOUT_TICKS ((5200U+AUTO_TICKS-1U)/AUTO_TICKS)
typedef struct { uint8_t stage; uint16_t age; uint8_t held; } TestRun;
static __attribute__((noinline)) uint16_t test_target(uint8_t stage)
{
    if (stage==2U || stage==4U || stage>TEST_LAST_STAGE) return 0;
    return stage<=5U ? FIRST_MV : FIRST_MV+(uint16_t)(stage-5U)*100U;
}
static inline uint8_t test_tick(TestRun *s,uint8_t settled)
{
    uint16_t target=test_target(s->stage);
    if (++s->age>=TEST_TIMEOUT_TICKS) return TEST_FAILED;
    if (target) {
        if (settled<SETTLE_TICKS) { s->held=0; return TEST_RUNNING; }
        if (++s->held<TEST_HOLD_TICKS) return TEST_RUNNING;
    } else if (s->age<TEST_IDLE_TICKS) return TEST_RUNNING;
    if (s->stage>TEST_LAST_STAGE) return TEST_DONE;
    ++s->stage; s->age=0; s->held=0;
    return TEST_RUNNING;
}
#endif
