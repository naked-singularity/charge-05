/*
 * Charge-05 Rev.2 FB bench, NOT charger firmware.
 * ATtiny404 bare metal, internal 16/20 MHz oscillator (match F_CPU to fuse).
 * PB3=WO0 alternate, PB0=button to GND, PB1=LED active high.
 * PA1=optional UART TX 9600 8N1. PA0=UPDI unchanged.
 * Intended ONLY for LM258 voltage servo: decreasing duty increases VOUT.
 * Do not use directly with C945 or gate-only variant (opposite polarity).
 * No battery, physical current/voltage limit required. No ADC protection.
 */
#ifndef F_CPU
#define F_CPU 20000000UL
#endif
#include <avr/io.h>
#include <avr/cpufunc.h>
#include <util/delay.h>
#include <stdint.h>

#define PWM_COUNTS 4096u
#define BTN PIN0_bm
#define LED PIN1_bm
#define PWM PIN3_bm

static uint8_t duty = 100;

static void tx(char c) {
    while (!(USART0.STATUS & USART_DREIF_bm)) {}
    USART0.TXDATAL = c;
}
static void report(void) {
    tx('D'); tx('=');
    tx((char)('0' + duty / 100));
    tx((char)('0' + duty / 10 % 10));
    tx((char)('0' + duty % 10));
    tx('%'); tx('\r'); tx('\n');
}
static void set_duty(uint8_t d) {
    duty = d;
    // 4096 > PER: true static HIGH; 0: true static LOW.
    TCA0.SINGLE.CMP0BUF = (uint16_t)(((uint32_t)d * PWM_COUNTS + 50) / 100);
    if (d == 100) PORTB.OUTCLR = LED;
    else PORTB.OUTSET = LED;
    report();
}
static uint8_t next_duty(uint8_t d) {
    if (d > 20) return d - 5;
    if (d > 0) return d - 1;
    return 0; // no automatic wrap
}
int main(void) {
    // GPIO safe command before timer configuration. Pull-up is external.
    PORTB.OUTSET = PWM;
    PORTB.OUTCLR = LED;
    PORTB.DIRSET = PWM | LED;
    PORTB.DIRCLR = BTN;
    PORTB.PIN0CTRL = PORT_PULLUPEN_bm;
    // Assumes OSC20M selected, no external clock; match F_CPU to oscillator fuse.
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
    // USART0 alternate TX PA1; no RX needed.
    PORTMUX.CTRLB |= 0x01;
    PORTA.OUTSET = PIN1_bm;
    PORTA.DIRSET = PIN1_bm;
    USART0.BAUD = (uint16_t)((4UL * F_CPU + 4800UL) / 9600UL);
    USART0.CTRLC = USART_CHSIZE_8BIT_gc;
    USART0.CTRLB = USART_TXEN_bm;
    // WO0 alternate PB3; reset-default normal mode, no interrupts.
    TCA0.SINGLE.CTRLA = 0;
    TCA0.SINGLE.CTRLD = 0;
    PORTMUX.CTRLC |= 0x01;
    TCA0.SINGLE.PER = PWM_COUNTS - 1;
    TCA0.SINGLE.CMP0 = PWM_COUNTS;
    TCA0.SINGLE.CTRLB = TCA_SINGLE_CMP0EN_bm | TCA_SINGLE_WGMODE_SINGLESLOPE_gc;
    TCA0.SINGLE.CTRLA = TCA_SINGLE_CLKSEL_DIV1_gc | TCA_SINGLE_ENABLE_bm;
    report();
    _delay_ms(500);
    // Ignore a button held at boot until it is released.
    while (!(PORTB.IN & BTN)) _delay_ms(20);
    for (;;) {
        if (PORTB.IN & BTN) { _delay_ms(20); continue; }
        _delay_ms(30);
        if (PORTB.IN & BTN) continue;
        uint8_t ticks = 0;
        while (!(PORTB.IN & BTN) && ticks < 50) {
            _delay_ms(20);
            ++ticks;
        }
        if (ticks >= 50) {
            set_duty(100);
            while (!(PORTB.IN & BTN)) _delay_ms(20);
        } else {
            set_duty(next_duty(duty));
        }
        // Wait for stable release, never repeat while held.
        do {
            while (!(PORTB.IN & BTN)) _delay_ms(20);
            _delay_ms(30);
        } while (!(PORTB.IN & BTN));
    }
}
