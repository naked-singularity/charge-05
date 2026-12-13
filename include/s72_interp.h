#ifndef CHARGE05_S72_INTERP_H
#define CHARGE05_S72_INTERP_H
#include "s72_control.h" /* ADC, UI, fault and guarded preload; v5 host reference only */
#ifdef __AVR__
#include <avr/pgmspace.h>
#define MAP_FLASH PROGMEM
#define MAP_BYTE(p) pgm_read_byte(p)
#else
#define MAP_FLASH
#define MAP_BYTE(p) (*(p))
#endif
/* Six unloaded measured knots (10,10.5,11,12,13,14.5 V):
 * 2501,2549,2585,2638,2678,2735 counts at about5080mV VDD.
 * Floor interpolation at every legal 100mV target, stored as byte offsets.
 * Clamp measured voltage outside map; never extrapolate or command the
 * absolute HOLD estimate. Relative map correction rejects common drift. */
static const uint8_t interp_offsets[46] MAP_FLASH={
    0,9,19,28,38,48,55,62,69,76,84,89,
    94,99,105,110,115,121,126,131,137,141,145,149,
    153,157,161,165,169,173,177,180,184,188,192,196,
    199,203,207,211,215,218,222,226,230,234
};
static inline uint8_t interp_offset(uint16_t mv)
{
    if (mv<=10000U) return 0;
    if (mv>=14500U) return 234U;
    return MAP_BYTE(interp_offsets+(uint8_t)((mv-9950U)/100U));
}
typedef struct {
    uint16_t prev_duty,prev_mv;
    uint8_t settled,gain,seed;
} InterpControl;
static inline void interp_reset(InterpControl *s)
{
    *s=(InterpControl){0};
}
/* Fixed 15-loop cadence, 20 when still settling; existing early downward
 * reaction at 10 loops. HOLD has the original 25/45mV hysteresis. */
static inline uint8_t interp_due(const InterpControl *s,uint8_t groups,
    uint16_t target,uint16_t mv,uint16_t early)
{
    if (groups>=CONTROL_SLOW) return 1;
    if (groups<CONTROL_FAST) return 0;
    if (groups==CONTROL_FAST)
        return mv>target && (uint16_t)(mv-target)>100U &&
               voltage_error(mv,early)<=ADAPT_STABLE_MV;
    return s->settled || mv>=target || voltage_error(mv,early)<=ADAPT_STABLE_MV;
}
/* Only the initial, qualified unloaded approach can exceed normal
 * positive step cap. Seed is revoked permanently on load/supply loss,
 * target change, rising VOUT or reaching the conservative map bound. */
static inline uint16_t interp_next(InterpControl *s,uint16_t duty,
    uint16_t target,uint16_t mv,uint16_t early)
{
    if (!target || sample_fault(mv,0)) { interp_reset(s); return 0; }
    uint16_t e=voltage_error(mv,target);
    uint8_t stable=early!=UINT16_MAX && voltage_error(mv,early)<=ADAPT_STABLE_MV;
    if (s->settled>=SETTLE_TICKS && e<=EXIT_MV) return duty;
    if (e<=ENTER_MV) {
        if (!stable) s->settled=0;
        else if (s->settled<SETTLE_TICKS) ++s->settled;
        return duty;
    }
    s->settled=0;
    if (!stable && (early==UINT16_MAX || mv<=target || mv<=early)) return duty;

    uint16_t dd=voltage_error(duty,s->prev_duty);
    uint16_t dv=voltage_error(mv,s->prev_mv);
    /* Learn a local inverse slope from the most recent quiet command pair.
     * No v5 evidence counters or upper-region probe state. A contaminated
     * pair cannot bypass the step and motion bounds. */
    if (stable && s->prev_mv && dd>=2U) {
        if (dv>ADAPT_NOISE_MV && ((duty>s->prev_duty)==(mv>s->prev_mv))) {
            uint16_t g=(dv+dd-1U)/dd;
            s->gain=g<8U?8U:g>64U?64U:(uint8_t)g;
        } else if (dd>=8U && dv<=ADAPT_NOISE_MV) s->gain=8U;
        else if (dv>ADAPT_REVERSE_MV) s->gain=64U;
    }
    uint16_t estimate=interp_offset(target);
    uint16_t bound=2501U+estimate-164U;
    uint16_t step=0;
    if (s->seed) {
        if (mv>=10000U || mv>=target || e<700U || duty>=bound)
            s->seed=0;
        else if (stable && s->prev_mv && duty>s->prev_duty && dd>=16U &&
                 dv<=ADAPT_NOISE_MV && duty+82U<=bound) step=82U;
    }
    if (!step) {
        /* Normal correction is a damped inverse-map difference, refined
         * by the measured local response when one has been identified. */
        uint8_t cap=e<=100U?1U:e<=250U?2U:mv>target?16U:48U;
        if (!stable && cap>4U) cap=4U;
        if (mv<10000U) step=e/32U;
        else step=(voltage_error(estimate,interp_offset(mv))+1U)/2U;
        if (s->gain) {
            uint16_t local=e/(2U*s->gain);
            /* Keep the map in the loop; a steep observed response caps
             * its estimate, a lower gain permits the larger correction. */
            if (s->gain>32U ? local<step : local>step) step=local;
        }
        if (!step) step=1;
        if (step>cap) step=cap;
    }
    s->prev_mv=mv; s->prev_duty=duty;
    if (mv>target) return duty>step?duty-step:0;
    return duty>COUNTS-step?COUNTS:duty+step;
}
#endif
