#ifndef CHARGE05_S72_UART_H
#define CHARGE05_S72_UART_H
/* S72 bidirectional bench link. TX PB2, NO 5V push-pull.
 * ODME + DIR=0 per DS80000956 USART erratum; no internal pullup.
 * TX requires 3.3V pullup at OPI. RX PB3 via inverting C945, internal pullup.
 * No ISR, heap or busy UART waits. Commands A6 code (255-code).
 * 32-byte v2 frame: A5 5B, 29 payload bytes, CRC-8/ATM.
 */
#define UART_BAUD 9600UL
#define UART_SIZE 32
static uint16_t u_ref=UINT16_MAX,u_vdd=UINT16_MAX;
#define UART_SAMPLE_LOOPS 5U /* ~20 Hz max; 32 bytes/record at 9600 */
static uint8_t u_frame[UART_SIZE],u_pos=UART_SIZE;
static uint16_t u_seq,u_tick,u_last_sent,u_last_target,u_last_duty;
static uint16_t u_mv=UINT16_MAX,u_raw=UINT16_MAX;
static uint16_t u_ntc=UINT16_MAX,u_current=UINT16_MAX;
static uint16_t u_min=UINT16_MAX,u_max,u_fault_target,u_fault_duty;
static uint8_t u_last_fault,u_last_mode=255,u_pending;
/* code 0 idle, 1..26 target12..14.5V, 127 lease heartbeat.
   RX accepts only complete complementary pairs, timeout ~20ms. */
static uint8_t u_rx,u_rx_age,u_cmd=255,u_remote;
static void uart_rx_byte(uint8_t b)
{
    u_rx_age=0;
    if (u_rx==0xa6) {
        u_rx=(b<=26U || b==127U) ? b+1U : 0;
        return;
    }
    if (u_rx && (uint16_t)b+u_rx==256U) {
        u_cmd=u_rx-1U; u_rx=0; return;
    }
    u_rx=b==0xa6 ? 0xa6 : 0;
}
static void uart_init(void)
{
    USART0.CTRLB=0;
    PORTB.DIRCLR=PIN2_bm|PIN3_bm|PIN0_bm; /* TX open drain, RX, ACS */
    PORTB.OUTCLR=PIN2_bm;
    PORTB.PIN2CTRL=0; /* no 5 V pull-up, no inversion */
    PORTMUX.CTRLB = 0; /* USART0 default: PB2 TX, PB3 RX; no SPI/TWI */
    PORTB.PIN3CTRL=PORT_PULLUPEN_bm|PORT_INVEN_bm; /* inverted collector */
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
static void uart_poll(void)
{
    if (USART0.STATUS&USART_RXCIF_bm) {
        uint8_t status=USART0.RXDATAH;
        uint8_t b=USART0.RXDATAL;
        if (status&(USART_FERR_bm|USART_PERR_bm|USART_BUFOVF_bm)) u_rx=0;
        else uart_rx_byte(b);
    }
    if (u_pos<UART_SIZE && (USART0.STATUS&USART_DREIF_bm))
        USART0.TXDATAL=u_frame[u_pos++];
}
static void uart_wait(void)
{
    /* Expire incomplete commands after one full idle wait (~10–20ms). */
    if (u_rx_age) u_rx=0;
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
    if (target!=u_last_target) u_pending|=8U;
    if (fault!=u_last_fault) u_pending|=16U;
    if (duty!=u_last_duty) u_pending|=32U;
    u_last_mode=mode; u_last_target=target; u_last_fault=fault; u_last_duty=duty;
    if (u_pos<UART_SIZE) return; /* keep events until next free packet */
    if (!u_pending && (uint16_t)(u_tick-u_last_sent)<UART_SAMPLE_LOOPS) return;
    u_frame[0]=0xa5; u_frame[1]=0x5b;
    uart_word(2,u_seq++); uart_word(4,u_tick);
    uart_word(6,u_mv); uart_word(8,target); uart_word(10,duty);
    uart_word(12,u_raw); uart_word(14,u_ntc); uart_word(16,u_current);
    uart_word(18,u_min); uart_word(20,u_min==UINT16_MAX?UINT16_MAX:u_max);
    u_frame[22]=mode; u_frame[23]=fault;
    u_frame[24]=u_pending; u_frame[25]=settled;
    uart_word(26,u_vdd); uart_word(28,u_ref);
    u_frame[30]=ADC_CALIBRATED|56U|(u_remote?64U:0U); /* bit5 RX capability, bit6 leased */
    uint8_t crc=0;
    for(uint8_t i=2;i<UART_SIZE-1;i++) crc=uart_crc(crc,u_frame[i]);
    u_frame[UART_SIZE-1]=crc;
    u_pending=0; u_last_sent=u_tick;
    u_min=UINT16_MAX; u_max=0; u_pos=0;
}

#endif
