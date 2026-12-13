#include "s72_control.h"
#include <assert.h>
#include <stdio.h>
#ifndef TEST_VDD_MV
#define TEST_VDD_MV 5000U
#endif
static uint16_t next(uint16_t d,uint16_t t,uint16_t m) {
    Control s={0}; return auto_next(&s,d,t,m,m);
}
static void test_start_assist(void)
{
    StartAssist s={0};
    for (uint8_t i=0;i<99U;++i) start_idle(&s,8933,5080,2048);
    assert(!start_ready(&s,10000,8933));
    start_idle(&s,8933,5080,2048);
    assert(start_ready(&s,10000,8933));
    assert(!start_ready(&s,0,8933));
    assert(!start_ready(&s,9500,8933));
    StartAssist good=s;
    /* Exactly the production ordering: qualify current idle sample,
       then evaluate target. Invalid readings must invalidate history. */
    const uint16_t invalid[][3]={{8960,5080,2048},{8933,5151,2048},
        {8933,4999,2048},{8933,5080,UINT16_MAX},{8933,5080,2100},
        {UINT16_MAX,5080,2048}};
    for (uint8_t i=0;i<sizeof(invalid)/sizeof(invalid[0]);++i) {
        s=good;
        start_idle(&s,invalid[i][0],invalid[i][1],invalid[i][2]);
        assert(!start_ready(&s,10000,invalid[i][0]));
    }
    s=good;
    assert(start_begin(&s,5080,100)==2000);
    assert(!start_ready(&s,10000,8933));
    for (uint8_t i=0;i<START_WAIT_LOOPS;++i)
        assert(start_wait(&s,10000,8933,5080,2048,2000)==1);
    assert(start_wait(&s,10000,8933,5080,2048,2000)==3);
    assert(start_step(&s,2000,8933)==2082);
    assert(start_wait(&s,10000,8960,5080,2048,2082)==0);
    assert(!s.ceiling && !s.wait);
    assert(start_begin(&s,5000,100)==2000);
    assert(start_wait(&s,0,8933,5080,2048,2000)==2);
    assert(!s.wait);
    assert(start_begin(&s,5150,100)==1972);
    assert(start_wait(&s,10000,9040,5080,2048,2000)==2);
    start_begin(&s,5080,100);
    assert(start_wait(&s,10000,8933,5080,2100,2000)==2);
    start_begin(&s,5080,100);
    assert(start_wait(&s,10000,8933,5151,2048,2000)==2);
    start_begin(&s,5080,100);
    assert(start_wait(&s,9000,8933,5080,2048,2000)==2);
    s=good;
    start_idle(&s,8960,5080,2048);
    assert(s.quiet==1 && s.anchor==8960);
    s=good;
    start_idle(&s,8933,5080,0);
    assert(!s.quiet);
    s=good;
    start_idle(&s,9100,5080,2048);
    assert(!s.quiet);
    for (uint16_t v=5000;v<=5150;++v) {
        uint16_t duty=start_begin(&s,v,100);
        assert(duty<=2000 && (uint32_t)duty*v<=2000UL*5080UL);
    }
}

/* New candidate checks, independent of frozen v5 equivalence. */
static void test_map(void)
{
    const uint16_t measured[]={2501,2512,2522,2532,2541,2549,2557,2565,2572,
        2579,2585,2592,2598,2604,2609,2614,2620,2625,2629,2634,2638,2643,
        2647,2651,2655,2659,2663,2667,2671,2674,2678,2681,2685,2688,2692,
        2695,2699,2702,2706,2709,2713,2716,2720,2724,2729,2735};
    const uint8_t x[]={0,5,10,20,30,45}, y[]={0,48,84,137,177,234};
    uint8_t k=1;
    uint16_t prev=0;
    for (uint8_t i=0;i<46;++i) {
        uint16_t target=10000U+(uint16_t)i*100U;
        uint8_t code=(uint8_t)(target/100U);
        uint16_t p=map_pwm_code(code);
        while(i>x[k]) ++k;
        assert(p==2501U+y[k-1]+(uint16_t)(i-x[k-1])*(y[k]-y[k-1])/(x[k]-x[k-1]));
        assert(p>=prev && voltage_error(p,measured[i])<=5U);
        assert(map_ceiling(code)==p-MAP_MARGIN);
        assert((uint32_t)map_ceiling(code)*5150UL<=(uint32_t)(p-128U)*5080UL);
        prev=p;
    }
    assert(map_pwm_code(100)==2501 && map_pwm_code(145)==2735);
    assert(map_pwm_code(105)==2549 && map_pwm_code(110)==2585);
    assert(map_pwm_code(120)==2638 && map_pwm_code(130)==2678);
    StartAssist s={.anchor=8933,.ceiling=2337};
    assert(start_wait(&s,10000,8933,5080,2048,2300)==3);
    assert(start_step(&s,2300,8933)==2337);
    for (uint8_t n=0;n<20;++n)
        assert(start_wait(&s,10000,8933,5080,2048,2337)==1);
    assert(start_wait(&s,10000,8933,5080,2048,2337)==0);
    assert(!s.ceiling);
    s=(StartAssist){.anchor=8933,.ceiling=2337};
    assert(start_wait(&s,10000,8960,5080,2048,2100)==0);
    s=(StartAssist){.anchor=8933,.ceiling=2337};
    assert(start_wait(&s,10000,8933,5080,2100,2100)==2);
    assert(!s.ceiling);
    assert(start_wait(&s,10000,8933,5080,2048,2100)==0);
}

/* Synthetic plant: current-board HOLD knots plus deliberately approximate
 * lower-region dynamics. NOT a measured equilibrium curve or hardware proof.
 * Compare mapped and ordinary v5 with identical 2000 preload/dwell. */
static uint16_t map_plant(int duty)
{
    const uint16_t x[]={0,2000,2100,2200,2300,2400,2501,2549,2585,2638,2678,2735,4096};
    const uint16_t y[]={8933,8935,8955,9000,9100,9320,9981,10480,10980,11980,12980,14480,15100};
    if (duty<=0) return y[0];
    for (uint8_t i=1;i<sizeof(x)/sizeof(x[0]);++i)
        if (duty<=x[i])
            return y[i-1]+(uint16_t)(((uint32_t)(y[i]-y[i-1])*(duty-x[i-1]))/(x[i]-x[i-1]));
    return y[sizeof(y)/sizeof(y[0])-1];
}
typedef struct { uint16_t groups, peak; uint8_t faults; } MapResult;
static MapResult map_model(uint16_t target,int shift,uint8_t lag,uint8_t noise,uint8_t mapped)
{
    Control s={0};
    StartAssist a={.anchor=8933,.quiet=START_QUIET_LOOPS};
    uint16_t d=start_begin(&a,5080,(uint8_t)(target/100U));
    uint16_t early=UINT16_MAX;
    uint8_t groups=0;
    int32_t q=8933L*256;
    MapResult r={0,8933,0};
    for (uint16_t n=1;n<=1100U;++n) {
        q+=((int32_t)map_plant((int)d-shift)*256-q)/lag;
        uint16_t mv=(uint16_t)((q+128)/256+(n%3==0?noise:n%3==1?-(int)noise:0));
        if ((uint16_t)(q/256)>r.peak) r.peak=(uint16_t)(q/256);
        if (sample_fault(mv,0)) { r.faults=1; return r; }
        uint8_t wait=0;
        for (uint8_t i=0;i<5U;++i) {
            wait=start_wait(&a,target,mv,5080,2048,d);
            if (wait!=1) break;
        }
        if (wait==3) {
            if (mapped) d=start_step(&a,d,mv);
            else { a.ceiling=0; wait=0; }
        }
        if (wait==2) { d=0; a.ceiling=0; control_reset(&s); groups=0; early=UINT16_MAX; }
        if (!wait) {
            if (control_due(&s,++groups,target,mv,early)) {
                uint16_t next=auto_next(&s,d,target,mv,early);
                assert(next<=COUNTS);
                if (early==UINT16_MAX || voltage_error(mv,early)>ADAPT_STABLE_MV)
                    assert(next<=d);
                d=next; groups=0;
                if (s.settled>=SETTLE_TICKS && voltage_error(mv,target)<=EXIT_MV) {
                    r.groups=n; return r;
                }
            }
            early=mv;
        }
    }
    return r;
}
static void test_map_model(void)
{
    const uint16_t targets[]={10000,12000,14500};
    unsigned improved=0;
    for (uint8_t i=0;i<3;++i) for (int shift=-86;shift<=86;shift+=86)
    for (uint8_t lag=2;lag<=8;lag*=2) for (uint8_t noise=0;noise<=6;noise+=6) {
        MapResult base=map_model(targets[i],shift,lag,noise,0);
        MapResult map=map_model(targets[i],shift,lag,noise,1);
        printf("MAP model %u shift=%d lag=%u noise=%u base=%u/%u/%u map=%u/%u/%u\\n",
            targets[i],shift,lag,noise,base.groups,base.peak,base.faults,
            map.groups,map.peak,map.faults);
        /* No new model fault where baseline did not fault; require completion
         * wherever ordinary v5 completes. Compare peak separately in report. */
        assert(!map.faults || base.faults);
        if (base.groups) assert(map.groups);
        if (map.groups && base.groups && map.groups<base.groups) ++improved;
    }
    assert(improved);
}

int main(void)
{
    test_start_assist();
    test_map();
    test_map_model();
    uint16_t prev=0;
    for (uint16_t sum=0;sum<=16368;++sum) {
        assert(measured_mv_at(sum,TEST_VDD_MV)==((uint64_t)sum*TEST_VDD_MV*45+90024)/180048);
        uint16_t mv=measured_mv_at(sum,TEST_VDD_MV);
        assert(mv>=prev);
        if (mv>=TRIP_MV) assert(sample_fault(mv,0)==FAULT_OVERVOLT);
        else if (mv<MIN_MV) assert(sample_fault(mv,0)==FAULT_LOW);
        else assert(sample_fault(mv,0)==FAULT_NONE);
        prev=mv;
    }
    for (uint16_t d=0;d<=COUNTS;++d) {
        for (uint16_t m=8000;m<=TRIP_MV;++m) {
            uint16_t n=next(d,12000,m);
            assert(n<=COUNTS);
            if (m>=TRIP_MV) assert(n==0);
            else if (m<11975) {
                assert(n>=d && n-d<=48);
                if (m>=11750) assert(n-d<=2);
                if (m>=11900) assert(n-d<=1);
            } else if (m>12025) assert(n<=d && d-n<=16);
            else assert(n==d);
        }
    }
    Control s={0};
    assert(!control_due(&s,1,12000,9900,UINT16_MAX));
    assert(!control_due(&s,2,12000,9900,9900));
    assert(control_due(&s,3,12000,9900,9900));
    s.evidence=2; s.gain=16; s.valid=1; s.prev_mv=9900;
    assert(control_due(&s,2,12000,9900,9900));
    assert(!control_due(&s,2,12000,9930,9900));
    assert(!control_due(&s,2,12000,10100,10090));
    assert(!control_due(&s,3,12000,10500,10500));
    assert(control_due(&s,4,12000,10500,10400));
    assert(!control_due(&s,3,12000,11800,11700));
    assert(control_due(&s,3,12000,12100,12000));
    assert(!control_due(&s,2,12000,12300,12000));
    assert(!control_due(&s,2,12000,12300,12200));
    assert(control_due(&s,2,12000,12300,12280));
    assert(!control_due(&s,2,12000,12300,12400));
    s.settled=SETTLE_TICKS;
    assert(control_due(&s,2,12000,11700,11720));
    assert(!control_due(&s,2,12000,11700,11800));
    assert(!control_due(&s,2,12000,11980,11980));
    control_reset(&s);
    s.valid=2; s.evidence=2; s.prev_mv=13458;
    assert(control_due(&s,2,13500,13458,13458));
    assert(!control_due(&s,2,13500,13480,13480));
    s.settled=1;
    assert(!control_due(&s,2,13500,13458,13458));
    assert(control_due(&s,3,13500,13480,13480));
    s.settled=SETTLE_TICKS;
    assert(!control_due(&s,2,13500,13458,13458));
    assert(control_due(&s,3,13500,13458,13458));
    control_reset(&s);
    for (unsigned i=0;i<SETTLE_TICKS;i++) {
        assert(auto_next(&s,1500,12000,11980,11980)==1500);
        assert(s.settled==i+1);
    }
    assert(s.settled==SETTLE_TICKS);
    assert(auto_next(&s,1500,12000,11960,11960)==1500);
    assert(auto_next(&s,1500,12000,11954,11954)==1501 && !s.settled);
    assert(auto_next(&s,1500,0,12000,12000)==0);
    assert(!s.valid && !s.gain && !s.evidence);
    assert(auto_next(&s,1500,12000,11000,10900)==1500); // rising
    assert(auto_next(&s,1500,12000,12100,12190)==1500); // falling
    assert(auto_next(&s,1500,12000,12300,12200)==1496); // rising overshoot
    assert(auto_next(&s,1500,12000,TRIP_MV,TRIP_MV)==0);
    assert(auto_next(&s,1500,12000,UINT16_MAX,12000)==0);
    assert(!s.valid && !s.gain && !s.evidence);
    uint16_t d=auto_next(&s,0,12000,9900,9900);
    assert(d==48);
    d=auto_next(&s,d,12000,9904,9904); assert(s.evidence==1 && d==96);
    d=auto_next(&s,d,12000,9900,9900); assert(s.evidence==2 && d==178);
    d=auto_next(&s,d,12000,11500,11500);
    assert(!s.evidence && s.gain>=19 && d<=191);
    control_reset(&s);
    d=auto_next(&s,2000,12000,10000,10000);
    assert(d==2048);
    d=auto_next(&s,d,12000,9900,9900);
    assert(!s.evidence && s.gain==32 && d<=2081);
    for (unsigned i=0;i<3;i++) d=auto_next(&s,d,12000,9900,9900);
    assert(s.gain==ADAPT_GAIN_DEFAULT && s.evidence==3 && d>=2200);
    /* Observed 27mV reverse pair: don't latch high gain. */
    control_reset(&s);
    d=auto_next(&s,178,12000,9932,9932); assert(d==226);
    d=auto_next(&s,d,12000,9905,9905); assert(s.gain==16 && !s.evidence);
    d=auto_next(&s,d,12000,9905,9905);
    d=auto_next(&s,d,12000,9905,9905); assert(s.evidence==2 && s.gain==16);
    /* Upper plateau: build evidence from small steps, then withdraw on movement. */
    control_reset(&s); d=2949;
    for (unsigned i=0;i<8;i++) d=auto_next(&s,d,13500,13449,13449);
    assert(d==2957 && s.evidence==0);
    d=auto_next(&s,d,13500,13449,13449); assert(d==2959 && s.evidence==1);
    for (unsigned i=0;i<4;i++) d=auto_next(&s,d,13500,13449,13449);
    assert(s.evidence==2);
    for (unsigned i=0;i<2;i++) d=auto_next(&s,d,13500,13449,13449);
    assert(s.evidence==3);
    uint16_t old=d; d=auto_next(&s,d,13500,13480,13480);
    assert(d==old && !s.evidence); // within HOLD acquisition, not an extra probe
    /* At 13V setpoint, low response below 13V may also earn a probe. */
    control_reset(&s); d=2744;
    for (unsigned i=0;i<15;i++) d=auto_next(&s,d,13000,12949,12949);
    assert(s.evidence>=2 && control_due(&s,2,13000,12949,12949));
    /* 26–45mV gap: carry earned evidence, bounded to four counts. */
    control_reset(&s); d=3100;
    for (unsigned i=0;i<16;i++) d=auto_next(&s,d,13500,13458,13458);
    assert(s.evidence>=2);
    old=d; d=auto_next(&s,d,13500,13458,13458);
    assert(d-old==4);
    old=d; d=auto_next(&s,d,13500,13458,13400);
    assert(d==old && !s.evidence && !s.valid);
    control_reset(&s);
    for (unsigned i=0;i<SETTLE_TICKS;i++) assert(auto_next(&s,3100,13500,13480,13480)==3100);
    assert(s.settled==SETTLE_TICKS);
    for (unsigned i=0;i<20;i++) assert(auto_next(&s,3100,13500,13458,13458)==3100);
    assert(s.settled==SETTLE_TICKS && !s.evidence);
    control_reset(&s); d=2949;
    for (unsigned i=0;i<15;i++) d=auto_next(&s,d,13500,13449,13449);
    old=d; d=auto_next(&s,d,13500,13449,13400);
    assert(d==old && !s.evidence && !s.valid);
    control_reset(&s); d=2949;
    for (unsigned i=0;i<15;i++) d=auto_next(&s,d,13500,13449,13449);
    old=d; d=auto_next(&s,d,13500,13415,13415);
    assert(d-old==1 && !s.evidence); // disturbance invalidates cumulative evidence
    control_reset(&s);
    for (int i=0;i<3;i++) assert(auto_next(&s,1500,12000,11980,11900)==1500);
    assert(!s.settled);
    assert(button_pressed(0)==1);
    assert(button_pressed(8)==0);
    /* Fail-safe local STOP on first low sample; release qualifies ARM. */
    uint8_t release=3;
    assert(button_blocked(&release,0));
    assert(button_blocked(&release,0));
    assert(!button_blocked(&release,0));
    assert(button_blocked(&release,1));
    for (unsigned i=0;i<200;i++) assert(button_blocked(&release,1));
    assert(button_blocked(&release,0));
    assert(button_blocked(&release,1)); /* bounce restarts release qualification */
    assert(button_blocked(&release,0));
    assert(button_blocked(&release,0));
    assert(!button_blocked(&release,0));
    assert(!button_blocked(&release,0));
    assert(auto_led_mode(0,0,11800,0,0)==LED_IDLE);
    assert(auto_led_mode(0,12000,11980,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,11980,1500,SETTLE_TICKS)==LED_STABLE);
    assert(auto_led_mode(0,12000,11940,1500,SETTLE_TICKS)==LED_STABLE); // until next control sample
    assert(auto_led_mode(0,12000,11940,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,12100,0,0)==LED_LIMIT);
    assert(auto_led_mode(0,13500,13200,COUNTS,0)==LED_LIMIT);
    assert(auto_led_mode(1,12000,12000,0,0)==LED_OVERVOLT);
    assert(auto_led_mode(2,12000,12000,0,0)==LED_LOW);
    for (uint8_t mode=LED_IDLE; mode<=LED_LOW; ++mode)
        assert(led_healthy(mode)==(mode<LED_LIMIT));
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
    /* Actual extended range, including unreachable ceiling and latched-fault command. */
    assert(LAST_MV==14500U && TRIP_MV==14800U);
    control_reset(&s);
    for (unsigned i=0;i<SETTLE_TICKS;i++)
        assert(auto_next(&s,4000,LAST_MV,14480,14480)==4000);
    assert(s.settled==SETTLE_TICKS);
    assert(auto_next(&s,4000,LAST_MV,14544,14544)==4000);
    assert(auto_next(&s,4000,LAST_MV,14546,14546)<4000);
    control_reset(&s);
    assert(auto_next(&s,COUNTS,LAST_MV,14450,14450)==COUNTS);
    assert(auto_led_mode(0,LAST_MV,14450,COUNTS,0)==LED_LIMIT);
    assert(auto_next(&s,COUNTS,LAST_MV,TRIP_MV,TRIP_MV)==0);
    assert(!s.settled && !s.valid && !s.gain);
    puts("S72 host tests PASS");
}
