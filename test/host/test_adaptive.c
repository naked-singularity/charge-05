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
typedef struct { unsigned ticks; double peak; uint16_t duty; } Result;
static Result simulate(int adaptive,double tau,int shift,int load,unsigned noise,
                       uint16_t target)
{
    Control s={0}; uint8_t settled=0; uint16_t d=0;
    double v=plant(-shift)-load,peak=v;
    const double period=adaptive ? AUTO_TICKS*.01175 : .235;
    for (unsigned k=1;k<=500;k++) {
        double eq=plant((int)d-shift)-load;
        double early=eq+(v-eq)*exp(-(period-ADAPT_LATE_LOOPS*.01175)/tau);
        /* Sample extrema within monotonic first-order interval, not scope data. */
        v=eq+(v-eq)*exp(-period/tau);
        if (v>peak) peak=v;
        uint16_t m=(uint16_t)lround(v+(int)(k%3==0?noise:0)-(int)(k%3==1?noise:0));
        uint16_t e=(uint16_t)lround(early+(int)(k%2?noise:0));
        assert(!sample_fault(m,0));
        if (adaptive) d=auto_next(&s,d,target,m,e);
        else d=baseline(&settled,d,target,m);
        if (adaptive ? s.settled>=SETTLE_TICKS : settled>=3U) return (Result){k,peak,d};
    }
    return (Result){0,peak,d};
}
int main(void)
{
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    const double taus[]={.05,.10,.20,.50};
    for(unsigned i=0;i<4;i++) for(int shift=-200;shift<=200;shift+=200)
    for(unsigned noise=0;noise<=6;noise+=6) {
        int load=shift==200?60:0;
        Result a=simulate(1,taus[i],shift,load,noise,12000);
        Result b=simulate(0,taus[i],shift,load,noise,12000);
        printf("tau=%.2f shift=%d load=%d noise=%u adaptive=%.3fs peak=%.1fmV baseline=%.3fs peak=%.1fmV\n",
               taus[i],shift,load,noise,a.ticks*AUTO_TICKS*.01175,a.peak,b.ticks*.235,b.peak);
        fflush(stdout);
        assert(a.ticks && b.ticks && a.ticks*AUTO_TICKS<b.ticks*20U);
        assert(a.peak<=12100);
    }
    /* Saturation and recovery: no learning from a clipped command. */
    Control s={0};
    for(unsigned i=0;i<10;i++)
        assert(auto_next(&s,COUNTS,12000,11000,11000)==COUNTS);
    assert(!s.valid && !s.flat);
    assert(auto_next(&s,COUNTS,12000,12300,12300)<COUNTS);
    /* Upper synthetic plant: starts from known 13.4V duty; saturates
       at 13.449V, or reaches 13.5V with deliberately shallow slope.
       Separate from earlier extrapolated first-order plant. */
    for (unsigned reach=0;reach<2;reach++) {
        control_reset(&s);
        uint16_t duty=2949;
        unsigned k;
        double v=13375;
        for (k=1;k<400;k++) {
            double eq=13375+(duty-2949)*(reach?0.5:0.3);
            double ceil=reach?13530:13449;
            if (eq>ceil) eq=ceil;
            double early=eq+(v-eq)*exp(-((AUTO_TICKS-ADAPT_LATE_LOOPS)*.01175)/.10);
            v=eq+(v-eq)*exp(-(AUTO_TICKS*.01175)/.10);
            uint16_t mv=(uint16_t)lround(v);
            assert(!sample_fault(mv,0));
            duty=auto_next(&s,duty,13500,mv,(uint16_t)lround(early));
            if (reach ? s.settled>=SETTLE_TICKS : duty==COUNTS) break;
        }
        printf("upper reach=%u ticks=%u time=%.3fs duty=%u V=%.2f settled=%u\n",
               reach,k,k*AUTO_TICKS*.01175,duty,v,s.settled);
        fflush(stdout);
        assert(k<400);
        if (reach) assert(s.settled>=SETTLE_TICKS && v<=13525);
        else assert(duty==COUNTS && s.settled<SETTLE_TICKS);
    }
    /* Observed slow acquisition gap, synthetic shallow plant. */
    control_reset(&s);
    uint16_t duty=3148;
    double v=13458;
    unsigned k;
    for(k=1;k<=400;k++) {
        double eq=13458+(duty-3148)*.05;
        double early=eq+(v-eq)*exp(-((AUTO_TICKS-ADAPT_LATE_LOOPS)*.01175)/.10);
        v=eq+(v-eq)*exp(-(AUTO_TICKS*.01175)/.10);
        duty=auto_next(&s,duty,13500,(uint16_t)lround(v),(uint16_t)lround(early));
        if(s.settled>=SETTLE_TICKS) break;
    }
    printf("acquisition gap ticks=%u time=%.3fs duty=%u V=%.2f\n",k,k*AUTO_TICKS*.01175,duty,v);
    assert(k<400 && v<=13525 && duty<COUNTS);
    puts("Adaptive synthetic model regression PASS");
}
