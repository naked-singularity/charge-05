/* Independent diagnostic prototype v2: timer-started ADC, ISR ring, UART TX.
 * NOT qualified for wiring or transient measurement until timing verified.
 * Wire v1 unchanged: A5 5A, version, channel, seq LE, tick LE,
 * period LE, count, count x ADC u16 LE, CRC16/CCITT-FALSE LE.
 */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/cpufunc.h>
#include <stdint.h>

#define RING_SIZE 16u
#define RING_MASK (RING_SIZE - 1u)
#define SAMPLE_COUNT 4u
#define CHANNEL_COUNT 2u
static const uint8_t channels[CHANNEL_COUNT] = {1u, 2u};
static volatile uint8_t next_channel;
typedef struct { uint16_t value; uint32_t slot; uint8_t channel; } sample_t;
static volatile sample_t ring[RING_SIZE];
static volatile uint8_t head, tail, busy;
static volatile uint32_t slot_counter;
static volatile uint32_t conversion_slot;
static volatile uint8_t conversion_channel;
static volatile uint16_t missed;
static uint16_t sequence;
static uint16_t crc;

ISR(TCB0_INT_vect) {
    ++slot_counter;
    if (!busy && (uint8_t)((head + 1u) & RING_MASK) != tail) {
        busy = 1;
        conversion_slot = slot_counter;
        conversion_channel = channels[next_channel];
        ADC0.MUXPOS = conversion_channel;
        next_channel ^= 1u;
        ADC0.INTFLAGS = ADC_RESRDY_bm;
        ADC0.COMMAND = ADC_STCONV_bm;
    } else if (missed != 0xffffu) {
        ++missed;
    }
    TCB0.INTFLAGS = TCB_CAPT_bm;
}
ISR(ADC0_RESRDY_vect) {
    /* Timestamp identifies timer slot initiating conversion, not ADC aperture. */
    ring[head].value = ADC0.RES;
    ring[head].slot = conversion_slot;
    ring[head].channel = conversion_channel;
    head = (uint8_t)((head + 1u) & RING_MASK);
    busy = 0;
    ADC0.INTFLAGS = ADC_RESRDY_bm;
}
static void tx(uint8_t v) {
    while (!(USART0.STATUS & USART_DREIF_bm)) {}
    USART0.TXDATAL = v;
}
static void data(uint8_t v) {
    crc ^= (uint16_t)v << 8;
    for (uint8_t i = 0; i < 8; ++i)
        crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    tx(v);
}
static void word(uint16_t v) { data((uint8_t)v); data((uint8_t)(v >> 8)); }
static void dword(uint32_t v) { word((uint16_t)v); word((uint16_t)(v >> 16)); }
static uint8_t pop(sample_t *s) {
    uint8_t got = 0;
    cli();
    if (tail != head) {
        s->value = ring[tail].value;
        s->slot = ring[tail].slot;
        s->channel = ring[tail].channel;
        tail = (uint8_t)((tail + 1u) & RING_MASK);
        got = 1;
    }
    sei();
    return got;
}
int main(void) {
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
    PORTMUX.CTRLB = 0; /* USART0 default TXD on PB2, SOIC-14 pin 7. */
    USART0.CTRLB = 0;
    PORTB.DIRCLR = PIN2_bm; /* DS80000956: TX open-drain pin remains input. */
    PORTB.OUTCLR = PIN2_bm;
    PORTB.PIN2CTRL = 0; /* Never enable a 5V pull-up. */
    USART0.CTRLA = 0;
    USART0.CTRLC = USART_CHSIZE_8BIT_gc;
    USART0.BAUD = 80; /* 1 Mbaud nominal at F_CPU=20MHz. */
    USART0.CTRLB = USART_ODME_bm; /* ODME before TXEN: ATtiny404 erratum. */
    USART0.CTRLB = USART_ODME_bm | USART_TXEN_bm;
    ADC0.CTRLC = ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
    ADC0.MUXPOS = channels[0];
    ADC0.INTCTRL = ADC_RESRDY_bm;
    ADC0.CTRLA = ADC_ENABLE_bm;
    TCB0.CCMP = 1999; /* 10 kHz nominal at 20 MHz */
    TCB0.CTRLB = TCB_CNTMODE_INT_gc;
    TCB0.INTCTRL = TCB_CAPT_bm;
    TCB0.CTRLA = TCB_ENABLE_bm | TCB_CLKSEL_CLKDIV1_gc;
    sei();
    for (;;) {
        /* Two interleaved channels, 4 values each per block. Preserve
         * slot/channel metadata; split packets on missing sample slots. */
        sample_t samples[CHANNEL_COUNT][SAMPLE_COUNT];
        uint8_t counts[CHANNEL_COUNT] = {0, 0};
        while (counts[0] < SAMPLE_COUNT || counts[1] < SAMPLE_COUNT) {
            sample_t s;
            if (!pop(&s)) continue;
            uint8_t ch = (s.channel == channels[0]) ? 0 : 1;
            if (counts[ch] < SAMPLE_COUNT)
                samples[ch][counts[ch]++] = s;
        }
        for (uint8_t ch = 0; ch < CHANNEL_COUNT; ++ch) {
            uint8_t start = 0;
            while (start < SAMPLE_COUNT) {
                uint8_t end = start + 1u;
                while (end < SAMPLE_COUNT &&
                       samples[ch][end].slot == samples[ch][end - 1u].slot + CHANNEL_COUNT)
                    ++end;
                tx(0xa5); tx(0x5a); crc = 0xffff;
                data(1); data(channels[ch]); word(sequence++);
                dword(samples[ch][start].slot);
                word(CHANNEL_COUNT); data(end - start);
                for (uint8_t i = start; i < end; ++i)
                    word(samples[ch][i].value);
                tx((uint8_t)crc); tx((uint8_t)(crc >> 8));
                start = end;
            }
        }
    }
}
