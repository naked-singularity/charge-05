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
#define FIRST_MV 10000U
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
/* Exact unsigned 32/16 division, specialized for d<32768 and a 16-bit
 * quotient. Saturation only matters for invalid INTREF samples.
 * Remainder is always <d, hence shifting it by one cannot overflow. */
static __attribute__((noinline)) uint16_t adc_div(uint32_t n,uint16_t d)
{
    uint16_t rem=(uint16_t)(n>>16), q=(uint16_t)n;
    if (rem>=d) return UINT16_MAX;
    for (uint8_t i=16;i;--i) {
        rem=(uint16_t)((rem<<1)|(q>>15));
        q=(uint16_t)(q<<1);
        if (rem>=d) { rem-=d; q|=1U; }
    }
    return q;
}
static inline uint16_t measured_mv_at(uint16_t sum, uint16_t vdd)
{
    /* (45*n+90024)/180048 = (15*n+30008)/60016 exactly.
       floor(floor((15*n+30008)/16)/3751) preserves rounding.
       Valid domain n<=90024000; numerator<=1350390008. */
    uint32_t n=(uint32_t)sum*vdd;
    return adc_div((n*15UL+30008UL)>>4,3751U);
}
/* Sixteen 10-bit conversions, endpoint convention 1023. */
static inline uint16_t intref_vdd(uint16_t sum)
{
    if (!sum || sum>=16368U) return UINT16_MAX;
    uint16_t mv=adc_div(INTREF_MV*16368UL+sum/2U,sum);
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
/* Experimental unloaded startup assist, current 14.9k/220k/470R bench only.
 * Not a validated hot/load dead-zone bound and not a minimum PWM.
 * ACS raw window uses the existing bench zero=2048, ~0.30A either way.
 * Qualify actual passive output for >=100 fast loops before ONE preload. */
#define START_PWM_MAX 2000U
#define START_QUIET_LOOPS 100U
#define START_WAIT_LOOPS 40U
typedef struct { uint16_t anchor, ceiling; uint8_t quiet, wait; } StartAssist;
/* Six measured unloaded HOLD knots, normalized to VDD=5080mV.
 * Target is the admitted absolute decivolt command (100..145).
 * Store offsets, not uint16_t voltage/PWM pairs. */
#ifdef __AVR__
#include <avr/pgmspace.h>
#define MAP_STORAGE PROGMEM
#define MAP_READ(p) pgm_read_byte(p)
#else
#define MAP_STORAGE
#define MAP_READ(p) (*(p))
#endif
/* Pre-evaluated piecewise linear interpolant: all legal targets are
 * spaced 100mV, so runtime multiply/divide is unnecessary. The test
 * independently reconstructs every entry from the six original knots. */
static const uint8_t map_offsets[46] MAP_STORAGE={
    0,9,19,28,38,48,55,62,69,76,84,89,
    94,99,105,110,115,121,126,131,137,141,145,149,
    153,157,161,165,169,173,177,180,184,188,192,196,
    199,203,207,211,215,218,222,226,230,234
};
static inline uint16_t map_pwm_code(uint8_t code)
{
    /* Caller uses only validated absolute target commands 100..145. */
    return 2501U+MAP_READ(map_offsets+(uint8_t)(code-100U));
}
/* 128-count margin at measured5080mV plus 36 counts for worst admitted
 * 5150mV. (p-164)*5150 <= (p-128)*5080 for every measured p<=2735.
 * No runtime division for supply normalization of this approach bound. */
#define MAP_MARGIN 164U
static inline uint16_t map_ceiling(uint8_t code)
{
    return map_pwm_code(code)-MAP_MARGIN;
}
static inline uint8_t start_unloaded(uint16_t raw)
{
    return raw>=2023U && raw<=2073U;
}
static inline uint8_t start_supply_ok(uint16_t vdd)
{
    return vdd>=5000U && vdd<=5150U;
}
/* Share the qualification predicate rather than inline it at every site. */
static __attribute__((noinline)) uint8_t start_operating_ok(uint16_t vdd,uint16_t raw)
{
    return start_supply_ok(vdd) && start_unloaded(raw);
}
static __attribute__((noinline,unused)) void start_idle(StartAssist *s,uint16_t mv,uint16_t vdd,uint16_t raw)
{
    if (mv<8800U || mv>9050U || !start_operating_ok(vdd,raw)) {
        s->quiet=0; return;
    }
    if (!s->quiet || voltage_error(mv,s->anchor)>24U) {
        s->anchor=mv; s->quiet=1;
    } else if (s->quiet<START_QUIET_LOOPS) ++s->quiet;
}
/* Caller must have just run start_idle on this same sample. Its quiet
 * counter already proves voltage, anchor, VDD and ACS qualifications. */
static inline uint8_t start_ready(const StartAssist *s,uint16_t target,uint16_t mv)
{
    return s->quiet>=START_QUIET_LOOPS && target>=mv &&
           (uint16_t)(target-mv)>=700U;
}
static inline uint16_t start_begin(StartAssist *s,uint16_t vdd,uint8_t code)
{
    /* Never exceed 2000 counts, even at lower supply. At higher VDD keep
       commanded gate average <=2000*5.08V/4096 (before divider). */
    uint16_t duty=adc_div((uint32_t)START_PWM_MAX*5080UL,vdd);
    s->quiet=0; s->wait=START_WAIT_LOOPS;
    s->ceiling=map_ceiling(code);
    return duty>START_PWM_MAX ? START_PWM_MAX : duty;
}
/* 0 normal, 1 hold the preload, 2 abort assist to real zero and use v5.
 * All independent ADC/fault/STOP/lease checks run before this helper. */
static __attribute__((noinline,unused)) uint8_t start_wait(StartAssist *s,uint16_t target,uint16_t mv,
                                 uint16_t vdd,uint16_t raw,uint16_t duty)
{
    if (!s->wait && !s->ceiling) return 0;
    uint8_t ok=start_operating_ok(vdd,raw);
    if (!ok || duty>=s->ceiling || mv>=ADAPT_DEAD_MV) s->ceiling=0;
    if (!s->wait) return 0;
    if (!target || target<mv || (uint16_t)(target-mv)<250U ||
        voltage_error(mv,s->anchor)>100U || !ok) {
        s->ceiling=0; s->wait=0; return 2;
    }
    --s->wait;
    return 1;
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

static __attribute__((unused)) uint16_t auto_next_mapped(Control *s, uint16_t duty,
    uint16_t target, uint16_t mv, uint16_t early_mv,uint16_t ceiling)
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
    if (mv<target && s->evidence>=2U && gain<=ADAPT_GAIN_DEFAULT) {
        if (error>=1600U) { gain=ADAPT_GAIN_MIN; cap=ADAPT_MAX_STEP; }
        else if (ceiling>duty && stable && mv<ADAPT_DEAD_MV && error>=700U) {
            /* Interpolated lower-side bound, same max step as v5.
               Zero local gain selects the bounded probe, not a division. */
            uint16_t room=ceiling-duty;
            cap=room<ADAPT_MAX_STEP?(uint8_t)room:ADAPT_MAX_STEP;
            gain=0;
        }
    }
    if (!stable && cap>4U) cap=4U;
    uint16_t step=gain?error/(2U*gain):cap;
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

/* Frozen v5 entry point for the existing regression suite. */
static inline uint16_t auto_next(Control *s,uint16_t duty,uint16_t target,
                                 uint16_t mv,uint16_t early_mv)
{
    return auto_next_mapped(s,duty,target,mv,early_mv,0);
}

/* Stop-only button: accept the first asserted sample, block ARM until
 * three consecutive released samples. Bounce can only prolong inhibition. */
#define S72_STOP_ONLY_UI 1
static inline uint8_t button_blocked(uint8_t *release, uint8_t pressed)
{
    if (pressed) *release=3;
    else if (*release) --*release;
    return *release!=0;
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
/* Telemetry mode remains independent of physical LED patterns. */
static inline uint8_t led_healthy(uint8_t mode)
{
    return mode<LED_LIMIT;
}

#endif
