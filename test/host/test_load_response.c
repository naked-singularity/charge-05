#include "s72_control.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

/* Synthetic local model, NOT measured scope data. Equilibrium duty shift
 * and sampled sag/rise approximate 12V/13V bench observations. Test
 * both slower and faster plants with noise and arbitrary scheduler phase. */
static double response(unsigned target, unsigned d0, unsigned delta,
    double gain, double tau, unsigned phase, unsigned noise, int remove,
    double *extreme, unsigned *commands)
{
    Control s={0};
    s.settled=SETTLE_TICKS; s.gain=ADAPT_GAIN_DEFAULT;
    uint16_t d=d0+(remove?delta:0U), early=(uint16_t)target;
    double v=target;
    unsigned groups=phase, n;
    *extreme=0; *commands=0;
    for(n=1;n<=1200;n++) {
        double eq=target+((int)d-(int)d0-(remove?0:(int)delta))*gain;
        v=eq+(v-eq)*exp(-.05875/tau);
        double e=fabs(v-target);
        if(e>*extreme) *extreme=e;
        uint16_t mv=(uint16_t)lround(v+(int)(n%3==0?noise:0)-(int)(n%3==1?noise:0));
        assert(!sample_fault(mv,0));
        if (control_due(&s,++groups,target,mv,early)) {
            uint16_t next=auto_next(&s,d,target,mv,early);
            if(next!=d) ++*commands;
            d=next;
            groups=0;
            if(s.settled>=SETTLE_TICKS && *commands && n>4 && fabs(v-target)<=45) return n*.05875;
        }
        early=mv;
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
    for(unsigned a=0;a<3;a++) for(unsigned j=0;j<4;j++)
    for(unsigned phase=0;phase<3;phase++) for(unsigned noise=0;noise<=6;noise+=6)
    for(int remove=0;remove<2;remove++) {
        unsigned target=a==2?13000:12000, d0=a==2?2744:2677;
        unsigned delta=a==0?16:a==1?24:68;
        double gain=a==2?5.5:16.0;
        double peak; unsigned commands;
        double time=response(target,d0,delta,gain,taus[j],phase,noise,remove,&peak,&commands);
        printf("%u,%u,%u,%u,%d,%.6f,%.3f,%u\n",a,j,phase,noise,remove,time,peak,commands);
        fflush(stdout);
        if (!(time>0 && peak<450)) fprintf(stderr,"load failure scenario=%u tau=%u phase=%u noise=%u remove=%d time=%.3f peak=%.3f\n",a,j,phase,noise,remove,time,peak);
        assert(time>0 && peak<450);
    }
    return 0;
}
