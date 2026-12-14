#ifndef CHARGE05_S72_MAP_H
#define CHARGE05_S72_MAP_H
#include "s72_control.h" /* shared ADC, fault, UI; legacy only for reference tests */
#ifdef __AVR__
#include <avr/pgmspace.h>
#define MAP_STORAGE PROGMEM
#define MAP_GET(p) pgm_read_byte(p)
#else
#define MAP_STORAGE
#define MAP_GET(p) (*(p))
#endif
/* Measured unloaded inverse characteristic at VDD~5080mV.
 * Six knots: 10/10.5/11/12/13/14.5V ->2501/2549/2585/2638/2678/2735.
 * Pre-evaluate integer linear interpolation at 100mV intervals. */
static const uint8_t map_offsets[46] MAP_STORAGE={
    0,9,19,28,38,48,55,62,69,76,84,89,
    94,99,105,110,115,121,126,131,137,141,145,149,
    153,157,161,165,169,173,177,180,184,188,192,196,
    199,203,207,211,215,218,222,226,230,234
};
static inline uint8_t map_offset(uint16_t mv)
{
    if (mv<=10000U) return 0;
    if (mv>=14500U) return 234U;
    return MAP_GET(map_offsets+(uint8_t)((mv-9950U)/100U));
}
/* Same inverse characteristic difference in the initial correction and
 * closed-loop feedback; only one lookup pair in linked code. */
static __attribute__((noinline)) int16_t map_delta(uint16_t target,uint16_t mv)
{
    return (int16_t)map_offset(target)-(int16_t)map_offset(mv);
}
/* No estimated gain, accumulated search evidence, secondary regulator or
 * learned temperature model. One idle/initial-wait counter, one HOLD counter.
 * Actual duty is the persistent integral correction to the inverse map. */
typedef struct { uint16_t anchor; uint8_t qual,settled; } MapControl;
static inline void map_reset(MapControl *s) { *s=(MapControl){0}; }
static inline void map_idle(MapControl *s,uint16_t mv,uint16_t vdd,uint16_t raw)
{
    if (mv<8800U || mv>9050U || !start_operating_ok(vdd,raw)) {
        s->qual=0; return;
    }
    if (!s->qual || voltage_error(mv,s->anchor)>24U) {
        s->anchor=mv; s->qual=1;
    } else if (s->qual<100U) ++s->qual;
}
static inline uint8_t map_ready(const MapControl *s,uint16_t target,uint16_t mv)
{
    return s->qual>=100U && target>=mv && (uint16_t)(target-mv)>=700U;
}
/* Seed from the actual target map, NOT the HOLD command. Fixed 200-count
 * margin includes 36 counts for VDD up to5150, 86 observed historical
 * drift and 78 additional reserve. This is a proposed unloaded bench
 * experiment, not a measured hot-start guarantee. */
#define MAP_START_MARGIN 200U
static inline uint16_t map_begin(MapControl *s,uint16_t target)
{
    s->qual=40U;
    return 2501U+map_offset(target)-MAP_START_MARGIN;
}
/* During initial settling, loss of qualification or unexpected proximity
 * to target cancels the assist. No return to map seed within this target. */
static inline uint8_t map_wait(MapControl *s,uint16_t target,uint16_t mv,
                               uint16_t vdd,uint16_t raw)
{
    if (!s->qual) return 0;
    if (!start_operating_ok(vdd,raw) || mv>=target ||
        (uint16_t)(target-mv)<250U) {
        s->qual=0; return 2;
    }
    --s->qual;
    return 1;
}
static inline uint8_t map_due(const MapControl *s,uint8_t groups,
                             uint16_t target,uint16_t mv,uint16_t early)
{
    if (groups>=CONTROL_SLOW) return 1;
    if (groups<CONTROL_FAST) return 0;
    if (groups==CONTROL_FAST)
        return mv>target && (uint16_t)(mv-target)>100U;
    return s->settled || mv>=target || voltage_error(mv,early)<=ADAPT_STABLE_MV;
}
/* For a small setpoint change from qualified unloaded HOLD, reuse the
 * actual PWM offset instead of restarting feedback from the old duty.
 * No new state. All other changes use the original bounded correction. */
static inline uint16_t map_retarget(const MapControl *s,uint16_t duty,
    uint16_t old,uint16_t target,uint16_t mv,uint16_t early)
{
    if (s->settled<SETTLE_TICKS || old<FIRST_MV || target<FIRST_MV ||
        voltage_error(old,target)!=100U || voltage_error(mv,old)>ENTER_MV ||
        voltage_error(mv,early)>ADAPT_STABLE_MV) return duty;
    int16_t next=(int16_t)duty+map_delta(target,old);
    return next<0?0:next>(int16_t)COUNTS?COUNTS:(uint16_t)next;
}
/* One damped relative inverse-map correction. A common PWM shift from
 * temperature/load is naturally retained in actual duty; no temperature
 * prediction or automatic rewriting of the map. Outside its lower domain,
 * use bounded voltage-error correction, not fictitious inverse values.
 * A global conservative error-derived cap limits model mismatch. */
static inline uint16_t map_next(MapControl *s,uint16_t duty,uint16_t target,
                                uint16_t mv,uint16_t early)
{
    if (!target || sample_fault(mv,0)) { map_reset(s); return 0; }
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
    uint16_t step=e>>5;
    if (mv>=10000U) {
        int16_t delta=map_delta(target,mv);
        uint16_t model=((uint16_t)(delta<0?-delta:delta)+1U)>>1;
        if (step>model) step=model;
    }
    if (!step) step=1;
    uint8_t cap=mv>target?16U:48U;
    if (!stable) cap=4U;
    if (step>cap) step=cap;
    if (mv>target) return duty>step?duty-step:0;
    return duty>COUNTS-step?COUNTS:duty+step;
}
#endif
