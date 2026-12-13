#include "s72_control.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

/* Same v5 model points; alternative continuous knees are deliberately
 * synthetic and wider than the physical qualification. */
static double plant(double d, unsigned knee)
{
    const double x[]={0,2049,2160,2280,2430,2530,2582,2622,2670,2686,2690,2730,2790,4096};
    const double y[]={9920,9927,9932,10001,10167,10522,10842,11159,11679,11950,12000,12640,13500,14000};
    if(d<=0) return y[0];
    if(knee && d>=2622) {
        const double slopes[]={0,32,48,64};
        double v=11159+(d-2622)*slopes[knee];
        return v>14000?14000:v;
    }
    if(d>=4096) return y[13];
    for(unsigned i=1;i<14;i++)
        if(d<=x[i]) return y[i-1]+(y[i]-y[i-1])*(d-x[i-1])/(x[i]-x[i-1]);
    return 14000;
}
typedef struct {
    Control control;
    uint16_t duty, early;
    unsigned groups, clock, faults;
    double voltage;
} Run;
static void update(Run *r, uint16_t target, double shift, double load,
                   double tau, unsigned noise, unsigned knee)
{
    double eq=plant(r->duty-shift,knee)-load;
    r->voltage=eq+(r->voltage-eq)*exp(-.05875/tau);
    unsigned n=++r->clock;
    uint16_t mv=(uint16_t)lround(r->voltage+(n%3==0?(int)noise:n%3==1?-(int)noise:0));
    if(sample_fault(mv,0)) { ++r->faults; return; }
    if(control_due(&r->control,++r->groups,target,mv,r->early)) {
        uint16_t next=auto_next(&r->control,r->duty,target,mv,r->early);
        assert(next<=COUNTS);
        if(r->early==UINT16_MAX || voltage_error(mv,r->early)>ADAPT_STABLE_MV)
            assert(next<=r->duty);
        r->duty=next; r->groups=0;
    }
    r->early=mv;
}
static unsigned acquire(Run *r,uint16_t target,double shift,double load,
                        double tau,unsigned noise,unsigned knee,double *peak)
{
    control_reset(&r->control); r->groups=0; r->early=UINT16_MAX;
    for(unsigned n=1;n<=1041;n++) {
        update(r,target,shift,load,tau,noise,knee);
        if(r->voltage-target>*peak) *peak=r->voltage-target;
        if(r->faults) return 0;
        if(r->control.settled>=SETTLE_TICKS && fabs(r->voltage-target)<=45)
            return n;
    }
    return 0;
}
int main(void)
{
    #ifdef S72_STOP_ONLY_UI
    uint8_t release=3; assert(button_blocked(&release,0)); assert(led_healthy(LED_IDLE));
    #else
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    #endif
    assert(auto_led_mode(0,0,12000,0,0)==LED_IDLE);
    const double taus[]={.05,.10,.20,.50};
    for(unsigned knee=0;knee<4;knee++) for(unsigned j=0;j<4;j++)
    for(unsigned noise=0;noise<=6;noise+=6)
    for(int shift=-200;shift<=200;shift+=200) {
        double load=knee?0:(shift==200?250:0);
        Run r={0}; r.voltage=plant(-shift,knee)-load;
        unsigned done=0,total=0,max_stage=0,hold=0,drift_n=0;
        double peak=0,drift_peak=0;
        for(uint16_t target=12000;target<=13500;target+=100) {
            unsigned n=acquire(&r,target,shift,load,taus[j],noise,knee,&peak);
            if(!n) break;
            ++done; total+=n; if(n>max_stage)max_stage=n;
            /* Dwell after every step; target changes reset the state like manual UI. */
            for(unsigned i=0;i<157 && !r.faults;i++) {
                update(&r,target,shift,load,taus[j],noise,knee);
                if(r.voltage-target>peak)peak=r.voltage-target;
            }
            if(r.faults)break;
        }
        if(!r.faults && done==16 && !knee) {
            /* Start separate 13V hold, 300s drift from initial shift to shift-86.
             * The size of the shift is inspired by measured v5 PWM drift,
             * not a calibrated temperature model. */
            r=(Run){0}; r.voltage=plant(-shift,0)-load;
            double p=0;
            if(acquire(&r,13000,shift,load,taus[j],noise,0,&p)) {
                for(unsigned n=1;n<=5106;n++) {
                    update(&r,13000,shift-86.0*n/5106.0,load,taus[j],noise,0);
                    ++drift_n;
                    double err=fabs(r.voltage-13000);
                    if(err>drift_peak)drift_peak=err;
                    if(r.control.settled>=SETTLE_TICKS && err<=45)++hold;
                    if(r.faults)break;
                }
            }
        }
        printf("%u,%u,%u,%d,%u,%u,%u,%.3f,%u,%u,%u,%.3f\n",
            knee,j,noise,shift,done,total,max_stage,peak,r.faults,hold,drift_n,drift_peak);
    }
    return 0;
}
