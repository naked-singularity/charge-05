#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include "s72_current_timing.h"

int main(void) {
    /* Work in timer ticks and microseconds. Regression for the original
     * /256000 typo which produced 7.8 us rather than 78.1 us. */
    assert(MEAN_SAMPLES==128U);
    assert(MEAN_STEP==(F_CPU==20000000UL?781U:625U));
    const double slot_us=MEAN_STEP*2000000.0/F_CPU;
    assert(slot_us>=78.0 && slot_us<=78.2);
    assert(slot_us*MEAN_SAMPLES>=9990.0 && slot_us*MEAN_SAMPLES<=10000.0);
    assert(slot_us>13.0*64*1000000.0/F_CPU);
    /* Successive short deadlines wrap without needing an absolute 32-bit timer. */
    uint16_t start=65000;
    for(unsigned i=0;i<MEAN_SAMPLES;i++) {
        uint16_t next=(uint16_t)(start+MEAN_STEP);
        assert((uint16_t)(next-start)==MEAN_STEP);
        start=next;
    }
    puts("S72 current sample timing PASS");
}
