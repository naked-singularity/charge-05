#include "s72_control.h"
#ifndef F_CPU
#define F_CPU 20000000UL
#endif
#if F_CPU != 20000000UL && F_CPU != 16000000UL
#error "F_CPU must match OSC20M fuse (16 or 20 MHz)"
#endif
#include <avr/io.h>
#include <avr/cpufunc.h>
#include <util/delay.h>
#if BENCH_UART
#include "s72_uart.h"
static uint8_t u_fault, u_sense_tick, u_sense_select;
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
#if BENCH_BUTTON
    PORTA.PIN3CTRL = PORT_PULLUPEN_bm; /* tactile switch to RET */
#else
    PORTA.PIN3CTRL = 0; /* active-high TTP223, external pulldown */
#endif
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
#if BENCH_INTREF
    VREF.CTRLA = VREF_ADC0REFSEL_2V5_gc;
    VREF.CTRLB = VREF_ADC0REFEN_bm; /* force on with VDDREF */
    _delay_us(100);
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
#if BENCH_UART
/* A failed restore conversion makes the next control sample invalid. */
static uint8_t adc_restore_failed;
#endif
#if BENCH_INTREF
/* Refresh before every control sample, including boot. No stale fallback. */
static uint8_t refresh_vdd(void)
{
    u_ref=UINT16_MAX; u_vdd=UINT16_MAX;
    ADC0.MUXPOS=ADC_MUXPOS_INTREF_gc;
    uint16_t sum=read_adc()>1023U ? UINT16_MAX : 0;
    for (uint8_t i=0;i<16 && sum!=UINT16_MAX;i++) {
        uint16_t a=read_adc();
        if (a>1023U) sum=UINT16_MAX;
        else sum+=a;
    }
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    if (read_adc()>1023U) return 0;
    u_ref=sum;
    u_vdd=intref_vdd(sum);
    return u_vdd!=UINT16_MAX;
}
#endif
static uint16_t read_mv(void)
{
    uint16_t sum = 0;
#if BENCH_UART
    u_raw=UINT16_MAX;
    if (adc_restore_failed) return UINT16_MAX;
#endif
#if BENCH_INTREF
    if (!refresh_vdd()) return UINT16_MAX;
#endif
    for (uint8_t i=0;i<16;i++) {
        uint16_t sample=read_adc();
        if (sample>1023U) return UINT16_MAX;
        sum+=sample;
    }
#if BENCH_INTREF
    uint16_t mv=compensated_out(sum,u_vdd);
    if (mv==UINT16_MAX) return mv;
#else
    uint16_t mv=measured_mv(sum);
#endif
#if BENCH_UART
    u_raw=sum; u_mv=mv;
#endif
    return mv;
}
#if BENCH_UART
/* Sense channels are diagnostic only. Always restore AIN1, even on timeout.
 * Discard first conversion after each mux change. */
static uint16_t sense_mv(uint8_t mux)
{
    ADC0.MUXPOS=mux;
    uint16_t sum=read_adc()>1023U ? UINT16_MAX : 0;
    for (uint8_t i=0;i<4 && sum!=UINT16_MAX;i++) {
        uint16_t a=read_adc();
        if (a>1023U) { sum=UINT16_MAX; break; }
        sum+=a;
    }
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    if (read_adc()>1023U) {
        adc_restore_failed=1;
        return UINT16_MAX;
    }
#if BENCH_INTREF
    return sum==UINT16_MAX || u_vdd==UINT16_MAX ? UINT16_MAX :
        (uint16_t)(((uint32_t)sum*u_vdd+2046UL)/4092UL);
#else
    return sum==UINT16_MAX ? UINT16_MAX :
        (uint16_t)(((uint32_t)sum*VREF_MV+2046UL)/4092UL);
#endif
}
#endif
int main(void)
{
    init();
    uint16_t duty=0;
#if BENCH_AUTO
    uint16_t target=0;
#endif
    uint8_t phase=0, fault=FAULT_NONE, last_mode=255;
    Touch touch={1,0,0,0,0};
#if BENCH_AUTO
    uint8_t ticks=0;
    uint8_t ack=0;
    Control control={0};
#endif
    /* Gate actively discharged through 10k; allow PSU to start. */
    if (read_adc()>1023U) fault=FAULT_ADC; // discard first conversion
    PORTA.OUTSET=LED; // boot indicator, not ready
    for (uint8_t i=0;i<200 && !fault;i++) {
        (void)touch_update(&touch, button_pressed(PORTA.IN & BTN), 0);
        if (!fault) {
            uint16_t mv=read_mv();
            fault=sample_fault(mv,1);
            // Low voltage allowed only during initial PSU startup grace.
        }
#if BENCH_UART
        uart_capture(0,0,fault==FAULT_OVERVOLT?LED_OVERVOLT:fault?LED_LOW:LED_IDLE,
                     fault,0,0,1);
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
        uint16_t mv=fault ? 0 : read_mv();
        if (!fault) fault=sample_fault(mv,0);
        if (fault) {
#if BENCH_UART
            if (!u_fault) {
                u_fault=fault;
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
            uint8_t event=touch_update(&touch, button_pressed(PORTA.IN & BTN), 1);
#if BENCH_UART
            uart_event=event;
#endif
            /* Calibration-only build: report button events, never raise PWM. */
            if (BENCH_INTREF && !ADC_CALIBRATED) event=0;
            if (event==2) {
                duty=0; pwm_set(0);
#if BENCH_AUTO
                target=0; ticks=0; control.settled=0;
                ack=0;
#endif
            } else if (event==1) {
#if BENCH_AUTO
                if (target < LAST_MV) {
                    if (!target) { target=FIRST_MV; ticks=AUTO_TICKS-1; }
                    else target+=100;
                    control.settled=0;
                    ack=16; // distinct short on/off acknowledgment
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
        if (mode!=last_mode) { phase=0; last_mode=mode; }
        uint8_t on=led_on(mode,phase);
        if (fault) ack=0;
        else if (ack) { on=ack>8; if (!--ack) phase=0; }
        if (on) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (++phase>=200) phase=0;
#else
        uint8_t mode=fault ? (fault==FAULT_OVERVOLT?LED_OVERVOLT:LED_LOW) :
                             (duty?LED_MANUAL:LED_IDLE);
        if (mode!=last_mode) { phase=0; last_mode=mode; }
        if (led_on(mode,phase)) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (++phase>=100) phase=0;
#endif
#if BENCH_UART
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
