#include "s72_map.h"
#include "s72_cv_filter.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    const uint16_t target=12000U, initial_duty=2800U;
    uint16_t q=0;
    assert(cv_filter_step(&q,target)==target);
    MapControl raw={.settled=SETTLE_TICKS}, cv=raw;
    uint16_t duty_raw=initial_duty, duty_cv=initial_duty;
    uint16_t early_raw=target, early_cv=target;
    uint8_t groups_raw=0, groups_cv=0;
    unsigned changes_raw=0, changes_cv=0;
    for (unsigned i=0;i<1200U;++i) {
        uint16_t sample=i%2U?11860U:12140U;
        uint16_t smooth=cv_filter_step(&q,sample);
        assert(voltage_error(smooth,target)<=EXIT_MV);
        if ((i+1U)%CONTROL_GROUP_LOOPS) continue;
        if (map_due(&raw,++groups_raw,target,sample,early_raw)) {
            uint16_t next=map_feedback(&raw,duty_raw,target,sample,early_raw);
            changes_raw+=next!=duty_raw;
            duty_raw=next; groups_raw=0;
        }
        if (map_due(&cv,++groups_cv,target,smooth,early_cv)) {
            uint16_t next=map_feedback(&cv,duty_cv,target,smooth,early_cv);
            changes_cv+=next!=duty_cv;
            duty_cv=next; groups_cv=0;
        }
        early_raw=sample; early_cv=smooth;
    }
    assert(changes_raw>0 && changes_cv==0 && duty_cv==initial_duty);

    /* Sustained offsets are not hidden. Seed again at a new target. */
    assert(cv_filter_step(&q,11500U)<target-EXIT_MV);
    for (unsigned i=0;i<100U;++i) cv_filter_step(&q,11500U);
    assert((q>>2)==11500U);
    q=0;
    assert(cv_filter_step(&q,TRIP_MV-1U)==TRIP_MV-1U);
    for (unsigned i=0;i<100U;++i) cv_filter_step(&q,MIN_MV);
    assert((q>>2)==MIN_MV);
    assert(sample_fault(TRIP_MV,0)==FAULT_OVERVOLT);
    assert(sample_fault(UINT16_MAX,0)==FAULT_ADC);
    printf("CV disturbance replay (synthetic): %u raw duty changes, %u filtered\n",changes_raw,changes_cv);
    return 0;
}
