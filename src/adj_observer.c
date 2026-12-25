// ATtiny404 20 MHz oscillator, no prescaler. Passive observer only.
#if F_CPU != 20000000UL
#error Expected 20 MHz
#endif
#include <avr/io.h>
#include <util/delay.h>
#ifdef ADJ_DIAG
static unsigned char crc;
#endif
static void tx(char c){
 while(!(USART0.STATUS & USART_DREIF_bm)){}
 USART0.TXDATAL=c;
#ifdef ADJ_DIAG
 crc^=c;
 for(unsigned char i=0;i<8;i++) crc=(crc&128)?(crc<<1)^7:crc<<1;
#endif
}
static void number(unsigned v){
 if(v>=10) number(v/10);
 tx('0'+v%10);
}
static unsigned sample(unsigned char ch){
 ADC0.MUXPOS=ch;
 unsigned sum=0;
 for(unsigned i=0;i<17;i++){
  ADC0.INTFLAGS=ADC_RESRDY_bm;
  ADC0.COMMAND=ADC_STCONV_bm;
  while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){}
  if(i) sum+=ADC0.RES;
 }
 return (sum+8)/16;
}
int main(void){
 _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
 ADC0.CTRLC=ADC_PRESC_DIV128_gc | ADC_REFSEL_VDDREF_gc;
 ADC0.SAMPCTRL=12;
 ADC0.CTRLA=ADC_ENABLE_bm;
#ifdef ADJ_DIAG
 USART0.BAUD=320;
#else
 USART0.BAUD=8333;
#endif // 9600
 USART0.CTRLB=USART_ODME_bm | USART_TXEN_bm;
 PORTB.DIRSET=PIN2_bm;
 unsigned seq=0;
 while(1){
  unsigned channels[]={4,5,6,7,1};
#ifdef ADJ_DIAG
  unsigned v[5],lo=1023,hi=0,sum=0;
  ADC0.CTRLC=ADC_PRESC_DIV32_gc | ADC_REFSEL_VDDREF_gc;
  for(unsigned i=0;i<5;i++) v[i]=sample(channels[i]);
  ADC0.MUXPOS=7;
  for(unsigned i=0;i<65;i++){
   ADC0.INTFLAGS=ADC_RESRDY_bm;
   ADC0.COMMAND=ADC_STCONV_bm;
   while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){}
   unsigned x=ADC0.RES;
   if(i){sum+=x;if(x<lo)lo=x;if(x>hi)hi=x;}
  }
  v[3]=(sum+32u)/64;
  ADC0.CTRLC=ADC_PRESC_DIV128_gc | ADC_REFSEL_VDDREF_gc;
  unsigned slow=sample(7);
  crc=0;tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(v[i]);}
  tx(',');number(lo);tx(',');number(hi);tx(',');number(slow);
  unsigned check=crc;tx(',');number(check);tx('\n');
#else
  tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(sample(channels[i]));}
  tx('\n');
  _delay_ms(60);
#endif
 }
}
