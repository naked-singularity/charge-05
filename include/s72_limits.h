#ifndef CHARGE05_S72_LIMITS_H
#define CHARGE05_S72_LIMITS_H
#include <stdint.h>
/* HOST PROTOTYPE ONLY. No production calibration/working thresholds.
 * ACS712 bench fit: Z=2048, G=83.75 sum counts/A.
 * I[A]=(raw-Z)/G; P[W]=(raw-Z)*V_mV/(1000*G).
 * At nominal 10A and 105W: 837.5 counts and 8793750 count*mV.
 * No division, mA conversion, temperature model, or separate PWM integrator.
 * Use freshly acquired synchronized samples; independent hardware safety
 * and actual calibration must precede activation. PWM0 is not disconnect. */
typedef struct {
    uint16_t zero, i_low, i_high, reverse_max;
    uint32_t p_low, p_high;
} LimitConfig;
enum { LIMIT_CV, LIMIT_BAND, LIMIT_CC, LIMIT_CP, LIMIT_INVALID, LIMIT_REVERSE };
static inline uint8_t limit_region(const LimitConfig *c,uint16_t raw,uint16_t mv)
{
    if (!raw || raw>=4092U || !mv || mv==UINT16_MAX) return LIMIT_INVALID;
    if (raw<c->zero)
        return c->zero-raw>c->reverse_max ? LIMIT_REVERSE : LIMIT_CV;
    uint16_t i=raw-c->zero;
    uint32_t p=(uint32_t)i*mv;
    if (i>c->i_high) return LIMIT_CC;
    if (p>c->p_high) return LIMIT_CP;
    if (i>=c->i_low || p>=c->p_low) return LIMIT_BAND;
    return LIMIT_CV;
}
/* One actuator decision. Reuse the voltage regulator's candidate; the
 * constraint can only reduce it. Prototype constant step at a settled
 * control decision; no claim this meets a hard instantaneous limit. */
static inline uint16_t limit_pwm(uint8_t region,uint16_t actual,uint16_t cv)
{
    if (region==LIMIT_INVALID || region==LIMIT_REVERSE) return 0;
    if (region==LIMIT_CV) return cv;
    uint16_t ceiling=actual;
    if (region==LIMIT_CC || region==LIMIT_CP)
        ceiling=actual>4U ? actual-4U : 0;
    return cv<ceiling ? cv : ceiling;
}
#endif
