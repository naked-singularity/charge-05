#include "s72_map.h"
#include "s72_limits.h"
#include "s72_charge.h"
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
    assert(start_begin(&s,5080)==2000);
    assert(!start_ready(&s,10000,8933));
    for (uint8_t i=0;i<START_WAIT_LOOPS;++i)
        assert(start_wait(&s,10000,8933,5080,2048)==1);
    assert(start_wait(&s,10000,8933,5080,2048)==0);
    assert(start_begin(&s,5000)==2000);
    assert(start_wait(&s,0,8933,5080,2048)==2);
    assert(!s.wait);
    assert(start_begin(&s,5150)==1972);
    assert(start_wait(&s,10000,9040,5080,2048)==2);
    start_begin(&s,5080);
    assert(start_wait(&s,10000,8933,5080,2100)==2);
    start_begin(&s,5080);
    assert(start_wait(&s,10000,8933,5151,2048)==2);
    start_begin(&s,5080);
    assert(start_wait(&s,9000,8933,5080,2048)==2);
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
        uint16_t duty=start_begin(&s,v);
        assert(duty<=2000 && (uint32_t)duty*v<=2000UL*5080UL);
    }
}

/* Actual replacement controller, not the historical auto_next entry. */
static uint16_t plant(int duty)
{
    const uint16_t x[]={0,2000,2100,2200,2300,2400,2501,2549,2585,2638,2678,2735,4096};
    const uint16_t y[]={8933,8935,8955,9000,9100,9320,9981,10480,10980,11980,12980,14480,15100};
    if (duty<=0) return y[0];
    for (uint8_t i=1;i<sizeof(x)/sizeof(x[0]);++i)
        if (duty<=x[i]) return y[i-1]+(uint16_t)((uint32_t)(y[i]-y[i-1])*
                                         (duty-x[i-1])/(x[i]-x[i-1]));
    return y[12];
}
typedef struct {
    uint16_t duty,early,peak;
    int32_t q;
    uint8_t groups, faults;
    Control v5;
    MapControl map;
} Model;
static void model_reset(Model *m,uint8_t seed)
{
    control_reset(&m->v5);
    map_reset(&m->map);
    (void)seed;
    m->groups=0;
    m->early=UINT16_MAX;
}
static unsigned model_acquire(Model *m,uint16_t target,int shift,uint8_t lag,
                              uint8_t noise,uint8_t candidate,uint8_t require_change)
{
    m->peak=0;
    uint8_t changed=0;
    for (unsigned n=1;n<=1100;++n) {
        m->q+=((int32_t)plant((int)m->duty-shift)*256-m->q)/lag;
        uint16_t mv=(uint16_t)((m->q+128)/256+(n%3==0?noise:n%3==1?-(int)noise:0));
        if ((uint16_t)(m->q/256)>m->peak) m->peak=(uint16_t)(m->q/256);
        if (sample_fault(mv,0)) { m->faults++; return 0; }
        ++m->groups;
        if (candidate?map_due(&m->map,m->groups,target,mv,m->early):
                     control_due(&m->v5,m->groups,target,mv,m->early)) {
            uint16_t next=candidate?map_next(&m->map,m->duty,target,mv,m->early):
                              auto_next(&m->v5,m->duty,target,mv,m->early);
            assert(next<=COUNTS);
            if (m->early==UINT16_MAX || voltage_error(mv,m->early)>ADAPT_STABLE_MV)
                assert(next<=m->duty);
            changed|=next!=m->duty;
            m->duty=next;
            m->groups=0;
            if ((candidate?m->map.settled:m->v5.settled)>=SETTLE_TICKS &&
                voltage_error(mv,target)<=EXIT_MV && (!require_change || changed)) return n;
        }
        m->early=mv;
    }
    return 0;
}
static void test_map_feedback(void)
{
    const uint8_t x[]={0,5,10,20,30,45},y[]={0,48,84,137,177,234};
    uint8_t k=1;
    for (uint8_t i=0;i<46;++i) {
        while(i>x[k]) ++k;
        assert(map_offset(10000U+(uint16_t)i*100U)==y[k-1]+
            (uint16_t)(i-x[k-1])*(y[k]-y[k-1])/(x[k]-x[k-1]));
    }
    assert(map_offset(0)==0 && map_offset(UINT16_MAX)==234);
    MapControl s={0};
    for (uint8_t i=0;i<SETTLE_TICKS;++i)
        assert(map_next(&s,2501,10000,9981,9981)==2501);
    assert(s.settled==SETTLE_TICKS);
    assert(map_next(&s,2501,10000,10044,10044)==2501);
    assert(map_next(&s,2501,10000,10046,10046)<2501);
    assert(map_next(&s,2501,0,10000,10000)==0);
    assert(map_next(&s,2501,10000,TRIP_MV,TRIP_MV)==0);
    assert(map_next(&s,2501,10000,UINT16_MAX,10000)==0);
    s=(MapControl){0};
    for (uint8_t n=0;n<99;++n) map_idle(&s,8933,5080,2048);
    assert(!map_ready(&s,10000,8933));
    map_idle(&s,8933,5080,2048);
    assert(map_ready(&s,10000,8933));
    assert(!map_ready(&s,0,8933));
    assert(map_begin(&s,10000)==2301);
    map_reset(&s);
    for (uint8_t n=0;n<100;++n)
        map_idle(&s,n%2?8969:8935,5080,2048);
    assert(map_ready(&s,12000,8950));
    assert(map_begin(&s,12000)==2438);
    map_reset(&s);
    for (uint8_t n=0;n<100;++n) map_idle(&s,8950,5080,2100);
    assert(!map_ready(&s,12000,8950));
    for (uint8_t n=0;n<100;++n) map_idle(&s,8950,5151,2048);
    assert(!map_ready(&s,12000,8950));
    map_begin(&s,10000);
    assert(map_wait(&s,10000,9800,5080,2048)==2);
    assert(!s.qual);
    assert(map_begin(&s,14500)==2535);
    for(uint8_t n=0;n<40;++n) assert(map_wait(&s,14500,11000,5080,2048)==1);
    assert(map_wait(&s,14500,11000,5080,2048)==0);
    map_begin(&s,10000);
    assert(map_wait(&s,10000,9300,5151,2048)==2);
    map_begin(&s,10000);
    assert(map_wait(&s,10000,9300,5080,2100)==2);
    map_reset(&s);
    assert(map_next(&s,2600,12000,11000,10900)==2600);
    /* Test the actual new feedback on three full-range targets, three
       synthetic duty shifts, three lags, and two noise levels. */
    const uint16_t targets[]={10000,12000,14500};
    unsigned finished=0, faults=0;
    for (uint8_t i=0;i<3;++i) for (int shift=-86;shift<=86;shift+=86)
    for (uint8_t lag=2;lag<=8;lag*=2) for (uint8_t noise=0;noise<=6;noise+=6) {
        Model base={.duty=2000,.q=8933L*256};
        Model map=base;
        model_reset(&base,0); model_reset(&map,1);
        map.duty=map_begin(&map.map,targets[i]);
        /* Model actual initial wait: same eight five-loop groups for both.
           Initial seed cancellation is modeled at every group. */
        for (uint8_t z=0;z<8;++z) {
            base.q+=((int32_t)plant((int)base.duty-shift)*256-base.q)/lag;
            map.q+=((int32_t)plant((int)map.duty-shift)*256-map.q)/lag;
            uint16_t vm=(uint16_t)(map.q/256);
            assert(!sample_fault(vm,0));
            for (uint8_t k2=0;k2<5;++k2) {
                if(map_wait(&map.map,targets[i],vm,5080,2048)==2) map.duty=0;
            }
        }
        map_reset(&map.map);
        unsigned v=model_acquire(&base,targets[i],shift,lag,noise,0,0);
        unsigned t=model_acquire(&map,targets[i],shift,lag,noise,1,0);
        printf("INTERP start %u shift=%d lag=%u noise=%u v5=%u/%u/%u new=%u/%u/%u\n",
            targets[i],shift,lag,noise,v,base.peak,base.faults,t,map.peak,map.faults);
        finished+=!!t; faults+=map.faults;
        assert(!map.faults);
        assert(t);
    }
    printf("INTERP starts: %u/54 faults=%u\n",finished,faults);
    /* Whole staircase in both directions, using actual preceding PWM,
       not replacing it with the predicted absolute map value. */
    for (uint8_t lag=2;lag<=8;lag*=2) {
        Model m={.duty=2301,.q=8933L*256};
        model_reset(&m,1);
        unsigned sum=0;
        for (uint16_t t=10000;t<=14500;t+=100) {
            unsigned n=model_acquire(&m,t,0,lag,6,1,0);
            assert(n && !m.faults); sum+=n;
            model_reset(&m,0);
        }
        for (uint16_t t=14400;t>=10000;t-=100) {
            unsigned n=model_acquire(&m,t,0,lag,6,1,0);
            assert(n && !m.faults); sum+=n;
            model_reset(&m,0);
        }
        printf("INTERP bidirectional sequence lag=%u groups=%u\n",lag,sum);
    }
    /* Load shifts while HOLD: both signs, three voltages, three lags. */
    for (uint8_t i=0;i<3;++i) for (uint8_t lag=2;lag<=8;lag*=2) {
        uint16_t target=targets[i];
        Model m={.duty=2000,.q=8933L*256};
        model_reset(&m,1);
        assert(model_acquire(&m,target,0,lag,6,1,0));
        /* At 14.5V a synthetic abrupt load removal can exceed OVP before
           any software response. Use low/mid target for comparison. */
        if (target==14500) continue;
        unsigned up=model_acquire(&m,target,16,lag,6,1,1);
        unsigned down=model_acquire(&m,target,0,lag,6,1,1);
        printf("INTERP load %u lag=%u connect=%u remove=%u faults=%u\n",
            target,lag,up,down,m.faults);
        assert(up && down && !m.faults);
    }
}

/* Wider local slopes than the measured unloaded inverse map. Compare
 * actual load recovery, not just successful startup. Synthetic only. */
static unsigned local_recovery(uint16_t target,uint8_t gain,uint8_t lag,
    uint8_t noise,uint8_t remove,uint16_t *peak)
{
    MapControl c={.settled=SETTLE_TICKS};
    uint16_t d=2700, early=target;
    int32_t q=(int32_t)target*256;
    uint8_t groups=0, changed=0;
    int offset=(320+gain/2)/gain;
    if (remove) d+=(uint16_t)offset;
    *peak=0;
    for(unsigned n=1;n<=510;++n) {
        int32_t eq=(int32_t)target+((int32_t)d-2700-(remove?0:offset))*gain;
        q+=(eq*256-q)/lag;
        uint16_t mv=(uint16_t)((q+128)/256+(n%3==0?noise:n%3==1?-(int)noise:0));
        uint16_t dev=voltage_error(mv,target);
        if(dev>*peak) *peak=dev;
        if(sample_fault(mv,0)) return 0;
        if(map_due(&c,++groups,target,mv,early)) {
            uint16_t next=map_next(&c,d,target,mv,early);
            assert(next<=COUNTS);
            if(voltage_error(mv,early)>ADAPT_STABLE_MV) assert(next<=d);
            changed|=next!=d; d=next; groups=0;
            if(changed && c.settled>=SETTLE_TICKS && dev<=EXIT_MV) return n;
        }
        early=mv;
    }
    return 0;
}
static void test_map_stress(void)
{
    const uint8_t slopes[]={6,16,32,48,64};
    unsigned done=0, max_groups=0;
    uint16_t worst=0;
    for(uint16_t target=10000;target<=13000;target+=1000)
    for(uint8_t j=0;j<sizeof(slopes);++j)
    for(uint8_t lag=2;lag<=8;lag*=2)
    for(uint8_t noise=0;noise<=6;noise+=6)
    for(uint8_t remove=0;remove<=1;++remove) {
        uint16_t peak;
        unsigned n=local_recovery(target,slopes[j],lag,noise,remove,&peak);
        if(n) ++done;
        if(n>max_groups) max_groups=n;
        if(peak>worst) worst=peak;
        if(!n) printf("MAP local incomplete t=%u gain=%u lag=%u noise=%u remove=%u peak=%u\n",
                     target,slopes[j],lag,noise,remove,peak);
    }
    printf("MAP local stress %u/240 peak=%u max_groups=%u\n",done,worst,max_groups);
    /* Record wider model failures without pretending that the old v5
       reference is a measured physical envelope. */
    assert(done>=228 && worst<600U);
    /* Thermal-shift scenario, 86 counts over 300s, then recovery. */
    Model m={.duty=2301,.q=8933L*256};
    model_reset(&m,0);
    assert(model_acquire(&m,12000,0,4,6,1,0));
    unsigned hold=0;
    uint16_t drift_peak=0;
    for(unsigned n=1;n<=5106;++n) {
        int shift=-(int)(86UL*n/5106U);
        m.q+=((int32_t)plant((int)m.duty-shift)*256-m.q)/4;
        uint16_t mv=(uint16_t)((m.q+128)/256+(n%3==0?6:n%3==1?-6:0));
        uint16_t e=voltage_error(mv,12000);
        if(e>drift_peak) drift_peak=e;
        assert(!sample_fault(mv,0));
        if(map_due(&m.map,++m.groups,12000,mv,m.early)) {
            m.duty=map_next(&m.map,m.duty,12000,mv,m.early);
            m.groups=0;
        }
        if(m.map.settled>=SETTLE_TICKS && e<=EXIT_MV) ++hold;
        m.early=mv;
    }
    printf("MAP drift groups=%u/5106 peak_error=%u duty=%u\n",hold,drift_peak,m.duty);
    assert(drift_peak<150U);
    assert(model_acquire(&m,12000,-86,4,6,1,0));
}

static const LimitConfig limit_cfg={2048,821,837,42,8626250UL,8793750UL,0,0};
static void test_limit_math(void)
{
    for(uint16_t mv=8000;mv<=14800;mv+=100) {
        for(uint16_t raw=1;raw<4092;++raw) {
            int32_t i=(int32_t)raw-2048;
            uint8_t region=limit_region(&limit_cfg,raw,mv);
            if(i<0) assert(region==(i< -42?LIMIT_REVERSE:LIMIT_CV));
            else if(4*i>3350) assert(region==LIMIT_CC);
            else if((uint32_t)(4*i)*mv>35175000UL) assert(region==LIMIT_CP);
            else if(i>=821 || (uint32_t)i*mv>=8626250UL) assert(region==LIMIT_BAND);
            else assert(region==LIMIT_CV);
            if(region!=LIMIT_CV) assert(limit_pwm(region,2500,2548)<=2500);
        }
    }
    assert(limit_region(&limit_cfg,0,12000)==LIMIT_INVALID);
    assert(limit_region(&limit_cfg,4092,12000)==LIMIT_INVALID);
    assert(limit_region(&limit_cfg,UINT16_MAX,12000)==LIMIT_INVALID);
    assert(limit_region(&limit_cfg,2048,UINT16_MAX)==LIMIT_INVALID);
    assert(limit_region(&limit_cfg,2048,0)==LIMIT_INVALID);
    assert(limit_pwm(LIMIT_CC,3,4096)==0);
    assert(limit_pwm(LIMIT_CP,2500,2480)==2480);
    assert(limit_pwm(LIMIT_BAND,2500,2501)==2500);
    assert(limit_pwm(LIMIT_CV,2500,2501)==2501);
    assert(limit_pwm(LIMIT_INVALID,2500,2501)==0);
    assert(limit_pwm(LIMIT_REVERSE,2500,2501)==0);
}

static const ChargeConfig charge_cfg={14200,13600,12800,50,10,7200,14400,60};
static void test_charge_profile(void)
{
    const ChargeConfig *c=&charge_cfg;
    ChargeProfile s={0};
    assert(charge_config_ok(c));
    assert(sizeof(s)==6);
    assert(charge_target(&s,c)==0);
    assert(charge_update(&s,c,12500,1,1,0,0,1)==0);
    assert(charge_start(&s,c,12500,1));
    assert(s.state==CHARGE_BULK && charge_target(&s,c)==14200);
    assert(!charge_start(&s,c,13000,1)); /* no timer reset by repeated ARM */
    for(unsigned n=0;n<9;++n)
        assert(charge_update(&s,c,14200,1,1,1,1,0)==14200);
    assert(s.state==CHARGE_BULK && s.qualified_s==9);
    charge_update(&s,c,14149,1,0,1,1,0);
    assert(s.qualified_s==0); /* interruption, even without second tick */
    for(unsigned n=0;n<10;++n) charge_update(&s,c,14200,1,1,1,1,0);
    assert(s.state==CHARGE_ABS && !s.qualified_s && !s.wall_s);
    for(unsigned n=0;n<3600;++n) charge_update(&s,c,14200,1,1,1,1,0);
    for(unsigned n=0;n<3600;++n) charge_update(&s,c,14200,1,1,1,0,0);
    assert(s.state==CHARGE_ABS && s.qualified_s==3600 && s.wall_s==7200);
    /* External source at target without own charging cannot finish absorption. */
    for(unsigned n=0;n<3599;++n) charge_update(&s,c,14200,1,1,1,1,0);
    assert(s.state==CHARGE_ABS);
    assert(charge_update(&s,c,14200,1,1,1,1,0)==13600);
    assert(s.state==CHARGE_FLOAT && s.reason==CHARGE_ABS_COMPLETE);
    for(unsigned n=0;n<59;++n) charge_update(&s,c,12800,1,1,0,0,1);
    assert(s.state==CHARGE_FLOAT && s.qualified_s==59);
    charge_update(&s,c,12801,1,0,0,0,1);
    assert(s.qualified_s==0);
    for(unsigned n=0;n<59;++n) charge_update(&s,c,12800,1,1,0,0,1);
    assert(charge_update(&s,c,12800,1,1,0,0,1)==14200);
    assert(s.state==CHARGE_BULK);
    /* Wall timeout even when charge-valid time is zero; reason differs. */
    for(unsigned n=0;n<10;++n) charge_update(&s,c,14200,1,1,1,0,0);
    assert(s.state==CHARGE_ABS); /* external source reaches voltage, but no own current */
    for(unsigned n=0;n<14399;++n) charge_update(&s,c,14200,1,1,1,0,0);
    assert(s.state==CHARGE_ABS && s.qualified_s==0);
    assert(charge_update(&s,c,14200,1,1,1,0,0)==13600);
    assert(s.state==CHARGE_FLOAT && s.reason==CHARGE_ABS_TIMEOUT);
    /* No automatic start after STOP/reset or fault. */
    charge_stop(&s);
    assert(s.state==CHARGE_OFF && !charge_update(&s,c,12500,1,1,0,0,1));
    assert(charge_start(&s,c,13500,1));
    assert(s.state==CHARGE_FLOAT);
    assert(!charge_update(&s,c,13500,0,0,0,0,0));
    assert(s.state==CHARGE_INHIBIT && s.reason==CHARGE_UNSAFE);
    charge_stop(&s);
    assert(!charge_start(&s,c,12500,1));
    assert(!charge_update(&s,c,12500,1,1,0,0,1));
    s=(ChargeProfile){0};
    assert(!charge_start(&s,c,UINT16_MAX,1));
    assert(s.state==CHARGE_INHIBIT);
    ChargeConfig bad=*c;
    bad.float_mv=bad.abs_mv;
    s=(ChargeProfile){0};
    assert(!charge_start(&s,&bad,12500,1) && s.reason==CHARGE_BAD_CONFIG);
    bad=*c; bad.abs_mv=14500;
    assert(!charge_config_ok(&bad));
    bad=*c; bad.abs_wall_s=7199;
    assert(!charge_config_ok(&bad));
    /* Counters can reach uint16_t maximum without wrap on transition. */
    ChargeConfig edge=*c; edge.abs_valid_s=65535; edge.abs_wall_s=65535;
    s=(ChargeProfile){.state=CHARGE_ABS,.qualified_s=65534,.wall_s=65534};
    assert(charge_update(&s,&edge,14200,1,1,1,1,0)==13600);
    assert(s.reason==CHARGE_ABS_COMPLETE);
    /* All active states: unsafe gate has priority even without timer tick. */
    for(uint8_t st=CHARGE_BULK;st<=CHARGE_FLOAT;++st) {
        s=(ChargeProfile){.state=st};
        assert(charge_update(&s,c,13000,0,0,0,0,0)==0);
        assert(s.state==CHARGE_INHIBIT);
        s=(ChargeProfile){.state=st};
        charge_stop(&s);
        assert(s.state==CHARGE_OFF && charge_target(&s,c)==0);
    }
    /* Use the existing voltage controller for the Absorption->Float
     * target change, without adding a second PWM loop. This is the
     * unloaded synthetic PSU, NOT a battery/load qualification. */
    for(uint8_t lag=2;lag<=8;lag*=2) {
        Model m={.duty=2501,.q=9981L*256};
        model_reset(&m,0);
        assert(model_acquire(&m,c->abs_mv,0,lag,6,1,0));
        s=(ChargeProfile){.state=CHARGE_ABS,.qualified_s=7199,.wall_s=7199};
        uint16_t target=charge_update(&s,c,14200,1,1,1,1,0);
        assert(target==13600 && s.state==CHARGE_FLOAT);
        model_reset(&m,0);
        unsigned n=model_acquire(&m,target,0,lag,6,1,0);
        assert(n && !m.faults && voltage_error((uint16_t)(m.q/256),target)<=EXIT_MV);
        /* External source above Float cannot request another absorption. */
        for(unsigned k=0;k<120;++k)
            assert(charge_update(&s,c,14000,1,1,0,0,0)==13600);
        assert(s.state==CHARGE_FLOAT);
        printf("CHARGE Float target transition lag=%u groups=%u peak=%u mV\n",lag,n,m.peak);
    }
    puts("CHARGE profile transitions, timeout, rebulk, no auto-arm and safety gate PASS");
}


/* Actual integration cadence: over-limit correction each group, CV at
 * map cadence. Model only, includes steady operation and unloading. */
static void test_working_limits(void)
{
    const LimitConfig cfg={2048,737,753,42,7370000UL,7537500UL,670,6700000UL};
    const uint16_t resistance[]={1050,1700,700};
    unsigned complete=0;
    for(uint8_t k=0;k<3;++k) for(uint8_t lag=2;lag<=8;lag*=2) {
        uint16_t d=0,mv=8933,early=mv;
        int32_t q=8933L*256;
        MapControl state={0};
        uint8_t groups=0,region=LIMIT_CV;
        uint16_t maxraw=0;
        uint32_t maxp=0;
        unsigned in_band=0,over=0;
        for(unsigned n=0;n<6000;++n) {
            q+=((int32_t)plant(d)*256-q)/lag;
            mv=(uint16_t)(q/256);
            uint16_t raw=2048U+(uint16_t)(((uint32_t)mv*335U+2UL*resistance[k])/(4UL*resistance[k]));
            region=limit_region(&cfg,raw,mv);
            uint32_t p=(uint32_t)(raw-2048U)*mv;
            if(p>maxp) maxp=p;
            if(raw>maxraw) maxraw=raw;
            if(n>=5900) {
                in_band+=region==LIMIT_BAND;
                over+=region==LIMIT_CC||region==LIMIT_CP;
            }
            ++groups;
            if(region==LIMIT_CC || region==LIMIT_CP || map_due(&state,groups,14200,mv,early)) {
                uint16_t next=limit_pwm(region,d,map_next(&state,d,14200,mv,early));
                if(region>=LIMIT_BAND && region<=LIMIT_CP) { assert(next<=d); state.settled=0; }
                if(region==LIMIT_APPROACH) assert(next<=d+2U);
                d=next; groups=0;
            }
            assert(!sample_fault(mv,0)); early=mv;
        }
        printf("WORKING R=%u lag=%u mv=%u PWM=%u band=%u/100 over=%u/100 peakraw=%u peakp=%lu\n",
            resistance[k],lag,mv,d,in_band,over,maxraw,(unsigned long)maxp);
        if(k==2) assert(d==0 && (region==LIMIT_CC||region==LIMIT_CP));
        else {
            assert(d>0 && mv<14200U && in_band>0);
            /* Recovery after removal, same PWM state and voltage feedback. */
            Model m={.duty=d,.q=q};
            model_reset(&m,0);
            assert(model_acquire(&m,14200,0,lag,0,1,0));
            ++complete;
        }
    }
    assert(complete==6);
}

int main(void)
{
    test_charge_profile();
    test_limit_math();
    test_working_limits();
    test_start_assist();
    test_map_feedback();
    test_map_stress();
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
