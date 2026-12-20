#ifndef CHARGE05_S72_CV_FILTER_H
#define CHARGE05_S72_CV_FILTER_H
#include <stdint.h>
/* CV only, after raw fault checks: valid VOUT is nonzero and <16384 mV.
 * Q2 accumulator, alpha=1/4 per fast loop. This is an asynchronous
 * smoother, not phase-locked averaging at the fixture PWM carrier. */
static inline uint16_t cv_filter_step(uint16_t *q,uint16_t mv)
{
    if (!*q) *q=mv<<2;
    else *q=*q-(*q>>2)+mv;
    return *q>>2;
}
#endif
