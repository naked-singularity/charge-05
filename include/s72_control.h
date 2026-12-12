#ifndef CHARGE05_S72_CONTROL_H
#define CHARGE05_S72_CONTROL_H
/* S72 direct gate PWM, isolated Charge-05 Rev.2 bench. NOT charger.
 * PB3/pin6 PWM; PA1/pin11 ADC; PA2/pin12 LED; PA3/pin13 active-high
 * momentary TTP223 with external pulldown (default), or active-low
 * tactile switch with internal pull-up (BENCH_BUTTON=1); PA0 UPDI; PB1/PB0 free.
 * R0 4.7k, Rlim 2.2k, no RV1; 10k series, 10uF gate RC; GATE_PULLDOWN_KOHM=47/15/10 (auto v4).
 * S72 user terminal numbering 1 G, 2 D, 3 S; verify physical pinout.
 * No battery. Rlim is a static limit only; software is not independent OVP.
 */
#include <stdint.h>
#ifndef VREF_MV
#define VREF_MV 5000UL
#endif
#ifndef BENCH_AUTO
#define BENCH_AUTO 0
#endif
#ifndef BENCH_UART
#define BENCH_UART 0
#endif
#ifndef BENCH_BUTTON
#define BENCH_BUTTON 0
#endif
#if BENCH_BUTTON != 0 && BENCH_BUTTON != 1
#error "BENCH_BUTTON must be 0 or 1"
#endif
/* Normalize the electrical level before the existing debounce state machine. */
static inline uint8_t button_pressed(uint8_t pin_high)
{
    return BENCH_BUTTON ? !pin_high : !!pin_high;
}
/* VOUT divider selection must match the physical PA1 wiring. */
#ifndef BENCH_ADC_NEW
#define BENCH_ADC_NEW 0
#endif
#if BENCH_ADC_NEW != 0 && BENCH_ADC_NEW != 1
#error "BENCH_ADC_NEW must be 0 (47k/10k) or 1 (15k/4.7k)"
#endif
#ifndef BENCH_INTREF
#define BENCH_INTREF 0
#endif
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
#if BENCH_INTREF && (!BENCH_ADC_NEW || !BENCH_UART)
#error "INTREF requires new divider and UART telemetry"
#endif
#if INTREF_MV < 2300UL || INTREF_MV > 2700UL || OUT_GAIN_Q14 < 14746UL || OUT_GAIN_Q14 > 18022UL || OUT_OFFSET_MV < -500 || OUT_OFFSET_MV > 500
#error "Calibration outside supported bounds"
#endif
#if ADC_CALIBRATED != 0 && ADC_CALIBRATED != 1
#error "ADC_CALIBRATED must be 0 or 1"
#endif
#define COUNTS 4096U
#define MIN_MV 8000U
#define TRIP_MV 13800U
#define FIRST_MV 12000U
#define LAST_MV 13500U
#define ENTER_MV 25U /* acquisition window */
#define EXIT_MV 45U /* hold hysteresis */
#define SETTLE_TICKS 3U /* consecutive control samples in acquisition window */
#define MANUAL_STEP 41U /* about 1 percentage point */
/* Select the actual gate-to-RET resistor at build time.
 * 47k remains the default for backward compatibility.
 * New thresholds preserve the nominal gate voltages of the v3 stages,
 * rounded down; they are hypotheses, not safety boundaries.
 */
#ifndef GATE_PULLDOWN_KOHM
#define GATE_PULLDOWN_KOHM 47
#endif
#if GATE_PULLDOWN_KOHM != 47 && GATE_PULLDOWN_KOHM != 15 && GATE_PULLDOWN_KOHM != 10
#error "GATE_PULLDOWN_KOHM must match the installed resistor: 47, 15 or 10"
#endif
#define SCALE_GATE(n) ((n)*47UL*(10UL+GATE_PULLDOWN_KOHM)/(57UL*GATE_PULLDOWN_KOHM))
#define FAST_LIMIT ((uint16_t)SCALE_GATE(1146U))
#define APPROACH_LIMIT ((uint16_t)SCALE_GATE(1310U))
#define MID_LIMIT ((uint16_t)SCALE_GATE(1474U))
#define AUTO_TICKS 20U /* >=200ms delay + ADC overhead */
#if VREF_MV < 4500UL || VREF_MV > 5500UL
#error "Measure VDD; expected regulated 5 V"
#endif
#if BENCH_AUTO != 0 && BENCH_AUTO != 1
#error "BENCH_AUTO must be 0 or 1"
#endif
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
#if BENCH_ADC_NEW
    /* 15k/4.7k: K=197/47=4+9/47. Keep the existing 16*1023
       endpoint convention and round only the final result. Splitting K
       avoids uint32 overflow; n*9 <= 810216000 at VREF <= 5500.
       Flooring n*9/47 before the final integer division is exact here. */
    uint32_t n=(uint32_t)sum*vdd;
    return (uint16_t)((n*4UL+n*9UL/47UL+8184UL)/16368UL);
#else
    /* Average without discarding fractional ADC codes; nominal ratio 5.7.
       Reduce 57/163680 to 19/54560 to avoid uint32 overflow.
       sum <= 16*1023; max product < 1.72e9 for allowed VREF. */
    return (uint16_t)(((uint32_t)sum * vdd * 19UL + 27280UL) / 54560UL);
#endif
}
static inline uint16_t measured_mv(uint16_t sum)
{
    return measured_mv_at(sum,VREF_MV);
}
#if BENCH_INTREF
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
    int32_t corrected=(int32_t)(((uint32_t)base*OUT_GAIN_Q14+8192UL)/16384UL)+OUT_OFFSET_MV;
    return corrected<0 ? 0 : (uint16_t)corrected;
}
#endif
static __attribute__((unused)) uint16_t manual_next(uint16_t duty)
{
    if (duty >= COUNTS) return duty;
    return duty > COUNTS - MANUAL_STEP ? COUNTS : duty + MANUAL_STEP;
}
static uint16_t voltage_error(uint16_t target, uint16_t mv)
{
    return mv>target ? mv-target : target-mv;
}
typedef struct { uint8_t settled; } Control;
static __attribute__((unused)) uint16_t auto_next(Control *s, uint16_t duty,
    uint16_t target, uint16_t mv)
{
    if (!target) { s->settled=0; return 0; }
    uint16_t error=voltage_error(target,mv);
    if (s->settled>=SETTLE_TICKS && error<=EXIT_MV) return duty;
    if (error<=ENTER_MV) {
        if (s->settled<SETTLE_TICKS) ++s->settled;
        return duty;
    }
    s->settled=0;
    // Staged approach only when increasing and measured voltage is low.
    // Limits are empirical, not hardware safety limits.
    if (mv<target && error>100U && duty<APPROACH_LIMIT) {
        uint16_t limit=duty<FAST_LIMIT ? FAST_LIMIT : APPROACH_LIMIT;
        uint16_t step=duty<FAST_LIMIT ? 82U : 16U;
        uint16_t room=limit-duty;
        return duty+(room<step ? room : step);
    }
    if (mv<target && error>150U && duty<MID_LIMIT) {
        uint16_t room=MID_LIMIT-duty;
        return duty+(room<8U ? room : 8U);
    }
    uint16_t step=error>250U ? 4U : error>100U ? 2U : 1U;
    if (mv>target) return duty>step ? duty-step : 0;
    return duty>COUNTS-step ? COUNTS : duty+step;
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
       LED_OVERVOLT, LED_LOW, LED_MANUAL };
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
    uint8_t p=phase%100U;
    switch (mode) {
    case LED_IDLE: return phase<8; // 80ms every 2s in auto
    case LED_REGULATING: return phase%20U<10; // 100ms on/off
    case LED_STABLE: return 1;
    case LED_LIMIT: return phase<30 || (phase>=60 && phase<90);
    case LED_OVERVOLT: return p<8 || (p>=16 && p<24);
    case LED_LOW: return p<8 || (p>=16 && p<24) || (p>=32 && p<40);
    default: return p<50; // original active manual
    }
}


#endif
