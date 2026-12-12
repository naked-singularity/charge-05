/* Optional SSD1306 128x32 bench UI. No framebuffer, heap, printf or I2C ISR.
 * Included only in the AVR build of s72.c. TCB0 provides a 1ms diagnostic clock.
 * All OLED failures disable UI until reset; control/OVP never wait on the bus.
 */
#ifndef OLED_ADDR
#define OLED_ADDR 0x3c
#endif
#if OLED_ADDR != 0x3c && OLED_ADDR != 0x3d
#error "OLED_ADDR is a 7-bit SSD1306 address"
#endif
#include <avr/pgmspace.h>
#include <avr/interrupt.h>
#include <string.h>

/* 1ms clock: elapsed differences are valid across wrap; no interval
 * between main-loop calls should reach 65.5s. Display elapsed in 0.1s. */
static volatile uint16_t clock_ms;
ISR(TCB0_INT_vect) { TCB0.INTFLAGS=TCB_CAPT_bm; ++clock_ms; }
static uint16_t now_ms(void)
{
    uint8_t status=SREG; cli();
    uint16_t n=clock_ms; SREG=status; return n;
}
enum { MV,TARGET,DUTY,RAW,GATE,ADJ,MIN,MAX,EMIN,EMAX,
       CHANGES,OUTSIDE,SAMPLES,HOLD,STEP,REC,LIM,
       ERR,PCT,CALC,FREE,PP,DROP,OVER,HOLDPC,NONE };
static struct {
    union {
        struct {
            uint16_t mv,target,duty,raw,gate,adj,min,max,emin,emax;
            uint16_t changes,outside,samples,hold,step_duty,duration,lim;
        };
        uint16_t v[17];
    };
    uint16_t prev_ms;
    uint8_t page,mode,prev_hold,prev_limit,active,fault,bad_adc;
    uint8_t sense_tick,sense_select,btn,debounce,initialized;
} diag;
static __attribute__((noinline)) void diag_update(uint16_t mv,uint16_t target,
                        uint16_t duty,uint16_t old,uint8_t mode,uint8_t settled)
{
    uint16_t n=now_ms();
    uint16_t error=voltage_error(target,mv);
    uint8_t h=target && settled>=SETTLE_TICKS && error<=EXIT_MV;
    uint8_t limit=mode==LED_LIMIT;
    if (!diag.initialized || target!=diag.target) {
        diag.min=diag.max=diag.emin=diag.emax=mv;
        diag.changes=diag.outside=diag.samples=diag.hold=0;
        diag.duration=diag.lim=diag.step_duty=0;
        diag.prev_ms=n;
        diag.initialized=1; diag.active=!!target; diag.page=0;
    } else if ((diag.prev_hold && !h) || (limit && !diag.prev_limit)) {
        if (!diag.active) {
            diag.emin=diag.emax=mv; diag.duration=0; diag.active=1;
        }
        diag.page=3;
    }
    if(mv<diag.min) diag.min=mv;
    if(mv>diag.max) diag.max=mv;
    if(diag.active) {
        if(mv<diag.emin) diag.emin=mv;
        if(mv>diag.emax) diag.emax=mv;
    }
    /* Count wall-clock deciseconds; main loop executes much faster.
       Interval edges are quantized to about 100ms. */
    if((uint16_t)(n-diag.prev_ms)>=100U) {
        diag.prev_ms+=100U;
        if(diag.active && diag.duration<9999) ++diag.duration;
        if(limit && diag.lim<9999) ++diag.lim;
    }
    if(h) diag.active=0;
    if(duty!=old) {
        diag.step_duty=(uint16_t)(duty-old);
        if(diag.changes<65535U) ++diag.changes;
    }
    /* Keep ratio multiplication in 16 bits. Approximate recent fraction. */
    if(diag.samples>=600U) {
        diag.samples>>=1; diag.hold>>=1; diag.outside>>=1;
    }
    ++diag.samples;
    if(h) ++diag.hold;
    if(target && error>EXIT_MV) ++diag.outside;
    diag.mv=mv; diag.target=target; diag.duty=duty; diag.mode=mode;
    diag.prev_hold=h; diag.prev_limit=limit;
}
/* Packed 3x5 glyphs, expanded to 5x7 at transmit time. */
static const uint16_t font[59] PROGMEM={
    ['0'-' ']=0x7e3f,
    ['1'-' ']=0x43f2,
    ['2'-' ']=0x5ebd,
    ['3'-' ']=0x7eb5,
    ['4'-' ']=0x7c87,
    ['5'-' ']=0x76b7,
    ['6'-' ']=0x76bf,
    ['7'-' ']=0xfa1,
    ['8'-' ']=0x7ebf,
    ['9'-' ']=0x7eb7,
    ['A'-' ']=0x78be,
    ['B'-' ']=0x2abf,
    ['C'-' ']=0x463f,
    ['D'-' ']=0x3a3f,
    ['E'-' ']=0x46bf,
    ['F'-' ']=0x4bf,
    ['G'-' ']=0x763f,
    ['H'-' ']=0x7c9f,
    ['I'-' ']=0x47f1,
    ['J'-' ']=0x7e18,
    ['K'-' ']=0x6c9f,
    ['L'-' ']=0x421f,
    ['M'-' ']=0x7cdf,
    ['N'-' ']=0x7ddf,
    ['O'-' ']=0x7e3f,
    ['P'-' ']=0x1cbf,
    ['Q'-' ']=0x7d2f,
    ['R'-' ']=0x68bf,
    ['S'-' ']=0x76b7,
    ['T'-' ']=0x7e1,
    ['U'-' ']=0x7e1f,
    ['V'-' ']=0x3e0f,
    ['W'-' ']=0x7d9f,
    ['X'-' ']=0x6c9b,
    ['Y'-' ']=0xf83,
    ['Z'-' ']=0x4eb9,
    ['+'-' ']=0x11c4,
    ['-'-' ']=0x1084,
    ['.'-' ']=0x200,
    ['/'-' ']=0xc98,
    ['%'-' ']=0x4c99,
};
/* Two fixed fields per line: four-character label and five-character value.
 * Layouts and labels are in flash. One generic integer formatter. */
enum { STATE=NONE+1, EVENT, FAULT };
static const char labels[][4] PROGMEM={
    "OUT ","SET ","PWM ","ADC ","GATE","ADJ ","MIN ","MAX ","LOW ","HIGH",
    "CORR","OUT ","N   ","HOLD","STEP","REC ","LIM ","ERR ","PWM%","CALC",
    "FREE","P-P ","DROP","OVER","HOLD"
};
static const uint8_t layouts[][2] PROGMEM={
    {MV,TARGET},{ERR,PCT},{GATE,ADJ},{RAW,STATE},
    {GATE,CALC},{ADJ,NONE},{DUTY,FREE},{STEP,NONE},
    {MIN,MAX},{PP,CHANGES},{OUTSIDE,SAMPLES},{HOLDPC,NONE},
    {EMIN,EMAX},{DROP,OVER},{REC,LIM},{DUTY,EVENT},
    {FAULT,NONE},{MV,NONE},{TARGET,DUTY},{NONE,NONE}
};
static char row[21];
static uint16_t field(uint8_t id)
{
    if(id<=LIM) return diag.v[id];
    switch(id) {
    case ERR: return (uint16_t)(diag.mv-diag.target);
    case PCT: return (uint16_t)((diag.duty*125UL+256)>>9);
    case CALC: return (uint16_t)((diag.duty*(VREF_MV*GATE_PULLDOWN_KOHM/
                             (10UL+GATE_PULLDOWN_KOHM))+2048)>>12);
    case FREE: return COUNTS-diag.duty;
    case PP: return diag.max-diag.min;
    case DROP: return diag.target>diag.emin?diag.target-diag.emin:0;
    case OVER: return diag.emax>diag.target?diag.emax-diag.target:0;
    default: return diag.samples?diag.hold*100U/diag.samples:0;
    }
}
static const char modes[][7] PROGMEM={
    "IDLE  ","RAISE ","HOLD  ","LIMIT ","OVERV ","LOW   ","MANUAL","LOWER "
};
static void format(uint8_t id,char *dst)
{
    if(id==NONE) return;
    if(id==STATE) {
        uint8_t m=diag.mode;
        if(m==LED_REGULATING && diag.mv>diag.target) m=7;
        memcpy_P(dst,modes[m],6); return;
    }
    if(id==EVENT) {
        memcpy_P(dst,diag.active?PSTR("ACTIVE"):PSTR("DONE  "),6); return;
    }
    if(id==FAULT) {
        memcpy_P(dst,PSTR("FAULT "),6);
        memcpy_P(dst+6,diag.fault==1?PSTR("OVERVOLT  "):
                         diag.bad_adc?PSTR("ADC       "):PSTR("LOW/SENSOR"),10);
        return;
    }
    memcpy_P(dst,labels[id],4);
    uint16_t v=field(id);
    dst+=4;
    if((v==UINT16_MAX&&(id==MV||id==GATE||id==ADJ))||(id==ERR&&!diag.target)) {
        memset(dst,'-',5); return;
    }
    uint8_t sign=(id==ERR||id==STEP);
    if(sign) {
        *dst=(int16_t)v<0?'-':'+';
        if((int16_t)v<0) v=(uint16_t)-v;
    }
    for(uint8_t i=5;i>sign;) {
        --i;
        if(i==3&&(id==PCT||id==REC||id==LIM)) dst[i]='.';
        else { dst[i]='0'+v%10U; v/=10U; }
    }
}
static __attribute__((noinline)) void render(uint8_t line)
{
    memset(row,' ',sizeof(row));
    uint8_t idx=(diag.fault?4:diag.page)*4+line;
    if(idx==19) { memcpy_P(row,PSTR("PWM OFF - NO CUTOFF"),19); return; }
    if(diag.page==3 && !diag.target && !diag.fault) {
        if(!line) memcpy_P(row,PSTR("NO AUTO TARGET"),14);
        return;
    }
    format(pgm_read_byte(&layouts[idx][0]),row);
    format(pgm_read_byte(&layouts[idx][1]),row+11);
}
/* One short transaction chunk per loop; NACK/error/timeout disables OLED.
 * No retry loop, no unbounded wait. Last-resort bus disable releases outputs. */
static uint8_t display_ok, line_no, column, shown_page=255;
static __attribute__((noinline)) uint8_t wait_ack(void)
{
    for(uint16_t i=0;i<250;i++) {
        uint8_t st=TWI0.MSTATUS;
        if(st&(TWI_BUSERR_bm|TWI_ARBLOST_bm)) break;
        if(st&TWI_WIF_bm) {
            if(!(st&TWI_RXACK_bm)) return 1;
            break;
        }
        _delay_us(1);
    }
    TWI0.MCTRLB=TWI_MCMD_STOP_gc;
    TWI0.MCTRLA=0; display_ok=0;
    return 0;
}
static __attribute__((noinline)) uint8_t put(uint8_t b)
{
    TWI0.MDATA=b; return wait_ack();
}
static __attribute__((noinline)) uint8_t start(uint8_t control)
{
    if(!display_ok) return 0;
    /* STOP from preceding chunk must finish before START. */
    uint16_t i=250;
    while((TWI0.MSTATUS&TWI_BUSSTATE_gm)!=TWI_BUSSTATE_IDLE_gc) {
        if(!--i) { TWI0.MCTRLA=0; display_ok=0; return 0; }
        _delay_us(1);
    }
    TWI0.MADDR=OLED_ADDR<<1;
    return wait_ack() && put(control);
}
static void stop(void) { TWI0.MCTRLB=TWI_MCMD_STOP_gc; }
static const uint8_t setup[] PROGMEM={
    0xae,0xd5,0x80,0xa8,31,0xd3,0,0x40,0x8d,0x14,
    0x20,0x02,0xa1,0xc8,0xda,0x02,0x81,0x7f,0xd9,0xf1,
    0xdb,0x40,0xa4,0xa6,0xaf
};
static void oled_init(void)
{
    diag.mv=diag.gate=diag.adj=UINT16_MAX;
    PORTA.DIRCLR=PIN4_bm|PIN5_bm|PIN6_bm;
    PORTA.PIN4CTRL=PORT_ISC_INPUT_DISABLE_gc;
    PORTA.PIN5CTRL=PORT_ISC_INPUT_DISABLE_gc;
    PORTA.PIN6CTRL=PORT_PULLUPEN_bm;
    PORTB.DIRCLR=PIN0_bm|PIN1_bm;
    /* External/module pullups, not MCU internal pullups. */
    TWI0.MBAUD=(uint8_t)(F_CPU/200000UL-5);
    TWI0.MCTRLA=TWI_ENABLE_bm;
    TWI0.MSTATUS=TWI_BUSSTATE_IDLE_gc;
    TCB0.CTRLB=TCB_CNTMODE_INT_gc;
    TCB0.CCMP=(uint16_t)(F_CPU/2000UL-1);
    TCB0.INTFLAGS=TCB_CAPT_bm;
    TCB0.INTCTRL=TCB_CAPT_bm;
    TCB0.CTRLA=TCB_CLKSEL_CLKDIV2_gc|TCB_ENABLE_bm;
    sei();
    /* Initial configuration performed at PWM=0. */
    display_ok=1;
    if(start(0)) {
        for(uint8_t i=0;i<sizeof(setup);i++) if(!put(pgm_read_byte(setup+i))) return;
        stop();
    }
}
static __attribute__((noinline)) void chunk(void)
{
    uint8_t page=diag.fault?4:diag.page;
    if(shown_page!=page) { shown_page=page; line_no=column=0; }
    if(!column) render(line_no);
    uint8_t x=column*6;
    if(!start(0)) return;
    if(!put(0xb0|line_no)||!put(x&15)||!put(0x10|(x>>4))) return;
    stop();
    if(!start(0x40)) return;
    /* Three chars = 18 bytes; at 100kHz around 2.4ms incl commands. */
    for(uint8_t k=0;k<3;k++) {
        uint8_t c=(uint8_t)row[column++];
        if(c<32||c>90) c=32;
        uint16_t g=pgm_read_word(&font[c-32]);
        for(uint8_t i=0;i<3;i++) {
            uint8_t b=g&31U; g>>=5;
            b=(b&1U)|((b&31U)<<1)|((b&16U)<<2);
            if(!put(b)) return;
            if(i!=1&&!put(b)) return;
        }
        if(!put(0)) return;
    }
    if(column==21) {
        if(!put(0)||!put(0)) return; /* clear last 2 pixels */
        column=0; line_no=(line_no+1)&3;
    }
    stop();
}
static void oled_tick(void)
{
    uint16_t n=now_ms();
    uint8_t pressed=!(PORTA.IN&PIN6_bm);
    if(pressed!=diag.btn) {
        if(++diag.debounce>=3) {
            diag.debounce=0; diag.btn=pressed;
            if(pressed && !diag.fault) diag.page=(diag.page+1)&3;
        }
    } else diag.debounce=0;
    if(display_ok) chunk();
    /* Retain the original ~10ms delay including UI work, with measured clock.
     * At most one short transfer before the next VOUT/fault check. */
    while((uint16_t)(now_ms()-n)<=10U) {}
}
