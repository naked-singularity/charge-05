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
#include "s72_uart.h"
#ifdef S72_AUTOTEST
#include "s72_autotest.h"
#endif
static uint8_t u_fault, u_sense_tick, u_sense_select;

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
    PORTA.PIN3CTRL = PORT_PULLUPEN_bm; /* tactile switch to RET */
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
    VREF.CTRLA = VREF_ADC0REFSEL_2V5_gc;
    VREF.CTRLB = VREF_ADC0REFEN_bm; /* force on with VDDREF */
    _delay_us(100);
    uart_init();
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
/* Common conversion accumulator; each caller retains its mux/discard policy. */
static __attribute__((noinline)) uint16_t adc_sum(uint8_t n)
{
    uint16_t sum=0;
    while (n--) {
        uint16_t a=read_adc();
        if (a>1023U) return UINT16_MAX;
        sum+=a;
    }
    return sum;
}
/* A failed restore conversion makes the next control sample invalid. */
static uint8_t adc_restore_failed;
/* Shared mux/discard/restore sequence; never reuse stale readings. */
static __attribute__((noinline)) uint16_t adc_mux_sum(uint8_t mux,uint8_t n)
{
    ADC0.MUXPOS=mux;
    uint16_t sum=read_adc()>1023U ? UINT16_MAX : adc_sum(n);
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    if (read_adc()>1023U) {
        adc_restore_failed=1;
        return UINT16_MAX;
    }
    return sum;
}
static uint8_t refresh_vdd(void)
{
    u_ref=adc_mux_sum(ADC_MUXPOS_INTREF_gc,16);
    u_vdd=intref_vdd(u_ref);
    return u_vdd!=UINT16_MAX;
}
static uint16_t read_mv(void)
{
    u_raw=UINT16_MAX;
    if (adc_restore_failed) return UINT16_MAX;
    if (!refresh_vdd()) return UINT16_MAX;
    uint16_t sum=adc_sum(16);
    if (sum==UINT16_MAX) return sum;
    uint16_t mv=compensated_out(sum,u_vdd);
    if (mv==UINT16_MAX) return mv;
    u_raw=sum; u_mv=mv;
    return mv;
}
/* Sense channels are diagnostic only. Always restore AIN1, even on timeout.
 * Discard first conversion after each mux change. */
static uint16_t sense_mv(uint8_t mux)
{
    uint16_t sum=adc_mux_sum(mux,4);
    return sum==UINT16_MAX || u_vdd==UINT16_MAX ? UINT16_MAX :
        (uint16_t)(((uint32_t)sum*u_vdd+2046UL)/4092UL);
}
int main(void)
{
    init();
    uint16_t duty=0;
    uint16_t target=0;
    uint8_t phase=0, fault=FAULT_NONE, last_mode=255;
    Touch touch={1,0,0,0,0};
    uint8_t ticks=0, groups=0;
    #ifdef S72_AUTOTEST
    TestRun test={0};
    #else
    uint8_t ack=0;
    #endif
    Control control={0};
    uint16_t early_mv=UINT16_MAX;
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
        uart_capture(0,0,fault==FAULT_OVERVOLT?LED_OVERVOLT:fault?LED_LOW:LED_IDLE,
                     fault,0,0,1);
        if (!fault) uart_wait();
    }
    PORTA.OUTCLR=LED;
    for (;;) {
        uint8_t uart_event=0;
        uint16_t mv=fault ? 0 : read_mv();
        if (!fault) fault=sample_fault(mv,0);
        if (fault) {
            if (!u_fault) {
#ifdef S72_AUTOTEST
                if (u_test_status==TEST_RUNNING) { u_test_status=TEST_FAILED; uart_event=128U; }
#endif
                u_fault=fault;
                u_fault_duty=duty;
                u_fault_target=target;
            }
            duty=0;
            target=0; control_reset(&control);
            // Detach timer output on latched fault; GPIO holds gate command low.
            PORTB.OUTCLR=PWM;
            TCA0.SINGLE.CTRLB &= (uint8_t)~TCA_SINGLE_CMP0EN_bm;
            pwm_set(0); /* RC still needs time to discharge; PSU remains on */
        } else {
            uint8_t event=touch_update(&touch, button_pressed(PORTA.IN & BTN), 1);
            uart_event=event;
            /* Calibration-only build: report button events, never raise PWM. */
            if (!ADC_CALIBRATED) event=0;
#ifdef S72_AUTOTEST
            if ((event==1 && u_test_status==TEST_READY) ||
                (event==2 && u_test_status>=TEST_DONE)) {
                test=(TestRun){1,0,0};
                u_test_status=TEST_RUNNING; uart_event|=64U;
                target=FIRST_MV; duty=0; pwm_set(0);
                ticks=groups=0; early_mv=UINT16_MAX; control_reset(&control);
            } else if (event==2 && u_test_status==TEST_RUNNING) {
                u_test_status=TEST_FAILED; uart_event|=128U;
                target=0; duty=0; pwm_set(0);
                ticks=groups=0; early_mv=UINT16_MAX; control_reset(&control);
            }
#else
            if (event==2) {
                duty=0; pwm_set(0);
                target=0; ticks=groups=0; control_reset(&control); early_mv=UINT16_MAX;
                ack=0;
            } else if (event==1) {
                if (target < LAST_MV) {
                    if (!target) target=FIRST_MV;
                    else target+=100;
                    /* Discard observation pairs across target changes. */
                    ticks=groups=0; early_mv=UINT16_MAX; control_reset(&control);
                    ack=16; // distinct short on/off acknowledgment
                } // at maximum, ignore click without losing settled state
            }
#endif
            /* Fixed fast sampling; choose command cadence at 5-loop boundaries. */
            if (++ticks==CONTROL_GROUP_LOOPS) {
                ticks=0;
                ++groups;
                if (control_due(&control,groups,target,mv,early_mv)) {
                    duty=auto_next(&control,duty,target,mv,early_mv); pwm_set(duty);
#ifdef S72_AUTOTEST
                    if (u_test_status==TEST_RUNNING) {
                        uint8_t result=test_tick(&test,target,control.settled,groups);
                        if (result!=TEST_RUNNING) {
                            if (result==TEST_ADVANCE)
                                target=test_next_target(test.stage,target);
                            else {
                                u_test_status=result; uart_event|=128U; target=0;
                            }
                            control_reset(&control);
                            if (!target) { duty=0; pwm_set(0); }
                        }
                    }
#endif
                    groups=0;
                }
                early_mv=mv;
            }
        }
        uint8_t mode=auto_led_mode(fault,target,mv,duty,control.settled);
        if (mode!=last_mode) { phase=0; last_mode=mode; }
#ifdef S72_AUTOTEST
        uint8_t display=mode;
        if (!fault) {
            if (u_test_status==TEST_RUNNING) display=LED_REGULATING;
            else if (u_test_status==TEST_DONE) display=LED_STABLE;
            else if (u_test_status==TEST_FAILED) display=LED_OVERVOLT;
        }
        uint8_t on=led_on(display,phase);
#else
        uint8_t on=led_on(mode,phase);
        if (fault) ack=0;
        else if (ack) { on=ack>8; if (!--ack) phase=0; }
#endif
        if (on) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (++phase>=200) phase=0;
        if (!fault && ++u_sense_tick>=5) {
            u_sense_tick=0;
            /* ACS712-20A, shared VDD reference: send four-sample raw sum.
               Reuses former ADJ slot; no current feedback or MCU arithmetic. */
            if (u_sense_select) u_current=adc_mux_sum(ADC_MUXPOS_AIN11_gc,4);
            else u_gate=sense_mv(ADC_MUXPOS_AIN4_gc);
            u_sense_select^=1;
        }
        uart_capture(target,duty,mode,u_fault,uart_event,control.settled,0);
        uart_wait();
    }
}
