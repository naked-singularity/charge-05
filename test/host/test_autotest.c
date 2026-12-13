#include "s72_autotest.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    Control c={0}; assert(control_due(&c,CONTROL_SLOW,0,9900,9900));
    assert(TEST_IDLE_TICKS*CONTROL_GROUP_LOOPS>=210U);
    assert((TEST_HOLD_TICKS-1U)*CONTROL_GROUP_LOOPS>=780U);
    assert(TEST_TIMEOUT_TICKS*CONTROL_GROUP_LOOPS>=5205U);
    TestRun s={1,0,0};
    unsigned ramps=0,idles=0,steps=0;
    uint16_t target=FIRST_MV;
    for(unsigned i=0;i<10000;i++) {
        uint8_t old=s.stage;
        uint8_t result=test_tick(&s,target,target?SETTLE_TICKS:0,2U+i%3U);
        if(s.stage!=old) {
            if(target==FIRST_MV) ++ramps;
            else if(!target) ++idles;
            else ++steps;
            assert(result==TEST_ADVANCE);
            uint16_t next=test_next_target(s.stage,target);
            assert(next==(s.stage==2U || s.stage==4U || s.stage>TEST_LAST_STAGE ? 0U :
                         s.stage<=5U ? FIRST_MV : FIRST_MV+(s.stage-5U)*100U));
            target=next;
        }
        if(result==TEST_DONE) {assert(!target); break;}
        assert(result==TEST_RUNNING || result==TEST_ADVANCE);
    }
    assert(ramps==3 && idles==2 && steps==(S72_TEST_MAX_MV-FIRST_MV)/100U);
    assert(s.stage==TEST_LAST_STAGE+1);
    s=(TestRun){1,0,0};
    for(unsigned i=0;i<TEST_TIMEOUT_TICKS/3U-1U;i++)
        assert(test_tick(&s,FIRST_MV,0,3)==TEST_RUNNING);
    assert(test_tick(&s,FIRST_MV,0,3)==TEST_FAILED);
    s=(TestRun){1,0,0};
    assert(test_tick(&s,FIRST_MV,SETTLE_TICKS,4)==TEST_RUNNING && s.held==1);
    for(unsigned i=0;i<77;i++)
        assert(test_tick(&s,FIRST_MV,SETTLE_TICKS,2)==TEST_RUNNING);
    assert(s.held==155 && s.stage==1);
    assert(test_tick(&s,FIRST_MV,0,4)==TEST_RUNNING && !s.held);
    assert(test_tick(&s,FIRST_MV,SETTLE_TICKS,2)==TEST_RUNNING);
    for(unsigned i=0;i<51;i++)
        assert(test_tick(&s,FIRST_MV,SETTLE_TICKS,3)==TEST_RUNNING);
    assert(s.held==154 && s.stage==1);
    assert(test_tick(&s,FIRST_MV,SETTLE_TICKS,3)==TEST_ADVANCE && s.stage==2);
    for(unsigned i=0;i<13;i++) assert(test_tick(&s,0,0,3)==TEST_RUNNING && s.stage==2);
    assert(test_tick(&s,0,0,3)==TEST_ADVANCE && s.stage==3);
    puts("S72 variable-cadence automatic sequence PASS");
}
