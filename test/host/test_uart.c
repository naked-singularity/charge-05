/* Test actual firmware packet producer with fake AVR registers. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define F_CPU 20000000UL
#ifndef BENCH_INTREF
#define BENCH_INTREF 0
#endif
#define ADC_CALIBRATED 0
#define PIN2_bm 4
#define PIN4_bm 16
#define PIN5_bm 32
#define PORT_ISC_INPUT_DISABLE_gc 4
#define USART_CHSIZE_8BIT_gc 3
#define USART_ODME_bm 8
#define USART_TXEN_bm 64
#define USART_DREIF_bm 32
static struct { uint8_t DIRCLR, OUTCLR, PIN2CTRL, PIN4CTRL, PIN5CTRL; } PORTA, PORTB;
static struct { uint8_t CTRLA, CTRLB, CTRLC, STATUS, TXDATAL; uint16_t BAUD; } USART0;
static struct { uint8_t CTRLB; } PORTMUX;
static void _delay_us(unsigned n) { (void)n; }
#include "s72_uart.h"
static uint16_t word(unsigned at) { return u_frame[at] | ((uint16_t)u_frame[at+1]<<8); }
static void drain(void) {
    USART0.STATUS=USART_DREIF_bm;
    for(unsigned i=0;i<UART_SIZE;i++) { uart_poll(); assert(USART0.TXDATAL==u_frame[i]); }
    assert(u_pos==UART_SIZE);
}
int main(void) {
    uart_init();
    assert(PORTB.DIRCLR==PIN2_bm && PORTB.PIN2CTRL==0);
    assert(USART0.CTRLB==(USART_ODME_bm|USART_TXEN_bm));
    uint8_t crc=0; const char *vector="123456789";
    for(unsigned i=0;i<9;i++) crc=uart_crc(crc,(uint8_t)vector[i]);
    assert(crc==0xf4); // CRC-8/ATM check vector
    u_mv=12000; u_raw=6000;
#if BENCH_INTREF
    u_vdd=5075; u_ref=8063;
#endif
    uart_capture(12000,1234,1,0,1,0,0);
    USART0.STATUS=0; uart_wait(); assert(u_pos==0); // DRE not ready: never block
    assert(u_pos==0 && u_frame[0]==0xa5 && u_frame[1]==(BENCH_INTREF?0x5b:0x5a));
    assert(word(2)==0 && word(6)==12000 && word(8)==12000 && word(10)==1234);
    assert(word(18)==12000 && word(20)==12000 && (u_frame[24]&1));
    crc=0; for(unsigned i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]); assert(crc==u_frame[UART_SIZE-1]);
#if BENCH_INTREF
    assert(word(26)==5075 && word(28)==8063 && u_frame[30]==0);
#endif
    u_mv=11900; uart_capture(12000,1235,1,0,2,0,0);
    assert(word(10)==1234); // do not overwrite in-flight packet
    drain();
    u_mv=12100; uart_capture(12000,1235,1,0,0,0,0);
    assert(word(2)==1 && word(18)==11900 && word(20)==12100 && (u_frame[24]&2));
    drain();
    u_fault_target=12000; u_fault_duty=1235;
    u_mv=13800; uart_capture(0,0,4,1,0,0,0);
    assert(word(8)==12000 && word(10)==1235 && u_frame[23]==1);
    drain();
    puts("S72 UART packet tests PASS");
}
