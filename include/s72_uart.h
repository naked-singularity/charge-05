#ifndef CHARGE05_S72_UART_H
#define CHARGE05_S72_UART_H
/* S72 bidirectional bench link. TX PB2, NO 5V push-pull; RX PB3 inverted C945.
 * ODME + DIR=0 per DS80000956 USART erratum; no internal pullup.
 * A 3.3V pullup at receiver is mandatory. RX internal pull-up; bounded polling.
 * 30-byte v4 frame: A5 5D, 27 payload bytes, CRC-8/ATM.
 * Target/PWM transition labels and VDD reconstruction are host-side.
 * Settled high nibble 0xD: CC/CP local, charge profile external.
 * Legacy PROFILE (F2) rejected; supervisor issues bounded SET only.
 */
#include <string.h>
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "UART snapshot uses little-endian words"
#endif
#define UART_BAUD 9600UL
#ifdef S72_ADC_DIAG
#define UART_SIZE 42
/* v5 extension: sum32, count16, min16, max16, window_us16 */
static uint16_t u_diag[6];
#else
#define UART_SIZE 30
#endif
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
#ifdef S72_ADC_DIAG
    u_frame[1]=0x5e;
#else
    u_frame[1]=0x5d;
#endif
    uart_word(2,u_seq++); uart_word(4,u_tick);
    uart_word(6,u_mv); uart_word(8,target); uart_word(10,duty);
    if (u_min==UINT16_MAX) u_max=UINT16_MAX;
    memcpy(u_frame+12,u_measure,sizeof(u_measure));
    u_frame[22]=mode; u_frame[23]=fault;
    u_frame[24]=u_pending; u_frame[25]=settled;
    uart_word(26,u_ref);
#ifdef S72_ADC_DIAG
    u_frame[28]=ADC_CALIBRATED|136U; /* v4 base: ACS, no remote/NTC capability */
    memcpy(u_frame+29,u_diag,sizeof(u_diag));
#else
    u_frame[28]=ADC_CALIBRATED|186U|(u_lease?64U:0U)|u_rx_bad; /* bit2: RX hardware error in interval */
#endif
    u_rx_bad=0;
    uint8_t crc=0;
    for(uint8_t i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]);
    u_frame[UART_SIZE-1]=crc;
    u_pending=0; u_last_sent=(uint8_t)u_tick;
    u_min=UINT16_MAX; u_max=0; u_pos=0;
}

#endif
