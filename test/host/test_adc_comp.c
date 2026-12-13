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
    /* Compare against the pre-optimization formulas, not the candidate itself.
       Exhaust all 16,369 ADC sums and 1,001 supported VDD values.
       Calibrated output and fault decisions are checked independently. */
    for (uint16_t sum=0;sum<=16368U;++sum) {
        uint32_t old_vdd=sum && sum<16368U ?
            (INTREF_MV*16368UL+sum/2U)/sum : UINT32_MAX;
        uint16_t expected_vdd=old_vdd<4500UL || old_vdd>5500UL ?
            UINT16_MAX : (uint16_t)old_vdd;
        assert(intref_vdd(sum)==expected_vdd);
        for (uint16_t v=4500;v<=5500;++v) {
            uint16_t base=(uint16_t)(((uint64_t)sum*v*45+90024)/180048);
            assert(measured_mv_at(sum,v)==base);
            int32_t corrected=(int32_t)(((uint64_t)base*OUT_GAIN_Q14+8192)/16384)+OUT_OFFSET_MV;
            uint16_t expected=sum==16368U ? UINT16_MAX :
                (uint16_t)(corrected<0 ? 0 : corrected);
            uint16_t actual=compensated_out(sum,v);
            assert(actual==expected);
            assert(sample_fault(actual,0)==sample_fault(expected,0));
        }
    }
    for (uint32_t sum=16369U;sum<=UINT16_MAX;++sum)
        assert(intref_vdd((uint16_t)sum)==UINT16_MAX);
    for (uint16_t v=4500;v<=5500;v++) {
        uint16_t ref=(INTREF_MV*16368UL+v/2)/v;
        uint16_t estimate=intref_vdd(ref);
        if (estimate==UINT16_MAX) { assert(v==4500 || v==5500); continue; }
        assert(estimate>=v-1 && estimate<=v+1);
        uint16_t raw=(uint16_t)((12000ULL*11*16368+45ULL*v/2)/(45ULL*v));
        uint16_t out=compensated_out(raw,estimate);
        uint16_t base=measured_mv_at(raw,estimate);
        assert(base>=11994 && base<=12006);
        int32_t expected=(int32_t)(((uint64_t)base*OUT_GAIN_Q14+8192)/16384)+OUT_OFFSET_MV;
        assert(out==(uint16_t)(expected<0?0:expected));
    }
#if INTREF_MV == 2498UL && OUT_GAIN_Q14 == 16262UL && OUT_OFFSET_MV == -20
    assert(intref_vdd(8048)==5080);
    assert(intref_vdd(8049)==5080);
    assert(measured_mv_at(9475,5080)==12030);
    assert(measured_mv_at(7888,5080)==10015);
    assert(compensated_out(9475,intref_vdd(8048))==11920);
    assert(compensated_out(7888,intref_vdd(8049))==9920);
    /* Independent third-point raw replay: DMM 11050mV, observed MCU 11065mV. */
    assert(compensated_out(8796,intref_vdd(8048))==11065);
    assert(compensated_out(0,5080)==0);
    /* ADC range across supported VDD, using current gain/offset.
       Verify reachability and monotonic fault transition around the new trip. */
    for (uint16_t supply=4500; supply<=5500; supply+=100) {
        uint16_t raw=0;
        while (raw<16367U && compensated_out(raw,supply)<TRIP_MV) ++raw;
        assert(raw>0 && raw<16367U);
        assert(sample_fault(compensated_out(raw-1U,supply),0)==FAULT_NONE);
        assert(sample_fault(compensated_out(raw,supply),0)==FAULT_OVERVOLT);
        assert(compensated_out(raw,supply)<=TRIP_MV+2U);
    }
    /* Verify signed offset, monotonicity and corrected threshold across all codes. */
    uint16_t prev=0;
    for (uint16_t sum=0;sum<16368;++sum) {
        uint16_t v=compensated_out(sum,5080);
        int32_t expected=(int32_t)(((uint64_t)measured_mv_at(sum,5080)*16262+8192)/16384)-20;
        assert(v==(uint16_t)(expected<0?0:expected));
        assert(v>=prev);
        assert(sample_fault(v,0)==(v>=TRIP_MV?FAULT_OVERVOLT:v<MIN_MV?FAULT_LOW:FAULT_NONE));
        prev=v;
    }
#endif
    assert(sample_fault(compensated_out(16368,5000),0)==FAULT_ADC);
    assert(led_healthy(LED_IDLE));
    uint8_t release=3; assert(button_blocked(&release,0));
}
