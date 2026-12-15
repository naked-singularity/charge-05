#include "s72_map.h"
#include "s72_limits.h"
/* Experimental bench working margins, NOT revised project ceilings.
 * Z=2048, G=83.75 counts/A, accepted working calibration.
 * 9A/90W with ~0.2A/2W release band. No hard instantaneous guarantee. */
static const LimitConfig working={2048,737,753,42,7370000UL,7537500UL,670,6700000UL};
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
static uint8_t u_fault, u_sense_tick;

#define PWM PIN1_bm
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
    PORTMUX.CTRLC = 0; /* default WO1 -> PB1, no other TCA routes used */
    TCA0.SINGLE.PER = COUNTS-1;
    TCA0.SINGLE.CMP1 = 0;
    TCA0.SINGLE.CTRLB = TCA_SINGLE_CMP1EN_bm |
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
    /* CMP1=0 -> static LOW; CMP1>PER -> static HIGH. */
    TCA0.SINGLE.CMP1BUF = d > COUNTS ? COUNTS : d;
}
static uint16_t read_adc(void)
{
    uart_rx_poll(); /* bounded, once per conversion; do not wait for serial */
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
#ifdef S72_ADC_DIAG
#if !ADC_CALIBRATED
#error "The isolated current diagnostic requires the existing bench calibration"
#endif
/* TCB runs at F_CPU/2, with no output route or interrupts. Accumulate
 * modulo-16-bit deltas between conversions; timeout/invalid ADC aborts.
 * Long acquisition only in passive diagnostic build, never in FB control. */
#define DIAG_TICKS_PER_US (F_CPU/2000000UL)
#define DIAG_WINDOW_TICKS (10000UL*DIAG_TICKS_PER_US)
#define DIAG_MAX_SAMPLES 512U
static uint8_t diag_window(void)
{
    uint32_t sum=0, elapsed=0;
    uint16_t count=0, lo=1023, hi=0;
    u_diag[2]=0;
    ADC0.MUXPOS=ADC_MUXPOS_AIN11_gc;
    uint8_t valid=read_adc()<=1023U;
    uint16_t prev=TCB0.CNT;
    while (valid && elapsed<DIAG_WINDOW_TICKS && count<DIAG_MAX_SAMPLES) {
        uint16_t a=read_adc();
        if (a>1023U) { valid=0; break; }
        sum+=a; ++count;
        if (a<lo) lo=a;
        if (a>hi) hi=a;
        uart_poll(); /* send previous snapshot while acquiring */
        uint16_t now=TCB0.CNT;
        elapsed+=(uint16_t)(now-prev);
        prev=now;
    }
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    if (read_adc()>1023U) { adc_restore_failed=1; valid=0; }
    if (!valid || elapsed<DIAG_WINDOW_TICKS || elapsed>11000UL*DIAG_TICKS_PER_US
            || count<2 || !lo || hi>=1023U) return 0;
    u_diag[0]=(uint16_t)sum; u_diag[1]=(uint16_t)(sum>>16);
    u_diag[2]=count; u_diag[3]=lo; u_diag[4]=hi;
    u_diag[5]=(uint16_t)(elapsed/DIAG_TICKS_PER_US);
    return 1;
}
#endif
int main(void)
{
    init();
#ifdef S72_ADC_DIAG
    /* No remote ARM/SET or FB adjustment in this build. PB1 stays LOW. */
    PORTB.OUTCLR=PWM;
    TCA0.SINGLE.CTRLB &= (uint8_t)~TCA_SINGLE_CMP1EN_bm;
    TCB0.CTRLA=0;
    TCB0.CTRLB=TCB_CNTMODE_INT_gc;
    TCB0.CCMP=UINT16_MAX;
    TCB0.CNT=0;
    TCB0.CTRLA=TCB_CLKSEL_CLKDIV2_gc|TCB_ENABLE_bm;
#endif
    uint16_t duty=0;
    uint16_t target=0;
    uint8_t fault=FAULT_NONE, button_release=3;
    uint8_t ticks=0, groups=0;
    MapControl control={0};
    uint16_t early_mv=UINT16_MAX;
    /* Gate actively discharged through 10k; allow PSU to start. */
    if (read_adc()>1023U) fault=FAULT_ADC; // discard first conversion
    /* LED stays off until startup and measurements are valid. */
    for (uint8_t i=0;i<200 && !fault;i++) {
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
    u_command=255; u_rx_state=0; /* no command accepted during boot */
#ifdef S72_ADC_DIAG
    for (;;) {
        u_diag[2]=0; u_lease=0; u_command=255;
        uint16_t mv=fault?0:read_mv();
        if (!fault) fault=sample_fault(mv,0);
        uint8_t event=button_pressed(PORTA.IN & BTN)?2U:0U;
        if (!fault) {
            u_current=adc_mux_sum(ADC_MUXPOS_AIN11_gc,4);
            if (!u_current || u_current>=4092U || adc_restore_failed || !diag_window())
                fault=FAULT_ADC;
        }
        if (button_pressed(PORTA.IN & BTN)) event|=2U;
        uint8_t mode=auto_led_mode(fault,0,mv,0,0);
        if (fault) PORTA.OUTCLR=LED; else PORTA.OUTSET=LED;
        uart_capture(0,0,mode,fault,event,0,0);
        if (fault) uart_wait(); /* long window otherwise replaces idle wait */
    }
#else
    for (;;) {
        uint8_t uart_event=0;
        uint16_t mv=fault ? 0 : read_mv();
        if (!fault) fault=sample_fault(mv,0);
        uint8_t region=LIMIT_CV;
        if (!fault) {
            /* Fresh current paired with this voltage sample before any
             * command can increase PWM. Do not use decimated telemetry. */
            u_current=adc_mux_sum(ADC_MUXPOS_AIN11_gc,4);
            if (ADC_CALIBRATED && u_lease) {
                region=limit_region(&working,u_current,mv);
                if (adc_restore_failed || region==LIMIT_INVALID) fault=FAULT_ADC;
                else if (region==LIMIT_REVERSE) fault=FAULT_REVERSE;
            }
        }
        if (fault) {
            if (!u_fault) {
                u_fault=fault;
                u_fault_duty=duty;
                u_fault_target=target;
            }
            u_lease=0;
            duty=0;
            target=0; map_reset(&control);
            // Detach timer output on latched fault; GPIO holds gate command low.
            PORTB.OUTCLR=PWM;
            TCA0.SINGLE.CTRLB &= (uint8_t)~TCA_SINGLE_CMP1EN_bm;
            /* RC still needs time to discharge; PSU remains on. */
        } else {
            uint8_t blocked=button_blocked(&button_release, button_pressed(PORTA.IN & BTN));
            /* Calibration-only build: never raise PWM. */
            uint8_t cmd=u_command;
            u_command=255;
            if (!ADC_CALIBRATED) cmd=255;
            /* Local button wins. Only an explicit ARM from idle permits
               a remote lease. Repeated targets do not reset HOLD. */
            uint16_t requested=target;
            if (blocked || cmd==REMOTE_STOP || (u_lease && !--u_lease)) {
                if (blocked && (u_lease || target || duty)) uart_event=2;
                u_lease=0;
                requested=0;
            } else if (cmd==REMOTE_ARM && !target && !duty) u_lease=REMOTE_LEASE;
            else if (u_lease && (!cmd || (cmd>=REMOTE_MIN && cmd<=REMOTE_MAX))) {
                u_lease=REMOTE_LEASE;
                requested=(uint16_t)cmd*100U;
            }
            if (!target && !duty) map_idle(&control,mv,u_vdd,u_current);
            if (requested!=target || (!requested && duty)) {
                uint8_t seed=!target && !duty && map_ready(&control,requested,mv);
                map_reset(&control);
                /* map_idle just validated this fresh current/VDD sample. */
                if (seed) duty=map_begin(&control,requested);
                target=requested;
                if (!target) duty=0;
                ticks=groups=0; early_mv=UINT16_MAX;
            }
            uint8_t assist=target?map_wait(&control,target,mv,u_vdd,u_current):0;
            if (assist==2) {
                duty=0;
                ticks=groups=0; map_reset(&control); early_mv=UINT16_MAX;
            }
            if (target && !assist && ++ticks==CONTROL_GROUP_LOOPS) {
                ticks=0;
                ++groups;
                if (region==LIMIT_CC || region==LIMIT_CP || map_due(&control,groups,target,mv,early_mv)) {
                    duty=limit_pwm(region,duty,map_feedback(&control,duty,target,mv,early_mv));
                    if (region>=LIMIT_BAND && region<=LIMIT_CP) control.settled=0;
                    groups=0;
                }
                early_mv=mv;
            }
        }
        pwm_set(duty); /* one bounded hardware write per loop */
        uint8_t mode=auto_led_mode(fault,target,mv,duty,control.settled);
        if (!fault && target && region>=LIMIT_BAND && region<=LIMIT_CP) {
            mode=(!duty && region>=LIMIT_CC)?LED_LIMIT:(uint8_t)(6U+region);
        }
        if (led_healthy(mode) || mode>=7U) PORTA.OUTSET=LED; else PORTA.OUTCLR=LED;
        if (!fault && ++u_sense_tick>=10) {
            u_sense_tick=0;
            u_ntc=adc_mux_sum(ADC_MUXPOS_AIN5_gc,4); /* preserve NTC cadence */
        }
        uart_capture(target,duty,mode,u_fault,uart_event,(uint8_t)(0xd0U|control.settled),0);
        uart_wait();
    }
#endif
}
