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
/* 5x7 fixed glyphs, ASCII space..Z. Only characters used by UI populated.
 * Stored in flash, not RAM. */
static const uint8_t font[59][5] PROGMEM={
    [' '-' ']={0,0,0,0,0}, ['%' - ' ']={0x23,0x13,0x08,0x64,0x62},
    ['+'-' ']={8,8,62,8,8}, ['-'-' ']={8,8,8,8,8},
    ['.'-' ']={0,0x60,0x60,0,0}, ['/'-' ']={0x20,0x10,8,4,2},
    ['0'-' ']={0x3e,0x51,0x49,0x45,0x3e},
    ['1'-' ']={0,0x42,0x7f,0x40,0}, ['2'-' ']={0x42,0x61,0x51,0x49,0x46},
    ['3'-' ']={0x21,0x41,0x45,0x4b,0x31}, ['4'-' ']={0x18,0x14,0x12,0x7f,0x10},
    ['5'-' ']={0x27,0x45,0x45,0x45,0x39}, ['6'-' ']={0x3c,0x4a,0x49,0x49,0x30},
    ['7'-' ']={1,0x71,9,5,3}, ['8'-' ']={0x36,0x49,0x49,0x49,0x36},
    ['9'-' ']={6,0x49,0x49,0x29,0x1e}, [':'-' ']={0,0x36,0x36,0,0},
    ['A'-' ']={0x7e,0x11,0x11,0x11,0x7e}, ['B'-' ']={0x7f,0x49,0x49,0x49,0x36},
    ['C'-' ']={0x3e,0x41,0x41,0x41,0x22}, ['D'-' ']={0x7f,0x41,0x41,0x22,0x1c},
    ['E'-' ']={0x7f,0x49,0x49,0x49,0x41}, ['F'-' ']={0x7f,9,9,9,1},
    ['G'-' ']={0x3e,0x41,0x49,0x49,0x7a}, ['H'-' ']={0x7f,8,8,8,0x7f},
    ['I'-' ']={0,0x41,0x7f,0x41,0}, ['J'-' ']={0x20,0x40,0x41,0x3f,1},
    ['K'-' ']={0x7f,8,0x14,0x22,0x41}, ['L'-' ']={0x7f,0x40,0x40,0x40,0x40},
    ['M'-' ']={0x7f,2,0x0c,2,0x7f}, ['N'-' ']={0x7f,4,8,0x10,0x7f},
    ['O'-' ']={0x3e,0x41,0x41,0x41,0x3e}, ['P'-' ']={0x7f,9,9,9,6},
    ['Q'-' ']={0x3e,0x41,0x51,0x21,0x5e}, ['R'-' ']={0x7f,9,0x19,0x29,0x46},
    ['S'-' ']={0x46,0x49,0x49,0x49,0x31}, ['T'-' ']={1,1,0x7f,1,1},
    ['U'-' ']={0x3f,0x40,0x40,0x40,0x3f}, ['V'-' ']={0x1f,0x20,0x40,0x20,0x1f},
    ['W'-' ']={0x3f,0x40,0x38,0x40,0x3f}, ['X'-' ']={0x63,0x14,8,0x14,0x63},
    ['Y'-' ']={7,8,0x70,8,7}, ['Z'-' ']={0x61,0x51,0x49,0x45,0x43}
};
/* Fixed-width field templates. # digit, ~ sign, . decimal separator.
 * Generic formatter avoids a large per-page drawing program. */
typedef struct { char text[22]; uint8_t a,b; } Layout;
static const Layout layouts[] PROGMEM={
    {"OUT##### SET##### MV",MV,TARGET},
    {"ERR~#### PWM###.#%",ERR,PCT},
    {"G#### ADJ#### MV",GATE,ADJ},
    {"ADC#####",RAW,NONE},
    {"GATE#### CALC#### MV",GATE,CALC},
    {"ADJ #### MV",ADJ,NONE},
    {"PWM ####/4096",DUTY,NONE},
    {"STEP~#### FREE####",STEP,FREE},
    {"MIN##### MAX#####",MIN,MAX},
    {"P-P##### MV",PP,NONE},
    {"CORR##### OUT#####",CHANGES,OUTSIDE},
    {"HOLD###% N#####",HOLDPC,SAMPLES},
    {"LOW##### HIGH#####",EMIN,EMAX},
    {"DROP#### OVER####",DROP,OVER},
    {"REC###.#S",REC,NONE},
    {"LIM###.#S PWM####",LIM,DUTY},
    {"FAULT",NONE,NONE},
    {"LAST OUT##### MV",MV,NONE},
    {"SET##### PWM####",TARGET,DUTY},
    {"PWM OFF - NO CUTOFF",NONE,NONE}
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
    "IDLE","RAISE","HOLD","LIMIT","OVERV","LOW","MANUAL","LOWER"
};
static __attribute__((noinline)) void render(uint8_t line)
{
    uint8_t idx=(diag.fault?4:diag.page)*4+line;
    memcpy_P(row,layouts[idx].text,sizeof(row));
    uint8_t id=pgm_read_byte(&layouts[idx].a);
    for(uint8_t i=0;i<sizeof(row);i++) {
        char c=row[i];
        if(!c) { row[i]=' '; continue; }
        if(c!='#' && c!='~') continue;
        uint16_t v=field(id);
        uint8_t invalid=(v==UINT16_MAX && (id==MV||id==GATE||id==ADJ)) ||
                        (id==ERR&&!diag.target);
        if(c=='~') {
            if(invalid) row[i]='-';
            else if((int16_t)v<0) {row[i]='-'; v=(uint16_t)-v;}
            else row[i]='+';
            ++i;
        }
        uint8_t end=i;
        while(end<sizeof(row)&&(row[end]=='#'||row[end]=='.')) ++end;
        for(uint8_t j=end;j>i;) {
            --j;
            if(row[j]!='#') continue;
            row[j]=invalid?'-':(char)('0'+v%10U);
            v/=10U;
        }
        i=end-1; id=pgm_read_byte(&layouts[idx].b);
    }
    if(idx==3) {
        uint8_t m=diag.mode;
        if(m==LED_REGULATING && diag.mv>diag.target) m=7;
        memcpy_P(row+9,modes[m],6);
    } else if(idx==14) {
        memcpy_P(row+10,diag.active?PSTR("ACTIVE"):PSTR("DONE  "),6);
    } else if(idx==16) {
        const char *p=diag.fault==1?PSTR("OVERVOLT  "):
                     diag.bad_adc?PSTR("ADC       "):PSTR("LOW/SENSOR");
        memcpy_P(row+6,p,10);
    }
    if(diag.page==3 && !diag.target && !diag.fault) {
        memset(row,' ',sizeof(row));
        if(!line) memcpy_P(row,PSTR("NO AUTO TARGET"),14);
    }
    for(uint8_t i=0;i<sizeof(row);i++) if(!row[i]) row[i]=' ';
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
        for(uint8_t i=0;i<5;i++) if(!put(pgm_read_byte(&font[c-32][i]))) return;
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
