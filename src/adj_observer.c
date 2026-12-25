// ATtiny404 factory 20 MHz oscillator / 6. Passive observer only.
#if F_CPU != 3333333UL
#error Expected 20 MHz divided by six
#endif
#include <avr/io.h>
#include <util/delay.h>
static void tx(char c){
 while(!(USART0.STATUS & USART_DREIF_bm)){}
 USART0.TXDATAL=c;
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
 _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, CLKCTRL_PDIV_6X_gc | CLKCTRL_PEN_bm);
 ADC0.CTRLC=ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
 ADC0.SAMPCTRL=12;
 ADC0.CTRLA=ADC_ENABLE_bm;
 USART0.BAUD=1389; // 9600
 USART0.CTRLB=USART_ODME_bm | USART_TXEN_bm;
 PORTB.DIRSET=PIN2_bm;
 unsigned seq=0;
 while(1){
  unsigned channels[]={4,5,6,7,1};
  tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(sample(channels[i]));}
  tx('\n');
  _delay_ms(60);
 }
}
