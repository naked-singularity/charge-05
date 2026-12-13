#ifndef CHARGE05_S72_CONTROL_H
#define CHARGE05_S72_CONTROL_H
/* S72 direct gate PWM, isolated Charge-05 Rev.2 bench. NOT charger.
 * PB1/pin8 PWM, PB3/pin6 inverted RX; PA1/pin11 ADC; PA2/pin12 LED; PA3/pin13 active-low
 * tactile switch with internal pull-up; PA0/pin10 UPDI; PB0/pin9 ACS712, PB1/pin8 free.
 * R0 10k, Rlim 470R (upper-range trial), no RV1; 10k series, 10k pull-down, 10uF gate RC.
 * S72 user terminal numbering 1 G, 2 D, 3 S; verify physical pinout.
 * No battery. Rlim is a static limit only; software is not independent OVP.
 */
#include <stdint.h>
/* Fixed bench: tactile switch to RET, divider 6.8k/2.2k,
 * gate RC 10k/10k/10uF. Calibration remains configurable. */
static inline uint8_t button_pressed(uint8_t pin_high)
{
    return !pin_high;
}
#ifndef INTREF_MV
#define INTREF_MV 2500UL
#endif
#ifndef OUT_GAIN_Q14
#define OUT_GAIN_Q14 16384UL
#endif
#ifndef OUT_OFFSET_MV
#define OUT_OFFSET_MV 0
#endif
#ifndef ADC_CALIBRATED
#define ADC_CALIBRATED 0
#endif
#if INTREF_MV < 2300UL || INTREF_MV > 2700UL || OUT_GAIN_Q14 < 14746UL || OUT_GAIN_Q14 > 18022UL || OUT_OFFSET_MV < -500 || OUT_OFFSET_MV > 500
#error "Calibration outside supported bounds"
#endif
#if ADC_CALIBRATED != 0 && ADC_CALIBRATED != 1
#error "ADC_CALIBRATED must be 0 or 1"
#endif
#define COUNTS 4096U
#define MIN_MV 8000U
/* Default extended bench range. Override only for matched historical host tests. */
#ifndef TRIP_MV
#define TRIP_MV 14800U
#endif
#define FIRST_MV 12000U
#ifndef LAST_MV
#define LAST_MV 14500U
#endif
#if LAST_MV < FIRST_MV || (LAST_MV-FIRST_MV)%100U || TRIP_MV < LAST_MV+300U
#error "Invalid bench voltage limits"
#endif
#define ENTER_MV 25U /* acquisition window */
#define EXIT_MV 45U /* hold hysteresis */
#define SETTLE_TICKS 4U /* 45 fast loops from first to fourth qualified sample, v2: 40 */
/* Cadence in groups of five fast loops; four groups is the hard maximum. */
#define CONTROL_GROUP_LOOPS 5U
#define CONTROL_FAST 2U
#define CONTROL_NORMAL 3U
#define CONTROL_SLOW 4U
#define ADAPT_DEAD_MV 10000U
#define ADAPT_STEEP_END_MV 11700U
#define ADAPT_STABLE_MV 30U
#define ADAPT_NOISE_MV 24U
#define ADAPT_GAIN_MIN 12U
#define ADAPT_GAIN_DEFAULT 16U
#define ADAPT_GAIN_MAX 64U
#define ADAPT_MAX_STEP 82U
#define ADAPT_REVERSE_MV 40U /* isolated smaller reverse changes are ambiguous */
#define ADAPT_UPPER_MV 13000U
#define ADAPT_UPPER_WINDOW 8U /* accumulated quiet positive counts */
#define ADAPT_UPPER_BOOST 3U /* 1, 2, 4, 8 counts */
enum { FAULT_NONE, FAULT_OVERVOLT, FAULT_LOW, FAULT_ADC };
/* Low voltage is allowed only during the existing startup grace. */
static uint8_t sample_fault(uint16_t mv, uint8_t startup)
{
    if (mv == UINT16_MAX) return FAULT_ADC;
    if (mv >= TRIP_MV) return FAULT_OVERVOLT;
    if (!startup && mv < MIN_MV) return FAULT_LOW;
    return FAULT_NONE;
}
static inline uint16_t measured_mv_at(uint16_t sum, uint16_t vdd)
{
    /* Exact same rounded ratio, one division instead of two.
       Valid ADC domain sum<=16368, vdd<=5500: numerator<=4051170024
       (fits uint32_t). Exhaustive host regression preserves every code. */
    uint32_t n=(uint32_t)sum*vdd;
    return (uint16_t)((n*45UL+90024UL)/180048UL);
}
/* Sixteen 10-bit conversions, endpoint convention 1023. */
static inline uint16_t intref_vdd(uint16_t sum)
{
    if (!sum || sum>=16368U) return UINT16_MAX;
    uint32_t mv=(INTREF_MV*16368UL+sum/2U)/sum;
    return mv<4500UL || mv>5500UL ? UINT16_MAX : (uint16_t)mv;
}
static inline uint16_t compensated_out(uint16_t sum, uint16_t vdd)
{
    if (sum>=16368U || vdd<4500U || vdd>5500U) return UINT16_MAX;
    uint16_t base=measured_mv_at(sum,vdd);
    /* Scaled ADC domain fits uint16_t, including the permitted offset. */
    uint16_t scaled=(uint16_t)(((uint32_t)base*OUT_GAIN_Q14+8192UL)/16384UL);
#if OUT_OFFSET_MV < 0
    return scaled<(uint16_t)(-OUT_OFFSET_MV) ? 0 : scaled-(uint16_t)(-OUT_OFFSET_MV);
#else
    return scaled+(uint16_t)OUT_OFFSET_MV;
#endif
}
static __attribute__((noinline)) uint16_t voltage_error(uint16_t target, uint16_t mv)
{
    return mv>target ? mv-target : target-mv;
}
/* Simplified FB (Adaptive v5 behavior). RAM-only local response, not a plant identification or
 * independent protection. All inputs are calibrated VOUT, not GATE/ADJ. */
#define S72_SHARED_EVIDENCE 1 /* host regression adapter; no runtime cost */
/* valid=1: evidence counts quiet positive pairs; valid=2: evidence
 * is the upper probe exponent. valid=0: inactive. These modes never
 * coexist; the next valid observation overwrites inactive evidence. */
typedef struct {
    uint16_t prev_duty, prev_mv;
    uint8_t settled, gain, evidence, valid;
} Control;

static __attribute__((noinline,unused)) void control_reset(Control *s)
{
    *s=(Control){0};
}

/* Check at 10/15/20 loops using adjacent five-loop samples.
 * No HOLD acquisition at 10 loops. Early action requires earned
 * evidence plus small current movement relative to its anchor. */
static inline uint8_t control_due(const Control *s,uint8_t groups,
    uint16_t target,uint16_t mv,uint16_t early)
{
    if (groups>=CONTROL_SLOW) return 1;
    if (groups<CONTROL_FAST) return 0;
    uint16_t motion=voltage_error(mv,early);
    /* A disturbance outside HOLD can earn an earlier decision. Do not
       shorten HOLD acquisition, or issue rising steps into unsettled VOUT. */
    if (groups==CONTROL_NORMAL)
        return s->settled || mv>=target ||
            ((mv<ADAPT_DEAD_MV || mv>=ADAPT_STEEP_END_MV) && motion<=12U);
    if (s->settled || mv>=target)
        return target && motion<=ADAPT_STABLE_MV && voltage_error(mv,target)>100U;
    uint16_t error=target-mv;
    if (error<=ENTER_MV || !s->valid || motion>ADAPT_NOISE_MV ||
        voltage_error(mv,s->prev_mv)>ADAPT_NOISE_MV) return 0;
    return (s->valid==1U && mv<ADAPT_DEAD_MV && error>=1600U && s->evidence>=2U &&
            s->gain<=ADAPT_GAIN_DEFAULT) ||
           (s->valid==2U && target>=ADAPT_UPPER_MV && error<=250U && s->evidence);
}

static __attribute__((unused)) uint16_t auto_next(Control *s, uint16_t duty,
    uint16_t target, uint16_t mv, uint16_t early_mv)
{
    if (!target || sample_fault(mv,0)) { control_reset(s); return 0; }
    uint8_t stable=early_mv!=UINT16_MAX &&
        voltage_error(mv,early_mv)<=ADAPT_STABLE_MV;
    uint16_t error=voltage_error(target,mv);
    if (!s->gain) s->gain=ADAPT_GAIN_DEFAULT;
    /* Acquired HOLD has no usable command pair. Clear evidence as in v3. */
    if (s->settled>=SETTLE_TICKS && error<=EXIT_MV) {
        s->evidence=s->valid=0;
        return duty;
    }

    /* Upper-region low response must be demonstrated cumulatively, not
       inferred from a high PWM or a small error. Reuse the mutually
       exclusive evidence byte, tagged by valid=1 or valid=2. */
    uint8_t upper=stable && target>=ADAPT_UPPER_MV && mv<target &&
        error>ENTER_MV && error<=250U && duty<COUNTS;
    uint16_t dv=voltage_error(mv,s->prev_mv);
    if (upper) {
        if (s->valid!=2U || duty<s->prev_duty ||
            dv>ADAPT_NOISE_MV) {
            s->evidence=0;
            s->valid=0;
        } else if ((uint16_t)(duty-s->prev_duty)>=ADAPT_UPPER_WINDOW) {
            if (s->evidence<ADAPT_UPPER_BOOST) ++s->evidence;
            s->valid=0;
        }
    } else {
        /* One unchanged-duty interval, quiet at both ends. A load change
           may still contaminate the pair: keep all command bounds. */
        if (stable && s->valid==1U && duty && duty<COUNTS) {
            uint16_t dd=voltage_error(duty,s->prev_duty);
            if (dd>=16U && duty>s->prev_duty && dv<=ADAPT_NOISE_MV) {
                if (s->evidence<3U) ++s->evidence;
            } else {
                s->evidence=0;
                if (dd>=8U && dv>ADAPT_NOISE_MV) {
                    if ((duty>s->prev_duty)==(mv>s->prev_mv)) {
                        uint16_t estimate=(dv+dd-1U)/dd;
                        if (estimate>ADAPT_GAIN_MAX) estimate=ADAPT_GAIN_MAX;
                        if (estimate<ADAPT_GAIN_MIN) estimate=ADAPT_GAIN_MIN;
                        /* Increase immediately; reduce at most 1 per qualified pair. */
                        if (estimate>s->gain) s->gain=(uint8_t)estimate;
                        else if (s->gain>estimate) --s->gain;
                    } else if (dv>ADAPT_REVERSE_MV && s->gain<32U) s->gain=32U;
                }
            }
        } else s->evidence=0;
        s->valid=0;
    }
    /* Three fresh quiet low-response pairs allow recovery after a false
       high gain; still only far from target, with the existing 82 cap. */
    if (mv<target && error>=1600U && s->evidence>=3U && s->gain>ADAPT_GAIN_DEFAULT)
        s->gain=ADAPT_GAIN_DEFAULT;

    /* Retain the existing HOLD hysteresis; acquisition also requires quiet VOUT. */
    if (error<=ENTER_MV) {
        if (!stable) s->settled=0;
        else if (s->settled<SETTLE_TICKS) ++s->settled;
        return duty;
    }
    s->settled=0;
    /* Never stack rising commands into an observed unsettled response.
       If over target and still rising, allow a small downward correction. */
    if (!stable && (early_mv==UINT16_MAX || mv<target || mv<=early_mv)) return duty;

    uint8_t gain=s->gain;
    uint8_t cap=error<=100U ? 1U : error<=250U ? 2U :
                 mv>target ? 16U : 48U;
    /* Fast search is earned by two quiet low-response positive steps,
       only far from target and without evidence of a steep local slope. */
    if (mv<target && error>=1600U && s->evidence>=2U && gain<=ADAPT_GAIN_DEFAULT) {
        gain=ADAPT_GAIN_MIN;
        cap=ADAPT_MAX_STEP;
    }
    if (!stable && cap>4U) cap=4U;
    uint16_t step=error/(2U*gain);
    if (!step) step=1;
    if (step>cap) step=cap;
    if (upper) {
        uint8_t probe=(uint8_t)(1U<<s->evidence);
        /* Acquisition gap: keep earned low-response acceleration, but cap
           at four counts near target. Already-HOLD remains unchanged. */
        if (error<=EXIT_MV && probe>4U) probe=4U;
        if (step<probe) step=probe;
    }
    uint16_t next;
    if (mv>target) next=duty>step ? duty-step : 0;
    else next=duty>COUNTS-step ? COUNTS : duty+step;
    if (stable && next!=COUNTS && next!=0) {
        if (!upper || s->valid!=2U) {
            s->prev_duty=duty;
            s->prev_mv=mv;
            s->valid=upper ? 2U : 1U;
        }
    } else { s->valid=s->evidence=0; }
    return next;
}

/* Button debounce and LED policy are pure functions for host testing. */
typedef struct {
    uint8_t stable, debounce, armed, held, long_sent;
} Touch;
static uint8_t touch_update(Touch *t, uint8_t raw, uint8_t ready)
{
    // During startup, any high sample disarms until a debounced release.
    if (!ready && raw) {
        t->stable=1; t->armed=0; t->debounce=0;
        t->held=0; t->long_sent=0;
        return 0;
    }
    if (raw!=t->stable) {
        if (++t->debounce<3) return 0;
        t->debounce=0;
        t->stable=raw;
        if (raw) { t->held=0; t->long_sent=0; }
        else {
            uint8_t event=ready && t->armed && !t->long_sent;
            t->armed=1; // only a debounced release re-arms
            return event;
        }
    } else t->debounce=0;
    if (!ready || !t->stable || !t->armed || t->long_sent) return 0;
    if (++t->held>=90) { t->long_sent=1; return 2; }
    return 0;
}

enum { LED_IDLE, LED_REGULATING, LED_STABLE, LED_LIMIT,
       LED_OVERVOLT, LED_LOW };
static __attribute__((unused)) uint8_t auto_led_mode(uint8_t fault,
    uint16_t target, uint16_t mv, uint16_t duty, uint8_t settled)
{
    if (fault) return fault==FAULT_OVERVOLT ? LED_OVERVOLT : LED_LOW;
    if (!target) return LED_IDLE;
    uint16_t error=voltage_error(target,mv);
    if (settled>=SETTLE_TICKS) return LED_STABLE; // control state, not a noisy instantaneous sample
    if (error>ENTER_MV && ((duty==0 && mv>target) || (duty==COUNTS && mv<target)))
        return LED_LIMIT;
    return LED_REGULATING;
}
static uint8_t led_on(uint8_t mode, uint8_t phase)
{
    uint8_t p=phase>=100U ? phase-100U : phase; /* phase is 0..199 */
    switch (mode) {
    case LED_IDLE: return phase<8; // 80ms every 2s in auto
    case LED_REGULATING:
        while (p>=20U) p-=20U;
        return p<10U; // same 20-loop pattern
    case LED_STABLE: return 1;
    case LED_LIMIT: return phase<30 || (phase>=60 && phase<90);
    case LED_OVERVOLT: return p<8 || (p>=16 && p<24);
    case LED_LOW: return p<8 || (p>=16 && p<24) || (p>=32 && p<40);
    default: return p<50; // retained fallback; not reached by Auto v4
    }
}


#endif
