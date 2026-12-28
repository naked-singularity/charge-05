/* Independent read-only acquisition prototype. NOT qualified for DUT wiring.
 * Wire: A5 5A, version, channel, seq LE, tick LE, period LE, count,
 * count x ADC code LE, CRC16/CCITT-FALSE LE over header+samples.
 * Timer tick is a nominal sample-slot counter, not calibrated wall time.
 */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/cpufunc.h>
#include <stdint.h>

#define SAMPLE_COUNT 8u
#define ADC_CHANNEL 1u /* PA1 AIN1; verify package pin and source before wiring */
static volatile uint8_t pending;
static volatile uint16_t missed;
static uint16_t sequence;
static uint32_t tick;
static uint16_t crc;

ISR(TCB0_INT_vect) {
    if (pending != 255) ++pending;
    else ++missed;
    TCB0.INTFLAGS = TCB_CAPT_bm;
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
static uint16_t adc_read(void) {
    ADC0.INTFLAGS = ADC_RESRDY_bm;
    ADC0.COMMAND = ADC_STCONV_bm;
    while (!(ADC0.INTFLAGS & ADC_RESRDY_bm)) {}
    return ADC0.RES;
}
int main(void) {
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
    /* USART default TX route PA6: verify physical SOIC pin before wiring. */
    PORTA.DIRSET = PIN6_bm;
    USART0.BAUD = 80; /* 20 MHz / (16 * 1 Mbaud) with fractional divisor */
    USART0.CTRLB = USART_TXEN_bm;
    ADC0.CTRLC = ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
    ADC0.MUXPOS = ADC_CHANNEL;
    ADC0.CTRLA = ADC_ENABLE_bm;
    /* 20 MHz / (1999+1) = 10 kHz slot frequency. */
    TCB0.CCMP = 1999;
    TCB0.CTRLB = TCB_CNTMODE_INT_gc;
    TCB0.INTCTRL = TCB_CAPT_bm;
    TCB0.CTRLA = TCB_ENABLE_bm | TCB_CLKSEL_CLKDIV1_gc;
    sei();
    for (;;) {
        uint16_t samples[SAMPLE_COUNT];
        for (uint8_t i = 0; i < SAMPLE_COUNT; ++i) {
            while (!pending) {}
            cli(); --pending; sei();
            samples[i] = adc_read();
            ++tick;
        }
        /* No silent fake timestamp continuity on missed slots: report
         * missed count in later protocol revision before hardware qualification. */
        tx(0xa5); tx(0x5a); crc = 0xffff;
        data(1); data(ADC_CHANNEL); word(sequence++);
        word((uint16_t)(tick - SAMPLE_COUNT));
        word((uint16_t)((tick - SAMPLE_COUNT) >> 16));
        word(1); data(SAMPLE_COUNT);
        for (uint8_t i = 0; i < SAMPLE_COUNT; ++i) word(samples[i]);
        tx((uint8_t)crc); tx((uint8_t)(crc >> 8));
    }
}
