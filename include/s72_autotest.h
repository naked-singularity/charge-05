#ifndef CHARGE05_S72_AUTOTEST_H
#define CHARGE05_S72_AUTOTEST_H
#include "s72_control.h"
#ifndef S72_TEST_MAX_MV
#define S72_TEST_MAX_MV LAST_MV
#endif
#if S72_TEST_MAX_MV < FIRST_MV || S72_TEST_MAX_MV > LAST_MV || S72_TEST_MAX_MV % 100
#error "Invalid automatic test range"
#endif
/* Default is 14.5V (no-load upper-range trial); reduce ceiling for a lower-rated load.
 * Three ramps; intermediate/final idle, then optional 100mV staircase.
 * Durations in elapsed five-fast-loop groups, independent of cadence. */
enum { TEST_READY, TEST_RUNNING, TEST_DONE, TEST_FAILED, TEST_ADVANCE }; /* ADVANCE internal only */
#define TEST_LAST_STAGE (5U+(S72_TEST_MAX_MV-FIRST_MV)/100U)
/* Match v3 minimum budgets: 210/780/5205 fast loops.
 * held=0 before first HOLD; held=1 at first HOLD, then elapsed groups. */
#define TEST_IDLE_TICKS 42U
#define TEST_HOLD_TICKS 157U
#define TEST_TIMEOUT_TICKS 1041U
typedef struct { uint8_t stage; uint16_t age; uint8_t held; } TestRun;
/* Called only after a stage transition. Reuse current target instead of
 * computing staircase voltage every control decision. */
static inline uint16_t test_next_target(uint8_t stage,uint16_t target)
{
    if (stage==2U || stage==4U || stage>TEST_LAST_STAGE) return 0;
    return target ? target+100U : FIRST_MV;
}
static inline uint8_t test_tick(TestRun *s,uint16_t target,uint8_t settled,uint8_t elapsed)
{
    s->age+=elapsed;
    if (s->age>=TEST_TIMEOUT_TICKS) return TEST_FAILED;
    if (target) {
        if (settled<SETTLE_TICKS) { s->held=0; return TEST_RUNNING; }
        s->held=s->held ? s->held+elapsed : 1U;
        if (s->held<TEST_HOLD_TICKS) return TEST_RUNNING;
    } else if (s->age<TEST_IDLE_TICKS) return TEST_RUNNING;
    if (s->stage>TEST_LAST_STAGE) return TEST_DONE;
    ++s->stage; s->age=0; s->held=0;
    return TEST_ADVANCE;
}
#endif
