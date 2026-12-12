#include "s72_control.h"
#include <assert.h>
#include <stdio.h>
static uint16_t next(uint16_t d,uint16_t t,uint16_t m) {
    Control s={0}; return auto_next(&s,d,t,m);
}
int main(void)
{
    uint16_t prev=0;
    for (uint16_t sum=0;sum<=16368;++sum) {
#if BENCH_ADC_NEW
        assert(measured_mv(sum)==((uint64_t)sum*VREF_MV*197+384648)/769296);
#else
        assert(measured_mv(sum)==((uint64_t)sum*VREF_MV*57+81840)/163680);
#endif
        uint16_t mv=measured_mv(sum);
        assert(mv>=prev);
        if (mv>=TRIP_MV) assert(sample_fault(mv,0)==FAULT_OVERVOLT);
        else if (mv<MIN_MV) assert(sample_fault(mv,0)==FAULT_LOW);
        else assert(sample_fault(mv,0)==FAULT_NONE);
        prev=mv;
    }
    for (uint16_t d=0;d<=COUNTS;++d) {
        assert(manual_next(d)==(d>COUNTS-41U?COUNTS:d+41U));
        for (uint16_t m=8000;m<=13800;++m) {
            uint16_t n=next(d,12000,m);
            assert(n<=COUNTS);
            if (m<11975) {
                assert(n>=d);
                if (m<11900 && d<FAST_LIMIT) assert(n-d<=82 && n<=FAST_LIMIT);
                else if (m<11900 && d<APPROACH_LIMIT) assert(n-d<=16 && n<=APPROACH_LIMIT);
                else if (m<11850 && d<MID_LIMIT) assert(n-d<=8 && n<=MID_LIMIT);
                else assert(n-d<=4);
            } else if (m>12025) assert(n<=d && d-n<=4);
            else assert(n==d);
        }
    }
    assert(next(0,12000,11800)==82);
    assert(FAST_LIMIT<APPROACH_LIMIT && APPROACH_LIMIT<MID_LIMIT && MID_LIMIT<COUNTS);
#if GATE_PULLDOWN_KOHM == 47
    assert(FAST_LIMIT==1146 && APPROACH_LIMIT==1310 && MID_LIMIT==1474);
#elif GATE_PULLDOWN_KOHM == 15
    assert(FAST_LIMIT==1574 && APPROACH_LIMIT==1800 && MID_LIMIT==2025);
#else
    assert(FAST_LIMIT==1889 && APPROACH_LIMIT==2160 && MID_LIMIT==2430);
#endif
    assert(next(FAST_LIMIT-1,12000,11800)==FAST_LIMIT);
    assert(next(FAST_LIMIT,12000,11800)==FAST_LIMIT+16);
    assert(next(APPROACH_LIMIT-1,12000,11800)==APPROACH_LIMIT);
    assert(next(APPROACH_LIMIT,12000,11800)==APPROACH_LIMIT+8);
    assert(next(MID_LIMIT-1,12000,11800)==MID_LIMIT);
    assert(next(MID_LIMIT,12000,11800)==MID_LIMIT+2);
    assert(next(1500,12000,11950)==1501);
    assert(next(1500,12000,12050)==1499);
    Control s={0};
    for (int i=0;i<3;i++) assert(auto_next(&s,1500,12000,11980)==1500);
    assert(s.settled==3);
    assert(auto_next(&s,1500,12000,11960)==1500);
    assert(auto_next(&s,1500,12000,11954)==1501 && !s.settled);
    assert(auto_next(&s,1500,0,12000)==0);
    assert(button_pressed(0)==BENCH_BUTTON);
    assert(button_pressed(8)==!BENCH_BUTTON);
    /* Physical level -> debounce, including release bounce and held boot. */
    uint8_t idle=BENCH_BUTTON ? 8 : 0, pressed=BENCH_BUTTON ? 0 : 8;
    Touch b={1,0,0,0,0};
    for (int i=0;i<200;i++) assert(!touch_update(&b,button_pressed(pressed),0));
    for (int i=0;i<3;i++) assert(!touch_update(&b,button_pressed(idle),1));
    for (int i=0;i<2;i++) assert(!touch_update(&b,button_pressed(pressed),1));
    assert(!touch_update(&b,button_pressed(idle),1));
    for (int i=0;i<3;i++) assert(!touch_update(&b,button_pressed(pressed),1));
    assert(!touch_update(&b,button_pressed(idle),1));
    assert(!touch_update(&b,button_pressed(pressed),1));
    for (int i=0;i<2;i++) assert(!touch_update(&b,button_pressed(idle),1));
    assert(touch_update(&b,button_pressed(idle),1)==1);
    for (int i=0;i<3;i++) assert(!touch_update(&b,button_pressed(pressed),1));
    for (int i=0;i<88;i++) assert(!touch_update(&b,button_pressed(pressed),1));
    assert(touch_update(&b,button_pressed(pressed),1)==2);
    for (int i=0;i<3;i++) assert(!touch_update(&b,button_pressed(idle),1));
    Touch t={1,0,0,0,0};
    for (int i=0;i<200;i++) assert(touch_update(&t,0,0)==0);
    for (int i=0;i<3;i++) assert(touch_update(&t,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&t,0,1)==0);
    assert(touch_update(&t,0,1)==1);
    for (int i=0;i<3;i++) assert(touch_update(&t,1,1)==0);
    for (int i=0;i<88;i++) assert(touch_update(&t,1,1)==0);
    assert(touch_update(&t,1,1)==2);
    for (int i=0;i<3;i++) assert(touch_update(&t,0,1)==0);
    Touch h={1,0,0,0,0};
    for (int i=0;i<200;i++) assert(touch_update(&h,1,0)==0);
    assert(touch_update(&h,0,1)==0); // bounce must not arm
    assert(touch_update(&h,1,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&h,0,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&h,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&h,0,1)==0);
    assert(touch_update(&h,0,1)==1);
    Touch edge={1,0,0,0,0};
    for (int i=0;i<3;i++) assert(touch_update(&edge,0,0)==0);
    assert(touch_update(&edge,1,0)==0); // one high sample at end of boot
    for (int i=0;i<3;i++) assert(touch_update(&edge,0,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&edge,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&edge,0,1)==0);
    assert(touch_update(&edge,0,1)==1);
    assert(auto_led_mode(0,0,11800,0,0)==LED_IDLE);
    assert(auto_led_mode(0,12000,11980,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,11980,1500,3)==LED_STABLE);
    assert(auto_led_mode(0,12000,11940,1500,3)==LED_STABLE); // until next control sample
    assert(auto_led_mode(0,12000,11940,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,12100,0,0)==LED_LIMIT);
    assert(auto_led_mode(0,13500,13200,COUNTS,0)==LED_LIMIT);
    assert(auto_led_mode(1,12000,12000,0,0)==LED_OVERVOLT);
    assert(auto_led_mode(2,12000,12000,0,0)==LED_LOW);
    assert(led_on(LED_IDLE,0) && !led_on(LED_IDLE,8));
    assert(led_on(LED_STABLE,199));
    assert(led_on(LED_REGULATING,0) && !led_on(LED_REGULATING,10));
    assert(sample_fault(UINT16_MAX,0)==FAULT_ADC);
    assert(sample_fault(UINT16_MAX,1)==FAULT_ADC);
    assert(sample_fault(MIN_MV-1,0)==FAULT_LOW);
    assert(sample_fault(MIN_MV-1,1)==FAULT_NONE);
    assert(sample_fault(MIN_MV,0)==FAULT_NONE);
    assert(sample_fault(TRIP_MV-1,0)==FAULT_NONE);
    assert(sample_fault(TRIP_MV,0)==FAULT_OVERVOLT);
    assert(sample_fault(TRIP_MV,1)==FAULT_OVERVOLT);
    for (uint16_t t=FIRST_MV;t<=LAST_MV;t+=100) {
        assert(next(0,t,t)==0);
        assert(next(COUNTS,t,t-100)==COUNTS);
        assert(next(0,t,t+100)==0);
        assert(next(1000,t,t-ENTER_MV)==1000);
        assert(next(1000,t,t+ENTER_MV)==1000);
        assert(next(1000,t,t-ENTER_MV-1)>1000);
        assert(next(1000,t,t+ENTER_MV+1)<1000);
    }
    puts("S72 host tests PASS");
}
