#include "s72_autotest.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    assert(TEST_IDLE_TICKS*AUTO_TICKS>=200U);
    assert((TEST_HOLD_TICKS-1U)*AUTO_TICKS>=780U);
    assert(TEST_TIMEOUT_TICKS*AUTO_TICKS>=5200U);
    TestRun s={1,0,0};
    unsigned ramps=0, idles=0, steps=0;
    for (unsigned i=0;i<10000;i++) {
        uint8_t old=s.stage;
        uint16_t target=test_target(old);
        uint8_t result=test_tick(&s,target?SETTLE_TICKS:0);
        if (s.stage!=old) {
            if (target==FIRST_MV) ++ramps;
            else if (!target) ++idles;
            else ++steps;
        }
        if (result==TEST_DONE) { assert(!target); break; }
        assert(result==TEST_RUNNING);
    }
    assert(ramps==3 && idles==2 && steps==(S72_TEST_MAX_MV-FIRST_MV)/100U);
    assert(s.stage==TEST_LAST_STAGE+1);
    s=(TestRun){1,0,0};
    for (unsigned i=1;i<TEST_TIMEOUT_TICKS;i++) assert(test_tick(&s,0)==TEST_RUNNING);
    assert(test_tick(&s,0)==TEST_FAILED);
    s=(TestRun){1,0,0};
    for (unsigned i=1;i<TEST_HOLD_TICKS;i++) assert(test_tick(&s,SETTLE_TICKS)==TEST_RUNNING);
    assert(test_tick(&s,0)==TEST_RUNNING && !s.held && s.stage==1);
    puts("S72 automatic test sequence PASS");
}
