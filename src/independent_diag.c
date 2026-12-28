/* Charge-05 independent diagnostic: 28ksps aggregate, fixed 14-slot scan.
 * Wire v3: A5 5A 03 seq:u16 tick:u32 dropped:u16 adc[14]:u16 CRC16.
 * Each 14-slot cycle is 500us nominal at 20MHz; slots are NOT simultaneous.
 * No physical ADC/baudwidth qualification; read-only measurements only.
 */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/cpufunc.h>
#include <stdint.h>

#define SLOTS 14u
/* 10 VS_PA7, 1 each V_CMD, ADJ_SENSE, GATE, VDD_MAIN; ACS stays on DUT MCU.
 * ADC MUXPOS corresponds to PA4/PA6/PA7/PA1/PA2 respectively.
 */
static const uint8_t mux[SLOTS] = {4,4,4,4,4,4,4,4,4,4,6,7,1,2};
static volatile uint16_t frames[2][SLOTS];
static volatile uint8_t state[2] = {1,0}; /* 0 free, 1 filling, 2 ready, 3 sending */
static volatile uint8_t active, index_slot, conversion_busy, conversion_index, cycle_bad;
static volatile uint8_t ready = 0xff;
static volatile uint32_t tick, frame_start[2];
static volatile uint16_t dropped, frame_dropped[2];
static uint16_t sequence, crc;

ISR(TCB0_INT_vect) {
    ++tick;
    if (!conversion_busy) {
        conversion_index = index_slot;
        /* MUX was preselected after previous conversion for settling. */
        ADC0.INTFLAGS = ADC_RESRDY_bm;
        conversion_busy = 1;
        ADC0.COMMAND = ADC_STCONV_bm;
    } else { cycle_bad = 1; }
    TCB0.INTFLAGS = TCB_CAPT_bm;
}
ISR(ADC0_RESRDY_vect) {
    uint8_t i = conversion_index;
    uint16_t value = ADC0.RES;
    if (i == 0 && state[active] == 0) state[active] = 1;
    if (i == 0 && state[active] == 1) frame_start[active] = tick;
    if (state[active] == 1) frames[active][i] = value;
    if (++index_slot == SLOTS) {
        index_slot = 0;
        if (state[active] == 1 && ready == 0xff && !cycle_bad) {
            state[active] = 2;
            frame_dropped[active] = dropped;
            dropped = 0;
            ready = active;
            active ^= 1u;
            if (state[active] == 0) state[active] = 1;
        } else if (dropped != 0xffffu) ++dropped;
        cycle_bad = 0;
    }
    ADC0.MUXPOS = mux[index_slot]; /* settle during the remaining timer interval */
    conversion_busy = 0;
    ADC0.INTFLAGS = ADC_RESRDY_bm;
}
static void tx(uint8_t v) {
    while (!(USART0.STATUS & USART_DREIF_bm)) {}
    USART0.TXDATAL = v;
}
static void data(uint8_t v) {
    crc ^= (uint16_t)v << 8;
    for (uint8_t i=0; i<8; ++i)
        crc = (crc & 0x8000) ? (uint16_t)((crc<<1)^0x1021) : (uint16_t)(crc<<1);
    tx(v);
}
static void word(uint16_t v) { data((uint8_t)v); data((uint8_t)(v>>8)); }
static void dword(uint32_t v) { word((uint16_t)v); word((uint16_t)(v>>16)); }
int main(void) {
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
    PORTMUX.CTRLB = 0;
    USART0.CTRLB = 0;
    PORTB.DIRCLR = PIN2_bm;
    PORTB.OUTCLR = PIN2_bm;
    PORTB.PIN2CTRL = 0;
    USART0.CTRLA = 0;
    USART0.CTRLC = USART_CHSIZE_8BIT_gc;
    USART0.BAUD = 80; /* 1 Mbaud at 20MHz, subject to clock verification */
    USART0.CTRLB = USART_ODME_bm;
    USART0.CTRLB = USART_ODME_bm | USART_TXEN_bm;
    ADC0.CTRLC = ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
    ADC0.MUXPOS = mux[0];
    ADC0.SAMPCTRL = 12; /* reuse existing S72 acquisition time; throughput must be verified */
    ADC0.INTCTRL = ADC_RESRDY_bm;
    ADC0.CTRLA = ADC_ENABLE_bm;
    TCB0.CCMP = 713; /* 20MHz/714 = 28011.2 samples/s nominal */
    TCB0.CTRLB = TCB_CNTMODE_INT_gc;
    TCB0.INTCTRL = TCB_CAPT_bm;
    TCB0.CTRLA = TCB_ENABLE_bm | TCB_CLKSEL_CLKDIV1_gc;
    sei();
    for (;;) {
        uint8_t b;
        cli();
        b = ready;
        if (b != 0xff) { ready = 0xff; state[b] = 3; }
        sei();
        if (b == 0xff) continue;
        uint32_t start = frame_start[b];
        uint16_t loss = frame_dropped[b];
        tx(0xa5); tx(0x5a); crc = 0xffff;
        data(3); word(sequence++); dword(start); word(loss);
        for (uint8_t i=0; i<SLOTS; ++i) word(frames[b][i]);
        tx((uint8_t)crc); tx((uint8_t)(crc>>8));
        cli(); state[b] = 0; sei();
    }
}
