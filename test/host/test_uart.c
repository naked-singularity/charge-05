/* Test actual firmware packet producer with fake AVR registers. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define F_CPU 20000000UL
#define ADC_CALIBRATED 0
#define PIN2_bm 4
#define PIN3_bm 8
#define PORT_PULLUPEN_bm 8
#define PORT_INVEN_bm 128
#define USART_RXEN_bm 128
#define USART_RXCIF_bm 128
#define USART_FERR_bm 4
#define USART_PERR_bm 2
#define USART_BUFOVF_bm 64
#define PIN5_bm 32
#define PIN0_bm 1
#define PORT_ISC_INPUT_DISABLE_gc 4
#define USART_CHSIZE_8BIT_gc 3
#define USART_ODME_bm 8
#define USART_TXEN_bm 64
#define USART_DREIF_bm 32
static struct { uint8_t DIRCLR, OUTCLR, PIN2CTRL, PIN5CTRL, PIN0CTRL, PIN3CTRL; } PORTA, PORTB;
static struct { uint8_t CTRLA, CTRLB, CTRLC, STATUS, TXDATAL, RXDATAH, RXDATAL; uint16_t BAUD; } USART0;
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
    assert(PORTB.DIRCLR==(PIN2_bm|PIN3_bm|PIN0_bm) && PORTB.PIN2CTRL==0);
    assert(PORTA.DIRCLR==PIN5_bm && PORTA.PIN5CTRL==PORT_ISC_INPUT_DISABLE_gc);
    assert(USART0.CTRLB==(USART_ODME_bm|USART_TXEN_bm|USART_RXEN_bm));
    uint8_t crc=0; const char *vector="123456789";
    for(unsigned i=0;i<9;i++) crc=uart_crc(crc,(uint8_t)vector[i]);
    assert(crc==0xf4); // CRC-8/ATM check vector
    u_mv=12000; u_raw=6000;
    u_vdd=5075; u_ref=8063; u_current=2300; u_ntc=2046;
    uart_capture(12000,1234,1,0,1,0,0);
    USART0.STATUS=0; uart_wait(); assert(u_pos==0); // DRE not ready: never block
    assert(u_pos==0 && u_frame[0]==0xa5 && u_frame[1]==0x5b);
    assert(word(2)==0 && word(6)==12000 && word(8)==12000 && word(10)==1234);
    assert(word(18)==12000 && word(20)==12000 && (u_frame[24]&1));
    crc=0; for(unsigned i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]); assert(crc==u_frame[UART_SIZE-1]);
    assert(word(26)==5075 && word(28)==8063 && (u_frame[30]&25U)==24U && word(14)==2046);
    assert(word(16)==2300 && PORTB.PIN0CTRL==PORT_ISC_INPUT_DISABLE_gc);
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
    assert((u_frame[30]&96U)==32U);
    assert(PORTB.PIN3CTRL==(PORT_PULLUPEN_bm|PORT_INVEN_bm));
    for(unsigned code=0;code<=255;code++) {
        u_cmd=255; u_rx=0;
        uart_rx_byte(0xa6); uart_rx_byte((uint8_t)code);
        uart_rx_byte((uint8_t)(255-code));
        assert(u_cmd==(code<=26 || code==127 ? code : 255));
    }
    u_cmd=255; u_rx=0;
    uart_rx_byte(0xa6); uart_rx_byte(26); uart_rx_byte(230);
    assert(u_cmd==255);
    uart_rx_byte(0xa6); uart_rx_byte(26);
    USART0.STATUS=0;
    for(unsigned i=0;i<40;i++) uart_poll();
    uart_rx_byte(229); assert(u_cmd==255);
    uart_rx_byte(0xa6); uart_rx_byte(1);
    USART0.STATUS=USART_RXCIF_bm; USART0.RXDATAH=USART_FERR_bm; USART0.RXDATAL=254;
    uart_poll(); assert(u_cmd==255);
    puts("S72 UART packet tests PASS");
}
