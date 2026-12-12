#include <assert.h>
#include "s72_control.h"
int main(void)
{
    assert(intref_vdd(0)==UINT16_MAX);
    assert(intref_vdd(65535)==UINT16_MAX);
    assert(intref_vdd(16368)==UINT16_MAX);
    assert(intref_vdd(1)==UINT16_MAX);
    assert(compensated_out(16368,5000)==UINT16_MAX);
    assert(compensated_out(9000,UINT16_MAX)==UINT16_MAX);
    for (uint16_t v=4500;v<=5500;v++) {
        uint16_t ref=(INTREF_MV*16368UL+v/2)/v;
        uint16_t estimate=intref_vdd(ref);
        if (estimate==UINT16_MAX) { assert(v==4500 || v==5500); continue; }
        assert(estimate>=v-1 && estimate<=v+1);
        uint16_t raw=(uint16_t)((12000ULL*47*16368+197ULL*v/2)/(197ULL*v));
        uint16_t out=compensated_out(raw,estimate);
        assert(out>=11994 && out<=12006);
    }
    assert(sample_fault(compensated_out(16368,5000),0)==FAULT_ADC);
    assert(led_on(LED_IDLE,0));
    Touch t={0}; assert(!touch_update(&t,0,0));
}
