/* Standalone passive diagnostic. Never included in the normal s72-uart build.
 * Extracted from the user-tested bc80be0 diagnostic path; no sampling changes. */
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
#ifndef CHARGE05_S72_ADC_DIAG_UART_H
#define CHARGE05_S72_ADC_DIAG_UART_H
/* S72 bidirectional bench link. TX PB2, NO 5V push-pull; RX PB3 inverted C945.
 * ODME + DIR=0 per DS80000956 USART erratum; no internal pullup.
 * A 3.3V pullup at receiver is mandatory. RX internal pull-up; bounded polling.
 * 42-byte diagnostic v5 frame: A5 5E, 39 payload bytes, CRC-8/ATM.
 * Target/PWM transition labels and VDD reconstruction are host-side.
 * Passive diagnostic only; received ARM/SET commands never actuate FB.
 * Legacy PROFILE (F2) rejected; supervisor issues bounded SET only.
 */
#include <string.h>
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "UART snapshot uses little-endian words"
#endif
#define UART_BAUD 9600UL
#define UART_SIZE 42
/* v5 extension: sum32, count16, min16, max16, window_us16 */
static uint16_t u_diag[6];
static uint16_t u_ref=UINT16_MAX,u_vdd=UINT16_MAX;
#define UART_SAMPLE_LOOPS 5U /* ~20 Hz max; 30 bytes/record at 9600 */
static uint8_t u_frame[UART_SIZE],u_pos=UART_SIZE;
static uint16_t u_seq,u_tick;
static uint8_t u_last_sent;
static uint16_t u_mv=UINT16_MAX,u_fault_target,u_fault_duty;
/* Contiguous measurement words, already in wire order (bytes 12..21). */
static uint16_t u_measure[5]={UINT16_MAX,UINT16_MAX,UINT16_MAX,UINT16_MAX,0};
#define u_raw u_measure[0]
#define u_ntc u_measure[1]
#define u_current u_measure[2]
#define u_min u_measure[3]
#define u_max u_measure[4]
static uint8_t u_last_fault,u_last_mode=255,u_pending;
/* v4: A7, command, bitwise complement. No arbitrary PWM or threshold writes.
 * Targets in decivolts (100..145), 0 passive, ARM=240, STOP=241.
 * Lease counts fast loops; expiry disarms and returns PWM/target to zero.
 * Host repeats the requested target, never automatically re-arms. */
#define REMOTE_MIN (FIRST_MV/100U)
#define REMOTE_MAX (LAST_MV/100U)
#define REMOTE_ARM 240U
#define REMOTE_STOP 241U
#define REMOTE_SYNC 0xa7U
#define REMOTE_LEASE 160U
#if REMOTE_MIN != 100U || REMOTE_MAX != 145U
#error "Update host command range together with bench limits"
#endif
static uint8_t u_rx_state, u_rx_age, u_command=255, u_lease, u_rx_bad;
static inline void uart_rx_byte(uint8_t b)
{
    u_rx_age=0;
    if (b==REMOTE_SYNC) { u_rx_state=REMOTE_SYNC; return; }
    if (u_rx_state==REMOTE_SYNC) {
        u_rx_state=(!b || (b>=REMOTE_MIN && b<=REMOTE_MAX) ||
                    b==REMOTE_ARM || b==REMOTE_STOP) ? b+1U : 0U;
        return;
    }
    if (u_rx_state && (uint8_t)(b+u_rx_state)==0U &&
        u_command!=REMOTE_STOP)
        u_command=u_rx_state-1U;
    u_rx_state=0;
}
static void uart_init(void)
{
    USART0.CTRLB=0;
    PORTB.DIRCLR=PIN2_bm|PIN0_bm|PIN3_bm; /* TX OD, ACS input, RX input */
    PORTB.OUTCLR=PIN2_bm;
    PORTB.PIN2CTRL=0; /* no 5 V pull-up, no inversion */
    PORTB.PIN3CTRL=PORT_PULLUPEN_bm|PORT_INVEN_bm; /* C945 common-emitter RX */
    PORTMUX.CTRLB = 0; /* default USART0 PB2 TX / PB3 RX; no SPI/TWI */
    PORTA.DIRCLR=PIN5_bm;
    PORTA.PIN5CTRL=PORT_ISC_INPUT_DISABLE_gc; /* NTC divider, PA5/pin3 */
    /* ACS712: PB0/AIN11, SOIC-14 pin 9. PB1 is PWM WO1. */
    PORTB.PIN0CTRL=PORT_ISC_INPUT_DISABLE_gc;
    USART0.CTRLA=0;
    USART0.CTRLC=USART_CHSIZE_8BIT_gc; /* async, 8N1 */
    USART0.BAUD=(uint16_t)((4UL*F_CPU+UART_BAUD/2)/UART_BAUD);
    USART0.CTRLB=USART_ODME_bm; /* enable open drain BEFORE enabling TX */
    USART0.CTRLB=USART_ODME_bm|USART_TXEN_bm|USART_RXEN_bm;
}
/* Drain RX during ADC bursts too: the peripheral has finite buffering.
 * Keep the TX scheduler and nominal fast-loop delay unchanged. */
static void uart_rx_poll(void)
{
    if (USART0.STATUS&USART_RXCIF_bm) {
        uint8_t flags=USART0.RXDATAH;
        uint8_t b=USART0.RXDATAL;
        if (flags&(USART_FERR_bm|USART_BUFOVF_bm|USART_PERR_bm)) { u_rx_state=0; u_rx_bad=4U; }
        else uart_rx_byte(b);
    }
}
static void uart_poll(void)
{
    uart_rx_poll();
    if (u_pos<UART_SIZE && (USART0.STATUS&USART_DREIF_bm))
        USART0.TXDATAL=u_frame[u_pos++];
}
static void uart_wait(void)
{
    /* Expire partial command after one complete idle wait (~10–20 ms). */
    if (u_rx_age) u_rx_state=0;
    u_rx_age=1;
    /* Preserve the nominal 10ms delay; never wait for UART hardware. */
    for (uint8_t i=0;i<20;i++) { uart_poll(); _delay_us(500); }
}
static uint8_t uart_crc(uint8_t crc,uint8_t b)
{
    crc^=b;
    for(uint8_t i=0;i<8;i++)
        crc=(uint8_t)((crc<<1)^((crc&0x80U)?7U:0U));
    return crc;
}
static void uart_word(uint8_t at,uint16_t v)
{
    u_frame[at]=(uint8_t)v; u_frame[at+1]=(uint8_t)(v>>8);
}
static void uart_capture(uint16_t target,uint16_t duty,uint8_t mode,
                         uint8_t fault,uint8_t event,uint8_t settled,uint8_t boot)
{
    ++u_tick;
    if (u_mv!=UINT16_MAX && u_raw!=UINT16_MAX && (!fault || fault!=u_last_fault)) {
        if (u_mv<u_min) u_min=u_mv;
        if (u_mv>u_max) u_max=u_mv;
    }
    if (fault && !boot) { target=u_fault_target; duty=u_fault_duty; }
    mode|=boot?0x80U:0;
    u_pending|=event;
    if (mode!=u_last_mode) u_pending|=4U;
    if (fault!=u_last_fault) u_pending|=16U;
    u_last_mode=mode; u_last_fault=fault;
    if (u_pos<UART_SIZE) return; /* keep events until next free packet */
    if (!u_pending && (uint8_t)(u_tick-u_last_sent)<UART_SAMPLE_LOOPS) return;
    u_frame[0]=0xa5;
    u_frame[1]=0x5e;
    uart_word(2,u_seq++); uart_word(4,u_tick);
    uart_word(6,u_mv); uart_word(8,target); uart_word(10,duty);
    if (u_min==UINT16_MAX) u_max=UINT16_MAX;
    memcpy(u_frame+12,u_measure,sizeof(u_measure));
    u_frame[22]=mode; u_frame[23]=fault;
    u_frame[24]=u_pending; u_frame[25]=settled;
    uart_word(26,u_ref);
    u_frame[28]=ADC_CALIBRATED|136U; /* v4 base: ACS, no remote/NTC capability */
    memcpy(u_frame+29,u_diag,sizeof(u_diag));
    u_rx_bad=0;
    uint8_t crc=0;
    for(uint8_t i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]);
    u_frame[UART_SIZE-1]=crc;
    u_pending=0; u_last_sent=(uint8_t)u_tick;
    u_min=UINT16_MAX; u_max=0; u_pos=0;
}

#endif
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
int main(void)
{
    init();
    /* No remote ARM/SET or FB adjustment in this build. PB1 stays LOW. */
    PORTB.OUTCLR=PWM;
    TCA0.SINGLE.CTRLB &= (uint8_t)~TCA_SINGLE_CMP1EN_bm;
    TCB0.CTRLA=0;
    TCB0.CTRLB=TCB_CNTMODE_INT_gc;
    TCB0.CCMP=UINT16_MAX;
    TCB0.CNT=0;
    TCB0.CTRLA=TCB_CLKSEL_CLKDIV2_gc|TCB_ENABLE_bm;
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
}
