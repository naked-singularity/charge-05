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
#define USART_BUFOVF_bm 64
#define USART_PERR_bm 2
#define LAST_MV 14500U
#define FIRST_MV 10000U
#define PIN5_bm 32
#define PIN0_bm 1
#define PORT_ISC_INPUT_DISABLE_gc 4
#define USART_CHSIZE_8BIT_gc 3
#define USART_ODME_bm 8
#define USART_TXEN_bm 64
#define USART_DREIF_bm 32
static struct { uint8_t DIRCLR, OUTCLR, PIN2CTRL, PIN3CTRL, PIN5CTRL, PIN0CTRL; } PORTA, PORTB;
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
    assert(PORTB.DIRCLR==(PIN2_bm|PIN0_bm|PIN3_bm) && PORTB.PIN2CTRL==0);
    assert(PORTA.DIRCLR==PIN5_bm && PORTA.PIN5CTRL==PORT_ISC_INPUT_DISABLE_gc);
    assert(USART0.CTRLB==(USART_ODME_bm|USART_TXEN_bm|USART_RXEN_bm));
    assert(PORTB.PIN3CTRL==(PORT_PULLUPEN_bm|PORT_INVEN_bm));
    for(unsigned i=0;i<256;i++) {
        u_command=255; uart_rx_byte(REMOTE_SYNC); uart_rx_byte((uint8_t)i);
        uart_rx_byte((uint8_t)~i);
        assert(u_command==(!i || (i>=REMOTE_MIN && i<=REMOTE_MAX) || i==REMOTE_ARM || i==REMOTE_STOP ? i : 255U));
    }
    u_command=255; uart_rx_byte(REMOTE_SYNC); uart_rx_byte(242); uart_rx_byte(13);
    assert(u_command==255); /* old onboard PROFILE is not a valid SET */
    u_command=255; uart_rx_byte(0xa6); uart_rx_byte(27); uart_rx_byte(228);
    assert(u_command==255); /* legacy ARM cannot arm v4 */
    uart_rx_byte(REMOTE_SYNC); uart_rx_byte(100); uart_rx_byte(0);
    assert(u_command==255);
    uart_rx_byte(REMOTE_SYNC); uart_rx_byte(REMOTE_STOP); uart_rx_byte((uint8_t)~REMOTE_STOP);
    uart_rx_byte(REMOTE_SYNC); uart_rx_byte(100); uart_rx_byte(155);
    assert(u_command==REMOTE_STOP); u_command=255;
    uart_rx_byte(REMOTE_SYNC); uart_rx_byte(100);
    USART0.STATUS=0; uart_wait(); uart_wait();
    uart_rx_byte(155); assert(u_command==255);
    USART0.STATUS=USART_RXCIF_bm; USART0.RXDATAH=USART_BUFOVF_bm;
    USART0.RXDATAL=REMOTE_SYNC; uart_rx_poll();
    assert(u_rx_bad==4U && u_rx_state==0 && u_command==255);
    USART0.STATUS=0; USART0.RXDATAH=0;
    uint8_t crc=0; const char *vector="123456789";
    for(unsigned i=0;i<9;i++) crc=uart_crc(crc,(uint8_t)vector[i]);
    assert(crc==0xf4); // CRC-8/ATM check vector
    assert(UART_SIZE==34);
    u_mean=2174; u_peak=571;
    u_mv=12000; u_raw=6000;
    u_vdd=5075; u_ref=8063; u_current=2300; u_ntc=2046;
    uart_capture(12000,1234,1,0,1,0,0);
    USART0.STATUS=0; uart_wait(); assert(u_pos==0); // DRE not ready: never block
    assert(u_pos==0 && u_frame[0]==0xa5 && u_frame[1]==0x61);
    assert(word(2)==0 && word(6)==12000 && word(8)==12000 && word(10)==1234);
    assert(word(18)==12000 && word(20)==12000 && (u_frame[24]&1));
    crc=0; for(unsigned i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]); assert(crc==u_frame[UART_SIZE-1]);
    assert(word(26)==8063 && u_frame[28]==190U && word(14)==2046);
    assert(u_rx_bad==0);
    assert(word(29)==2174 && word(31)==571);
    assert(word(16)==2300 && PORTB.PIN0CTRL==PORT_ISC_INPUT_DISABLE_gc);
    u_mean=2180; u_peak=575;
    u_mv=11900; uart_capture(12000,1235,1,0,2,0,0);
    assert(word(10)==1234 && word(29)==2174 && word(31)==571); // do not overwrite in-flight packet
    drain();
    u_mv=12100; uart_capture(12000,1235,1,0,0,0,0);
    assert(word(2)==1 && word(18)==11900 && word(20)==12100 && (u_frame[24]&2));
    assert(word(29)==2180 && word(31)==575);
    drain();
    /* Target/PWM changes are sampled, not event triggers. */
    uart_capture(12100,1236,1,0,0,0,0);
    assert(u_pos==UART_SIZE);
    for(unsigned i=0;i<4;i++) uart_capture(12100,1236,1,0,0,0,0);
    assert(u_pos==0 && word(8)==12100 && word(10)==1236 && !(u_frame[24]&40));
    drain();
    u_fault_target=12000; u_fault_duty=1235;
    u_mv=13800; uart_capture(0,0,4,1,0,0,0);
    assert(word(8)==12000 && word(10)==1235 && u_frame[23]==1);
    drain();
    puts("S72 UART packet tests PASS");
}
