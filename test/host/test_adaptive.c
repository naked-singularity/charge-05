#include "s72_control.h"
#include <assert.h>
#include <stdio.h>
#include <math.h>

/* Auto v4 reference, frozen at 3d364df; host comparison ONLY. */
static uint16_t baseline(uint8_t *settled,uint16_t d,uint16_t t,uint16_t m)
{
    uint16_t e=voltage_error(t,m);
    if (*settled>=3 && e<=45) return d;
    if (e<=25) { if (*settled<3) ++*settled; return d; }
    *settled=0;
    if (m<t && e>100 && d<2160) {
        uint16_t l=d<1889?1889:2160, step=d<1889?82:16;
        return d+(l-d<step?l-d:step);
    }
    if (m<t && e>150 && d<2430) return d+(2430-d<8?2430-d:8);
    uint16_t step=e>250?4:e>100?2:1;
    if (m>t) return d>step ? (uint16_t)(d-step) : 0;
    return d>COUNTS-step ? (uint16_t)COUNTS : (uint16_t)(d+step);
}
/* Synthetic piecewise-linear equilibrium, approximated from dynamic log
 * pairs near 12V, extrapolated above. NOT a measured static plant map. */
static double plant(int d)
{
    const int x[]={0,2049,2160,2280,2430,2530,2582,2622,2670,2686,2690,2730,2790,4096};
    const int y[]={9920,9927,9932,10001,10167,10522,10842,11159,11679,11950,12000,12640,13500,14000};
    if (d<=0) return y[0];
    if (d>=4096) return y[13];
    for (unsigned i=1;i<14;i++)
        if (d<=x[i]) return y[i-1]+(double)(y[i]-y[i-1])*(d-x[i-1])/(x[i]-x[i-1]);
    return 14000;
}
/* Five-loop sample model; modes 0=historical Auto v4, 1=fixed15 v3,
 * 2=variable v4. Same plant/noise sequence by elapsed group. */
typedef struct { unsigned groups, cadence[3]; double peak; uint16_t duty; } Result;
static void model_step(Control *s,uint8_t *settled,uint16_t *d,uint16_t target,
    double *v,double eq,double tau,unsigned noise,unsigned mode,Result *r)
{
    uint16_t early=UINT16_MAX,m=0;
    unsigned g;
    for(g=1;g<=CONTROL_SLOW;g++) {
        *v=eq+(*v-eq)*exp(-.05875/tau);
        if(*v>r->peak) r->peak=*v;
        ++r->groups;
        m=(uint16_t)lround(*v+(int)(r->groups%3==0?noise:0)-(int)(r->groups%3==1?noise:0));
        assert(!sample_fault(m,0));
        if (mode==2 ? control_due(s,g,target,m,early) : g==(mode==1?3U:4U)) break;
        early=m;
    }
    assert(g>=2 && g<=4);
    ++r->cadence[g-2];
    *d=mode?auto_next(s,*d,target,m,early):baseline(settled,*d,target,m);
    r->duty=*d;
}
static Result simulate(unsigned mode,double tau,int shift,int load,unsigned noise,uint16_t target)
{
    Control s={0}; uint8_t settled=0; uint16_t d=0;
    double v=plant(-shift)-load;
    Result r={0,{0},v,0};
    for(unsigned k=0;k<500;k++) {
        model_step(&s,&settled,&d,target,&v,plant((int)d-shift)-load,tau,noise,mode,&r);
        if(mode ? s.settled>=SETTLE_TICKS : settled>=3U) return r;
    }
    r.groups=0; return r;
}
int main(void)
{
    #ifdef S72_STOP_ONLY_UI
    uint8_t release=3; assert(button_blocked(&release,0)); assert(led_healthy(LED_IDLE));
    #else
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    #endif
    const double taus[]={.05,.10,.20,.50};
    for(unsigned i=0;i<4;i++) for(int shift=-200;shift<=200;shift+=200)
    for(unsigned noise=0;noise<=6;noise+=6) {
        int load=shift==200?60:0;
        Result a=simulate(2,taus[i],shift,load,noise,12000);
        Result fixed=simulate(1,taus[i],shift,load,noise,12000);
        Result b=simulate(0,taus[i],shift,load,noise,12000);
        printf("tau=%.2f shift=%d load=%d noise=%u variable=%.3fs peak=%.1fmV fixed15=%.3fs peak=%.1fmV baseline=%.3fs cadence=%u/%u/%u\n",
            taus[i],shift,load,noise,a.groups*.05875,a.peak,fixed.groups*.05875,fixed.peak,b.groups*.05875,
            a.cadence[0],a.cadence[1],a.cadence[2]);
        fflush(stdout);
        assert(a.groups && fixed.groups && b.groups && a.groups<b.groups);
        assert(a.peak<=12100 && fixed.peak<=12100);
        assert(a.cadence[0] && a.cadence[1] && a.cadence[2]);
    }
    Control s={0};
    for(unsigned i=0;i<10;i++) assert(auto_next(&s,COUNTS,12000,11000,11000)==COUNTS);
#ifdef S72_SHARED_EVIDENCE
    assert(!s.valid && !s.evidence);
#else
    assert(!s.valid && !s.flat);
#endif
    assert(auto_next(&s,COUNTS,12000,12300,12300)<COUNTS);
    for(unsigned mode=1;mode<=2;mode++) for(unsigned scenario=0;scenario<3;scenario++) {
        control_reset(&s); uint8_t settled=0;
        uint16_t duty=scenario==2?3148:2949, start=duty;
        double v=scenario==2?13458:13375, initial=v;
        double slope=scenario==0?.3:scenario==1?.5:.05;
        double ceiling=scenario==0?13449:13530;
        Result r={0,{0},v,duty}; unsigned k;
        for(k=0;k<600;k++) {
            double eq=initial+((int)duty-start)*slope;
            if(eq>ceiling) eq=ceiling;
            model_step(&s,&settled,&duty,13500,&v,eq,.10,0,mode,&r);
            if(scenario==0?duty==COUNTS:s.settled>=SETTLE_TICKS) break;
        }
        printf("upper scenario=%u mode=%u time=%.3fs duty=%u V=%.2f settled=%u cadence=%u/%u/%u\n",
            scenario,mode,r.groups*.05875,duty,v,s.settled,r.cadence[0],r.cadence[1],r.cadence[2]);
        fflush(stdout);
        assert(k<600 && r.peak<=13525);
        if(scenario==0) assert(duty==COUNTS && s.settled<SETTLE_TICKS);
        else assert(s.settled>=SETTLE_TICKS && duty<COUNTS);
    }
    puts("Adaptive variable-cadence synthetic regression PASS");
}
