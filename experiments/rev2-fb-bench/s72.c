/* S72 direct gate PWM, isolated Charge-05 Rev.2 bench. NOT charger.
 * PB3/pin6 PWM; PA1/pin11 ADC; PA2/pin12 LED; PA3/pin13 active-high
 * momentary TTP223 with external pulldown; PA0 UPDI; PB1/PB0 free.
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
#ifndef BENCH_OLED
#define BENCH_OLED 0
#endif
#ifndef BENCH_UART
#define BENCH_UART 0
#endif
#if BENCH_UART && BENCH_OLED
#error "ATtiny404 flash budget: select full UART or full OLED profile"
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
    if (fault) return fault==1 ? LED_OVERVOLT : LED_LOW;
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

#ifdef HOST_TEST
#include <assert.h>
#include <stdio.h>
static uint16_t next(uint16_t d,uint16_t t,uint16_t m) {
    Control s={0}; return auto_next(&s,d,t,m);
}
int main(void)
{
    for (uint16_t sum=0;sum<=16368;++sum)
        assert(measured_mv(sum)==((uint64_t)sum*VREF_MV*57+81840)/163680);
    for (uint16_t d=0;d<=COUNTS;++d) {
        assert(manual_next(d)==(d>COUNTS-41U?COUNTS:d+41U));
        for (uint16_t m=8000;m<=13800;++m) {
            uint16_t n=next(d,12000,m);
            assert(n<=COUNTS);
            if (m<11975) {
                assert(n>=d);
                if (m<11900 && d<FAST_LIMIT) assert(n-d<=82 && n<=FAST_LIMIT);
                else if (m<11900 && d<APPROACH_LIMIT) assert(n-d<=16 && n<=APPROACH_LIMIT);
                else if (m<11850 && d<MID_LIMIT) assert(n-d<=8 && n<=MID_LIMIT);
                else assert(n-d<=4);
            } else if (m>12025) assert(n<=d && d-n<=4);
            else assert(n==d);
        }
    }
    assert(next(0,12000,11800)==82);
    assert(FAST_LIMIT<APPROACH_LIMIT && APPROACH_LIMIT<MID_LIMIT && MID_LIMIT<COUNTS);
#if GATE_PULLDOWN_KOHM == 47
    assert(FAST_LIMIT==1146 && APPROACH_LIMIT==1310 && MID_LIMIT==1474);
#elif GATE_PULLDOWN_KOHM == 15
    assert(FAST_LIMIT==1574 && APPROACH_LIMIT==1800 && MID_LIMIT==2025);
#else
    assert(FAST_LIMIT==1889 && APPROACH_LIMIT==2160 && MID_LIMIT==2430);
#endif
    assert(next(FAST_LIMIT-1,12000,11800)==FAST_LIMIT);
    assert(next(FAST_LIMIT,12000,11800)==FAST_LIMIT+16);
    assert(next(APPROACH_LIMIT-1,12000,11800)==APPROACH_LIMIT);
    assert(next(APPROACH_LIMIT,12000,11800)==APPROACH_LIMIT+8);
    assert(next(MID_LIMIT-1,12000,11800)==MID_LIMIT);
    assert(next(MID_LIMIT,12000,11800)==MID_LIMIT+2);
    assert(next(1500,12000,11950)==1501);
    assert(next(1500,12000,12050)==1499);
    Control s={0};
    for (int i=0;i<3;i++) assert(auto_next(&s,1500,12000,11980)==1500);
    assert(s.settled==3);
    assert(auto_next(&s,1500,12000,11960)==1500);
    assert(auto_next(&s,1500,12000,11954)==1501 && !s.settled);
    assert(auto_next(&s,1500,0,12000)==0);
    Touch t={1,0,0,0,0};
    for (int i=0;i<200;i++) assert(touch_update(&t,0,0)==0);
    for (int i=0;i<3;i++) assert(touch_update(&t,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&t,0,1)==0);
    assert(touch_update(&t,0,1)==1);
    for (int i=0;i<3;i++) assert(touch_update(&t,1,1)==0);
    for (int i=0;i<88;i++) assert(touch_update(&t,1,1)==0);
    assert(touch_update(&t,1,1)==2);
    for (int i=0;i<3;i++) assert(touch_update(&t,0,1)==0);
    Touch h={1,0,0,0,0};
    for (int i=0;i<200;i++) assert(touch_update(&h,1,0)==0);
    assert(touch_update(&h,0,1)==0); // bounce must not arm
    assert(touch_update(&h,1,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&h,0,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&h,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&h,0,1)==0);
    assert(touch_update(&h,0,1)==1);
    Touch edge={1,0,0,0,0};
    for (int i=0;i<3;i++) assert(touch_update(&edge,0,0)==0);
    assert(touch_update(&edge,1,0)==0); // one high sample at end of boot
    for (int i=0;i<3;i++) assert(touch_update(&edge,0,1)==0);
    for (int i=0;i<3;i++) assert(touch_update(&edge,1,1)==0);
    for (int i=0;i<2;i++) assert(touch_update(&edge,0,1)==0);
    assert(touch_update(&edge,0,1)==1);
    assert(auto_led_mode(0,0,11800,0,0)==LED_IDLE);
    assert(auto_led_mode(0,12000,11980,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,11980,1500,3)==LED_STABLE);
    assert(auto_led_mode(0,12000,11940,1500,3)==LED_STABLE); // until next control sample
    assert(auto_led_mode(0,12000,11940,1500,0)==LED_REGULATING);
    assert(auto_led_mode(0,12000,12100,0,0)==LED_LIMIT);
    assert(auto_led_mode(0,13500,13200,COUNTS,0)==LED_LIMIT);
    assert(auto_led_mode(1,12000,12000,0,0)==LED_OVERVOLT);
    assert(auto_led_mode(2,12000,12000,0,0)==LED_LOW);
    assert(led_on(LED_IDLE,0) && !led_on(LED_IDLE,8));
    assert(led_on(LED_STABLE,199));
    assert(led_on(LED_REGULATING,0) && !led_on(LED_REGULATING,10));
    puts("S72 host tests PASS");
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
#if BENCH_OLED
#include "oled.h"
#endif
#if BENCH_UART
#include "uart.h"
#endif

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
#if BENCH_OLED
    oled_init();
#endif
#if BENCH_UART
    uart_init();
#endif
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
    // ADC normally completes in tens of microseconds. Bound a stuck peripheral.
    uint16_t timeout=1000;
    while (!(ADC0.INTFLAGS & ADC_RESRDY_bm)) {
        if (!--timeout) return UINT16_MAX;
        _delay_us(1);
    }
    uint16_t r = ADC0.RES;
    ADC0.INTFLAGS = ADC_RESRDY_bm;
    return r;
}
static uint16_t read_mv(void)
{
    uint16_t sum = 0;
#if BENCH_UART
    u_raw=UINT16_MAX;
#endif
    for (uint8_t i=0;i<16;i++) {
        uint16_t sample=read_adc();
        if (sample>1023U) return UINT16_MAX;
        sum+=sample;
    }
#if BENCH_OLED
    diag.raw = sum;
#endif
    uint16_t mv=measured_mv(sum);
#if BENCH_UART
    u_raw=sum; u_mv=mv;
#endif
    return mv;
}
#if BENCH_OLED || BENCH_UART
/* Sense channels are diagnostic only. Always restore AIN1, even on timeout.
 * Discard first conversion after each mux change. */
static uint16_t sense_mv(uint8_t mux)
{
    ADC0.MUXPOS=mux;
    (void)read_adc();
    uint16_t sum=0;
    for (uint8_t i=0;i<4;i++) {
        uint16_t a=read_adc();
        if (a>1023U) { sum=UINT16_MAX; break; }
        sum+=a;
    }
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    (void)read_adc();
    return sum==UINT16_MAX ? UINT16_MAX :
        (uint16_t)(((uint32_t)sum*VREF_MV+2046UL)/4092UL);
}
#endif
int main(void)
{
    init();
    uint16_t duty=0;
#if BENCH_AUTO
    uint16_t target=0;
#endif
    uint8_t phase=0, fault=0;
    Touch touch={1,0,0,0,0};
#if BENCH_AUTO
    uint8_t ticks=0;
#if !BENCH_OLED
    uint8_t last_mode=255, ack=0;
#endif
    Control control={0};
#endif
    /* Gate actively discharged through 10k; allow PSU to start. */
    if (read_adc()==UINT16_MAX) {
        fault=2;
#if BENCH_OLED
        diag.bad_adc=1;
#endif
    } // discard first conversion
    PORTA.OUTSET=LED; // boot indicator, not ready
    for (uint8_t i=0;i<200 && !fault;i++) {
        (void)touch_update(&touch, !!(PORTA.IN & BTN), 0);
        if (!fault) {
            uint16_t mv=read_mv();
#if BENCH_OLED
            if (mv!=UINT16_MAX) diag.mv=mv;
            else diag.bad_adc=1;
#endif
            if (mv==UINT16_MAX) fault=2;
            else if (mv>=TRIP_MV) fault=1;
            // Low voltage allowed only during initial PSU startup grace.
        }
#if BENCH_UART
        uart_capture(0,0,fault==1?LED_OVERVOLT:fault?LED_LOW:LED_IDLE,
                     fault==2 && u_raw==UINT16_MAX ? 3 : fault,0,0,1);
        if (!fault) uart_wait();
#else
        if (!fault) _delay_ms(10);
#endif
    }
    PORTA.OUTCLR=LED;
    for (;;) {
#if BENCH_UART
        uint8_t uart_event=0;
#endif
#if BENCH_OLED
        uint8_t prior_fault=fault;
#endif
        uint16_t mv=fault ? 0 : read_mv();
        if (!fault) {
            if (mv==UINT16_MAX || mv<MIN_MV) fault=2;
            else if (mv>=TRIP_MV) fault=1;
        }
#if BENCH_OLED
        /* Snapshot before the fault branch clears the controller state. */
        if (!diag.fault) {
            if (!prior_fault && mv!=UINT16_MAX) diag.mv=mv;
            if (fault) {
                diag.fault=fault;
                diag.bad_adc|=(mv==UINT16_MAX);
                diag.duty=duty;
#if BENCH_AUTO
                diag.target=target;
#else
                diag.target=0;
#endif
                diag.page=3;
            }
        }
#endif
        if (fault) {
#if BENCH_UART
            if (!u_fault) {
                u_fault=fault==2 && u_raw==UINT16_MAX ? 3 : fault;
                u_fault_duty=duty;
#if BENCH_AUTO
                u_fault_target=target;
#endif
            }
#endif
            duty=0;
#if BENCH_AUTO
            target=0; control.settled=0;
#endif
            // Detach timer output on latched fault; GPIO holds gate command low.
            PORTB.OUTCLR=PWM;
            TCA0.SINGLE.CTRLB &= (uint8_t)~TCA_SINGLE_CMP0EN_bm;
            pwm_set(0); /* RC still needs time to discharge; PSU remains on */
        } else {
            uint8_t event=touch_update(&touch, !!(PORTA.IN & BTN), 1);
#if BENCH_UART
            uart_event=event;
#endif
            if (event==2) {
                duty=0; pwm_set(0);
#if BENCH_AUTO
                target=0; ticks=0; control.settled=0;
#if !BENCH_OLED
                ack=0;
#endif
#endif
            } else if (event==1) {
#if BENCH_AUTO
                if (target < LAST_MV) {
                    if (!target) { target=FIRST_MV; ticks=AUTO_TICKS-1; }
                    else target+=100;
                    control.settled=0;
#if !BENCH_OLED
                    ack=16; // distinct short on/off acknowledgment
#endif
                } // at maximum, ignore click without losing settled state
#else
                duty=manual_next(duty);
                pwm_set(duty);
#endif
            }
#if BENCH_AUTO
            /* 10uF: tau ~50/60/82.5ms (10/15/47k).
               ADC/fault checks stay in the fast loop. */
            if (++ticks>=AUTO_TICKS) {
                ticks=0; duty=auto_next(&control,duty,target,mv); pwm_set(duty);
            }
#endif
        }
#if BENCH_AUTO
        uint8_t mode=auto_led_mode(fault,target,mv,duty,control.settled);
#if BENCH_OLED
        /* Fault flashes remain; normal mode text lives on the display. */
        uint8_t on=led_on(mode,phase);
#else
        if (mode!=last_mode) { phase=0; last_mode=mode; }
        uint8_t on=led_on(mode,phase);
        if (fault) ack=0;
        else if (ack) { on=ack>8; if (!--ack) phase=0; }
#endif
        if (on) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (++phase>=200) phase=0;
#else
        uint8_t mode=fault ? (fault==1?LED_OVERVOLT:LED_LOW) :
                             (duty?LED_MANUAL:LED_IDLE);
        if (led_on(mode,phase)) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (++phase>=100) phase=0;
#endif
#if BENCH_OLED
        if (!fault) {
            /* Only one channel per 5 loops; VOUT/OVP evaluated first. */
            if (++diag.sense_tick>=5) {
                diag.sense_tick=0;
                if (diag.sense_select) diag.adj=sense_mv(ADC_MUXPOS_AIN5_gc);
                else diag.gate=sense_mv(ADC_MUXPOS_AIN4_gc);
                diag.sense_select^=1;
            }
#if BENCH_AUTO
            diag_update(mv,target,duty,mode);
#else
            diag_update(mv,0,duty,mode);
#endif
        }
        oled_tick();
#elif BENCH_UART
        if (!fault && ++u_sense_tick>=5) {
            u_sense_tick=0;
            if (u_sense_select) u_adj=sense_mv(ADC_MUXPOS_AIN5_gc);
            else u_gate=sense_mv(ADC_MUXPOS_AIN4_gc);
            u_sense_select^=1;
        }
#if BENCH_AUTO
        uart_capture(target,duty,mode,u_fault,uart_event,control.settled,0);
#else
        uart_capture(0,duty,mode,u_fault,uart_event,0,0);
#endif
        uart_wait();
#else
        _delay_ms(10);
#endif
    }
}
#endif
