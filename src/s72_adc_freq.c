/* Isolated frequency comparison; never built by platformio.ini.
 * No FB actuation, no remote commands, no current averaging in the MCU.
 * Retain the first post-MUX conversion for diagnosis (host excludes it).
 * Alternate 40 conversions at 60us and 300us nominal spacing.
 * Completion deltas in 2us units; accumulate across TCB wraps.
 * Long window covers one 100Hz period; short resolves 500/1000Hz edges.
 * Capture buffer is also the wire buffer: ATtiny404 has only 256 B SRAM.
 * UART gaps are explicit; this is NOT continuous coverage or protection.
 */
#include "s72_control.h"
#ifndef F_CPU
#define F_CPU 20000000UL
#endif
#include <avr/io.h>
#include <avr/cpufunc.h>
#include <util/delay.h>
#if !ADC_CALIBRATED
#error "Bench voltage calibration required"
#endif
#define N 40U
#define SIZE (31U+3U*N)
#define MODE_AT (SIZE-2U)
#define TICKS_US (F_CPU/2000000UL)
#define STEP_FAST (60U*TICKS_US)
#define STEP_SLOW (300U*TICKS_US)
static uint8_t frame[SIZE],button_pending;
static uint16_t seq,tick;
static uint16_t raw_v,ref_v,mv;
static void word(uint8_t pos,uint16_t v)
{
    frame[pos]=(uint8_t)v; frame[pos+1]=(uint8_t)(v>>8);
}
static void init(void)
{
    /* PB1 (8) LOW permanently; never enable timer output. */
    PORTB.OUTCLR=PIN1_bm|PIN2_bm;
    PORTB.DIRSET=PIN1_bm;
    PORTB.DIRCLR=PIN0_bm|PIN2_bm|PIN3_bm;
    PORTB.PIN0CTRL=PORT_ISC_INPUT_DISABLE_gc;
    PORTB.PIN2CTRL=0;
    PORTB.PIN3CTRL=PORT_PULLUPEN_bm|PORT_INVEN_bm;
    PORTA.OUTCLR=PIN2_bm; PORTA.DIRSET=PIN2_bm;
    PORTA.DIRCLR=PIN1_bm|PIN3_bm;
    PORTA.PIN1CTRL=PORT_ISC_INPUT_DISABLE_gc;
    PORTA.PIN3CTRL=PORT_PULLUPEN_bm;
    ccp_write_io((void *)&CLKCTRL.MCLKCTRLB,0);
    TCA0.SINGLE.CTRLA=0; TCA0.SINGLE.CTRLB=0;
    PORTMUX.CTRLB=0;
    ADC0.CTRLA=0;
    ADC0.CTRLC=ADC_REFSEL_VDDREF_gc|ADC_PRESC_DIV64_gc;
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    ADC0.CTRLA=ADC_ENABLE_bm;
    VREF.CTRLA=VREF_ADC0REFSEL_2V5_gc;
    VREF.CTRLB=VREF_ADC0REFEN_bm;
    _delay_us(100);
    USART0.CTRLB=0;
    USART0.CTRLA=0;
    USART0.CTRLC=USART_CHSIZE_8BIT_gc;
    USART0.BAUD=(uint16_t)((4UL*F_CPU+4800UL)/9600UL);
    USART0.CTRLB=USART_ODME_bm;
    USART0.CTRLB=USART_ODME_bm|USART_TXEN_bm;
    TCB0.CTRLA=0; TCB0.CTRLB=TCB_CNTMODE_INT_gc;
    TCB0.CCMP=UINT16_MAX; TCB0.CNT=0;
    TCB0.CTRLA=TCB_CLKSEL_CLKDIV2_gc|TCB_ENABLE_bm;
}
static uint16_t adc(void)
{
    ADC0.INTFLAGS=ADC_RESRDY_bm;
    ADC0.COMMAND=ADC_STCONV_bm;
    uint16_t timeout=1000;
    while (!(ADC0.INTFLAGS&ADC_RESRDY_bm)) {
        if (!--timeout) return UINT16_MAX;
        _delay_us(1);
    }
    uint16_t r=ADC0.RES;
    ADC0.INTFLAGS=ADC_RESRDY_bm;
    return r;
}
static uint16_t sum16(void)
{
    uint16_t sum=0;
    for (uint8_t i=0;i<16;i++) {
        uint16_t v=adc(); if (v>1023U) return UINT16_MAX;
        sum+=v;
    }
    return sum;
}
static uint16_t voltage(void)
{
    ADC0.MUXPOS=ADC_MUXPOS_INTREF_gc;
    ref_v=adc()>1023U?UINT16_MAX:sum16();
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    raw_v=adc()>1023U?UINT16_MAX:sum16();
    uint16_t vdd=intref_vdd(ref_v);
    if (raw_v==UINT16_MAX || vdd==UINT16_MAX) return UINT16_MAX;
    return compensated_out(raw_v,vdd);
}
static void button(void)
{
    if (button_pressed(PORTA.IN&PIN3_bm)) button_pending=2;
}
static uint8_t capture(void)
{
    ADC0.MUXPOS=ADC_MUXPOS_AIN11_gc;
    uint16_t start=TCB0.CNT, previous=start;
    uint32_t elapsed_ticks=0;
    uint16_t elapsed_units=0;
    uint16_t step=frame[MODE_AT]?STEP_SLOW:STEP_FAST;
    uint8_t ok=1;
    for (uint8_t i=0;i<N;i++) {
        /* Per-step deadline, not absolute 16-bit time: long block crosses
         * TCB wrap. Each individual interval is much shorter than a wrap. */
        if (i) {
            uint16_t timeout=10000;
            while ((uint16_t)(TCB0.CNT-start)<step && --timeout) {}
            if (!timeout) ok=0;
            start+=step;
        }
        uint16_t v=adc(), now=TCB0.CNT;
        uint16_t delta_ticks=(uint16_t)(now-previous);
        elapsed_ticks+=delta_ticks;
        uint16_t total=(uint16_t)(elapsed_ticks/(2UL*TICKS_US));
        uint16_t dt=total-elapsed_units;
        elapsed_units=total;
        if (dt>255U || !dt || (i && (!v || v>=1023U)) || v>1023U) ok=0;
        uint8_t at=29U+3U*i;
        word(at,v); frame[at+2]=(dt<=255U)?(uint8_t)dt:0;
        previous=now;
        button();
    }
    ADC0.MUXPOS=ADC_MUXPOS_AIN1_gc;
    if (adc()>1023U) ok=0;
    return ok;
}
static void send_frame(uint8_t fault)
{
    frame[0]=0xa5; frame[1]=0x60;
    word(2,seq++); word(4,++tick); word(6,mv);
    word(8,0); word(10,0); word(12,raw_v); word(14,UINT16_MAX);
    word(16,UINT16_MAX); /* host derives any current statistics from raw trace */
    word(18,mv); word(20,mv);
    frame[22]=auto_led_mode(fault,0,mv,0,0); frame[23]=fault;
    frame[24]=button_pending; button_pending=0;
    frame[25]=0; word(26,ref_v); frame[28]=137;
    uint8_t crc=0;
    for (uint8_t i=2;i<SIZE-1;i++) {
        crc^=frame[i];
        for (uint8_t bit=0;bit<8;bit++) crc=(uint8_t)((crc<<1)^((crc&128U)?7U:0U));
    }
    frame[SIZE-1]=crc;
    for (uint8_t i=0;i<SIZE;i++) {
        uint16_t timeout=4000;
        while (!(USART0.STATUS&USART_DREIF_bm)) {
            button();
            if (!--timeout) return; /* bridge CRC/staleness guard, no actuation */
            _delay_us(1);
        }
        USART0.TXDATAL=frame[i];
    }
}
int main(void)
{
    init();
    uint8_t fault=adc()>1023U?FAULT_ADC:FAULT_NONE;
    for (uint8_t i=0;i<200 && !fault;i++) {
        mv=voltage(); fault=sample_fault(mv,1);
        _delay_ms(10);
    }
    for (;;) {
        if (!fault) { mv=voltage(); fault=sample_fault(mv,0); }
        button();
        frame[MODE_AT]=(uint8_t)(seq&1U); /* alternate fast/long */
        if (!fault) {
            if (!capture()) fault=FAULT_ADC;
        } else {
            for (uint8_t i=0;i<N;i++) {
                uint8_t at=29U+3U*i; word(at,UINT16_MAX); frame[at+2]=0;
            }
        }
        if (fault) PORTA.OUTCLR=PIN2_bm; else PORTA.OUTSET=PIN2_bm;
        send_frame(fault);
    }
}
