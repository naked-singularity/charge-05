#include "s72_control.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

/* Matched, deliberately wider synthetic local response. Not a measured plant.
 * Repeated connect/remove with known equilibrium duty, including steep slopes.
 * Report baseline failures rather than silently declaring them safe. */
int main(void)
{
    #ifdef S72_STOP_ONLY_UI
    uint8_t release=3; assert(button_blocked(&release,0)); assert(led_healthy(LED_IDLE));
    #else
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    #endif
    assert(auto_led_mode(0,0,12000,0,0)==LED_IDLE);
    const double gains[]={5.5,16,32,48,64};
    const double taus[]={.05,.10,.20,.50};
    for(unsigned a=0;a<5;a++) for(unsigned j=0;j<4;j++)
    for(unsigned noise=0;noise<=6;noise+=6)
    for(unsigned direction=0;direction<2;direction++) {
        const uint16_t target=12500, base=2700;
        unsigned delta=(unsigned)lround(320/gains[a]);
        Control s={0}; s.settled=SETTLE_TICKS; s.gain=ADAPT_GAIN_DEFAULT;
        uint16_t d=base+(direction?delta:0),early=target;
        double v=target, peak=0, first=0, second=0;
        unsigned groups=0, faults=0, command=0, crossings=0, done=0, age=0;
        int prior_sign=0;
        for(unsigned n=1;n<=2400;n++) {
            unsigned removal=direction^(done>=1);
            double eq=target+((int)d-(int)base-(removal?0:(int)delta))*gains[a];
            v=eq+(v-eq)*exp(-.05875/taus[j]);
            double error=fabs(v-target);
            if(error>peak) peak=error;
            int sign=v>target+45 ? 1 : v<target-45 ? -1 : 0;
            if(sign && prior_sign && sign!=prior_sign) ++crossings;
            if(sign) prior_sign=sign;
            uint16_t mv=(uint16_t)lround(v+(int)(n%3==0?noise:0)-(int)(n%3==1?noise:0));
            ++age;
            if(sample_fault(mv,0)) { ++faults; break; }
            if(control_due(&s,++groups,target,mv,early)) {
                uint16_t next=auto_next(&s,d,target,mv,early);
                if(next!=d) ++command;
                assert(next<=COUNTS);
                /* Preserve the existing no-positive-step rule on unsettled motion. */
                if(early==UINT16_MAX || voltage_error(mv,early)>ADAPT_STABLE_MV)
                    assert(next<=d);
                d=next; groups=0;
                if(command && s.settled>=SETTLE_TICKS && error<=45 && age>4) {
                    if(!done) { first=age*.05875; done=1; age=0; command=0; prior_sign=0; }
                    else { second=age*.05875; done=2; break; }
                }
            }
            early=mv;
        }
        printf("%u,%u,%u,%u,%.6f,%.6f,%.3f,%u,%u,%u\n",a,j,noise,direction,first,second,peak,faults,crossings,done);
    }
    return 0;
}
