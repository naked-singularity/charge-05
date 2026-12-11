/* S72 direct gate PWM, isolated Charge-05 Rev.2 bench. NOT charger.
 * PB3/pin6 PWM; PA1/pin11 ADC; PA2/pin12 LED; PA3/pin13 active-high
 * momentary TTP223 with external pulldown; PA0 UPDI; PB1/PB0 free.
 * R0 4.7k, Rlim 2.2k, no RV1; 10k/47k/22uF gate RC.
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
#define COUNTS 4096U
#define MIN_MV 8000U
#define TRIP_MV 13800U
#define FIRST_MV 12000U
#define LAST_MV 13500U
#define BAND_MV 60U
#define MANUAL_STEP 41U /* about 1 percentage point */
#define APPROACH_LIMIT 1228U /* floor(30% of 4096) */
#define AUTO_TICKS 40U /* >=400ms delay + ADC overhead */
#if VREF_MV < 4500UL || VREF_MV > 5500UL
#error "Measure VDD; expected regulated 5 V"
#endif
#if BENCH_AUTO != 0 && BENCH_AUTO != 1
#error "BENCH_AUTO must be 0 or 1"
#endif
static uint16_t measured_mv(uint16_t sum)
{
    /* Average without discarding fractional ADC codes; nominal ratio 5.7.
       Reduce 57/163680 to 19/54560 to avoid uint32 overflow.
       sum <= 16*1023; max product < 1.72e9 for allowed VREF. */
    return (uint16_t)(((uint32_t)sum * VREF_MV * 19UL + 27280UL) / 54560UL);
}
static __attribute__((unused)) uint16_t manual_next(uint16_t duty)
{
    if (duty >= COUNTS) return duty;
    return duty > COUNTS - MANUAL_STEP ? COUNTS : duty + MANUAL_STEP;
}
static __attribute__((unused)) uint16_t auto_next(uint16_t duty, uint16_t target, uint16_t mv)
{
    if (!target) return 0;
    uint16_t error = mv > target ? mv - target : target - mv;
    if (error <= BAND_MV) return duty;

    // Fast approach ONLY when increasing below 30% and error >100mV.
    // 30% is an observed-region heuristic, not a safety boundary.
    if (mv < target && error > 100U && duty < APPROACH_LIMIT) {
        uint16_t room = APPROACH_LIMIT - duty;
        return duty + (room < MANUAL_STEP ? room : MANUAL_STEP);
    }

    // Adaptive fine control in both directions; no accumulated error.
    uint16_t step = error > 250U ? 4U : error > 100U ? 2U : 1U;
    if (mv > target) return duty > step ? duty - step : 0;
    return duty > COUNTS - step ? COUNTS : duty + step;
}

#ifdef HOST_TEST
#include <assert.h>
#include <stdio.h>
int main(void)
{
    assert(measured_mv(0)==0);
    assert(measured_mv(16*1023)==(VREF_MV*57+5)/10);
    assert(manual_next(0)==41 && manual_next(4090)==4096);
    assert(manual_next(4096)==4096);
    assert(auto_next(100,0,12000)==0);
    assert(auto_next(0,12000,11800)==41);
    assert(auto_next(1200,12000,11800)==1228);
    assert(auto_next(1228,12000,11800)==1230);
    assert(auto_next(0,12000,11900)==1);
    assert(auto_next(1500,12000,11940)==1500);
    assert(auto_next(1500,12000,11939)==1501);
    assert(auto_next(1500,12000,11750)==1502);
    assert(auto_next(1500,12000,11749)==1504);
    assert(auto_next(1500,12000,12060)==1500);
    assert(auto_next(1500,12000,12061)==1499);
    assert(auto_next(1500,12000,12250)==1498);
    assert(auto_next(1500,12000,12251)==1496);
    assert(auto_next(2,12000,12300)==0);
    assert(auto_next(4095,13000,12000)==4096);
    assert(auto_next(4096,13000,12000)==4096);
    // Exhaustive duty sweep at representative errors including boundaries.
    const uint16_t samples[] = {8000,11749,11750,11899,11900,11939,
                                11940,12000,12060,12061,12100,12101,
                                12250,12251,13799};
    for (uint16_t d=0; d<=COUNTS; ++d) {
        for (unsigned i=0;i<sizeof(samples)/sizeof(samples[0]);++i) {
            uint16_t m=samples[i], n=auto_next(d,12000,m);
            assert(n<=COUNTS);
            if (m<11940) {
                assert(n>=d);
                if (d<APPROACH_LIMIT && m<11900) {
                    assert(n<=APPROACH_LIMIT && n-d<=MANUAL_STEP);
                } else assert(n-d<=4);
            } else if (m>12060) {
                assert(n<=d && d-n<=4);
            } else assert(n==d);
        }
    }
    puts("S72 arithmetic and regulator bounds PASS");
}
#else
#ifndef F_CPU
#define F_CPU 20000000UL
#endif
#if F_CPU != 20000000UL && F_CPU != 16000000UL
#error "F_CPU must match OSC20M fuse (16 or 20 MHz)"
#endif
#include <avr/io.h>
#include <avr/cpufunc.h>
#include <util/delay.h>

#define PWM PIN3_bm
#define LED PIN2_bm
#define BTN PIN3_bm
static void init(void)
{
    PORTB.OUTCLR = PWM;
    PORTB.DIRSET = PWM;
    PORTA.OUTCLR = LED;
    PORTA.DIRSET = LED;
    PORTA.DIRCLR = BTN | PIN1_bm;
    PORTA.PIN3CTRL = 0; /* active-high TTP223, external pulldown */
    PORTA.PIN1CTRL = PORT_ISC_INPUT_DISABLE_gc;
    ccp_write_io((void *)&CLKCTRL.MCLKCTRLB, 0); /* no fuse writes */
    TCA0.SINGLE.CTRLA = 0;
    TCA0.SINGLE.CTRLD = 0; /* normal, not split */
    PORTMUX.CTRLC |= 0x01; /* alternate WO0 -> PB3 */
    TCA0.SINGLE.PER = COUNTS-1;
    TCA0.SINGLE.CMP0 = 0;
    TCA0.SINGLE.CTRLB = TCA_SINGLE_CMP0EN_bm |
                         TCA_SINGLE_WGMODE_SINGLESLOPE_gc;
    TCA0.SINGLE.CTRLA = TCA_SINGLE_CLKSEL_DIV1_gc | TCA_SINGLE_ENABLE_bm;
    ADC0.CTRLA = 0;
    ADC0.CTRLC = ADC_REFSEL_VDDREF_gc | ADC_PRESC_DIV64_gc;
    ADC0.MUXPOS = ADC_MUXPOS_AIN1_gc;
    ADC0.CTRLA = ADC_ENABLE_bm;
}
static void pwm_set(uint16_t d)
{
    /* CMP0=0 -> static LOW; CMP0>PER -> static HIGH. */
    TCA0.SINGLE.CMP0BUF = d > COUNTS ? COUNTS : d;
}
static uint16_t read_adc(void)
{
    ADC0.INTFLAGS = ADC_RESRDY_bm;
    ADC0.COMMAND = ADC_STCONV_bm;
    while (!(ADC0.INTFLAGS & ADC_RESRDY_bm)) {}
    uint16_t r = ADC0.RES;
    ADC0.INTFLAGS = ADC_RESRDY_bm;
    return r;
}
static uint16_t read_mv(void)
{
    uint16_t sum = 0;
    for (uint8_t i=0;i<16;i++) sum += read_adc();
    return measured_mv(sum);
}
/* Debounce 3 samples, nominal 30ms. Long hold returns to zero
   without an increment on release. Ignore held-at-boot input. */
static uint8_t touch_event(void)
{
    static uint8_t stable=1, debounce=0, armed=0, held=0, long_sent=0;
    uint8_t raw = !!(PORTA.IN & BTN);
    if (raw != stable) {
        if (++debounce < 3) return 0;
        debounce = 0;
        stable = raw;
        if (stable) { held=0; long_sent=0; }
        else {
            uint8_t short_event = armed && !long_sent;
            armed=1;
            return short_event ? 1 : 0;
        }
    } else debounce=0;
    if (stable && armed && !long_sent && ++held >= 90) {
        long_sent=1;
        return 2;
    }
    return 0;
}
static void show_led(uint8_t fault, uint8_t phase, uint16_t duty)
{
    uint8_t on;
    if (fault==1) on=phase<8 || (phase>=16 && phase<24);
    else if (fault==2) on=phase<8 || (phase>=16 && phase<24) ||
                         (phase>=32 && phase<40);
    else on=duty ? phase<50 : phase<8;
    if (on) PORTA.OUTSET=LED;
    else PORTA.OUTCLR=LED;
}
int main(void)
{
    init();
    uint16_t duty=0;
#if BENCH_AUTO
    uint16_t target=0;
#endif
    uint8_t phase=0, fault=0;
#if BENCH_AUTO
    uint8_t ticks=0;
#endif
    /* Gate actively discharged through 10k; allow PSU to start. */
    for (uint8_t i=0;i<200;i++) _delay_ms(10);
    (void)read_adc();
    for (;;) {
        uint16_t mv=read_mv();
        if (!fault) {
            if (mv >= TRIP_MV) fault=1;
            else if (mv < MIN_MV) fault=2;
        }
        if (fault) {
            duty=0;
#if BENCH_AUTO
            target=0;
#endif
            pwm_set(0); /* cannot instantaneously discharge RC or isolate PSU */
        } else {
            uint8_t event=touch_event();
            if (event==2) {
                duty=0; pwm_set(0);
#if BENCH_AUTO
                target=0; ticks=0;
#endif
            } else if (event==1) {
#if BENCH_AUTO
                if (!target) target=FIRST_MV;
                else if (target < LAST_MV) target+=100;
#else
                duty=manual_next(duty);
                pwm_set(duty);
#endif
            }
#if BENCH_AUTO
            /* Slow normal correction; ADC/fault checks stay in the fast loop.
               RC tau 181ms; ~89% settled after 400ms. */
            if (++ticks>=AUTO_TICKS) {
                ticks=0; duty=auto_next(duty,target,mv); pwm_set(duty);
            }
#endif
        }
        show_led(fault,phase,duty);
        if (++phase>=100) phase=0;
        _delay_ms(10);
    }
}
#endif
