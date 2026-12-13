#include "s72_control.h"
#include <assert.h>
#include <stdio.h>

/* Exact trace comparison: compile against frozen v5 and current header.
 * Host only, deterministic and deliberately includes noise, resets,
 * disturbances, saturation and invalid samples; not a plant model. */
static uint32_t rng=0x31415926UL;
static uint32_t random_word(void)
{
    rng^=rng<<13; rng^=rng>>17; rng^=rng<<5;
    return rng;
}
int main(void)
{
    #ifdef S72_STOP_ONLY_UI
    uint8_t release=3; assert(button_blocked(&release,0)); assert(led_healthy(LED_IDLE));
    #else
    Touch t={0}; assert(!touch_update(&t,0,0)); assert(led_on(LED_IDLE,0));
    #endif
    Control s={0};
    uint16_t duty=0,target=12000,early=UINT16_MAX;
    unsigned groups=0;
    for (unsigned i=0;i<100000;i++) {
        uint32_t r=random_word();
        if (i%251U==0) {
            control_reset(&s); groups=0; early=UINT16_MAX;
            target=(uint16_t)(12000U+100U*(r%16U));
            duty=(uint16_t)(r%4097U);
        }
        if (i%997U==0) target=0;
        if (i%997U==8) target=13000;
        uint16_t mv=(uint16_t)(8000U+r%5800U);
        if (i%251U<180U && target) {
            int center=(int)target-(int)((i/251U)%8U)*25;
            mv=(uint16_t)(center+(int)(r%41U)-20);
        }
        if (i%1021U==0) mv=UINT16_MAX;
        if (i%1031U==0) mv=13800U;
        uint8_t due=control_due(&s,++groups,target,mv,early);
        if (due) {
            duty=auto_next(&s,duty,target,mv,early);
            groups=0;
        }
        early=mv;
        /* Only the evidence tagged by valid can affect future commands.
         * At saturation the simplified controller clears inactive evidence. */
#ifdef S72_SHARED_EVIDENCE
        uint8_t flat=s.valid==1U ? s.evidence : 0;
        uint8_t boost=s.valid==2U ? s.evidence : 0;
#else
        uint8_t flat=s.valid==1U ? s.flat : 0;
        uint8_t boost=s.valid==2U ? s.boost : 0;
#endif
        printf("%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
            due,duty,groups,s.prev_duty,s.prev_mv,s.settled,
            s.gain,flat,s.valid,boost);
    }
}
