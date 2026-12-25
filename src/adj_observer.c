// ATtiny404 20 MHz oscillator, no prescaler. Passive observer only.
#if F_CPU != 20000000UL
#error Expected 20 MHz
#endif
#include <avr/io.h>
#include <util/delay.h>
#ifdef ADJ_DIAG
static unsigned char crc;
#endif
#ifdef CV_ISOLATED
static unsigned target_mv=CV_TARGET_MV;
static void poll_set(void){
 static unsigned char state,hi,lo,check;
 while(USART0.STATUS & USART_RXCIF_bm){
  unsigned char flags=USART0.RXDATAH,x=USART0.RXDATAL;
  if(flags&(USART_FERR_bm|USART_BUFOVF_bm|USART_PERR_bm)){state=0;continue;}
  if(!state){if(x==0xa5){state=1;check=x;}continue;}
  if(state==3){
   if(check==x) target_mv=((unsigned)hi<<8)|lo;
   state=0;continue;
  }
  if(state++==1)hi=x;else lo=x;
  check^=x;
  for(unsigned char i=0;i<8;i++) check=(check&128)?(check<<1)^7:check<<1;
 }
}
#define POLL() poll_set()
#else
#define POLL() ((void)0)
#endif
static void tx(char c){
 POLL();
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
  while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){POLL();}
  if(i) sum+=ADC0.RES;
 }
 return (sum+8)/16;
}
int main(void){
 _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);
 ADC0.CTRLC=ADC_PRESC_DIV32_gc | ADC_REFSEL_VDDREF_gc;
 ADC0.SAMPCTRL=12;
 ADC0.CTRLA=ADC_ENABLE_bm;
#ifdef ADJ_DIAG
 USART0.BAUD=320;
#else
 USART0.BAUD=8333;
#endif // 9600
 USART0.CTRLB=USART_ODME_bm | USART_TXEN_bm;
 PORTB.DIRSET=PIN2_bm;
#ifdef CV_ISOLATED
 PORTB.PIN3CTRL=PORT_INVEN_bm;
 USART0.CTRLB|=USART_RXEN_bm;
 // Dummy RC fixture only. Never connect PB1 to the old gate.
 VREF.CTRLA=VREF_ADC0REFSEL_2V5_gc;
 VREF.CTRLB|=VREF_ADC0REFEN_bm;
 _delay_ms(2);
 PORTA.PIN2CTRL=PORTA.PIN3CTRL=PORT_ISC_INPUT_DISABLE_gc;
 PORTA.PIN7CTRL=PORT_ISC_INPUT_DISABLE_gc;
 PORTB.OUTCLR=PIN1_bm;
 TCA0.SINGLE.PER=4095;
 TCA0.SINGLE.CTRLB=TCA_SINGLE_WGMODE_SINGLESLOPE_gc|TCA_SINGLE_CMP1EN_bm;
 unsigned duty=0,ref=0;
#endif
 unsigned seq=0;
 while(1){
  unsigned channels[]={4,5,6,7,1};
#ifdef ADJ_DIAG
  unsigned v[5],lo=1023,hi=0,sum=0;
  ADC0.CTRLC=ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
  for(unsigned i=0;i<5;i++) v[i]=sample(channels[i]);
  ADC0.MUXPOS=7;
  for(unsigned i=0;i<65;i++){
   ADC0.INTFLAGS=ADC_RESRDY_bm;
   ADC0.COMMAND=ADC_STCONV_bm;
   while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){POLL();}
   unsigned x=ADC0.RES;
   if(i){sum+=x;if(x<lo)lo=x;if(x>hi)hi=x;}
  }
  v[3]=(sum+32u)/64;
  ADC0.CTRLC=ADC_PRESC_DIV32_gc | ADC_REFSEL_VDDREF_gc;
  unsigned slow=sample(7);
#ifdef CV_ISOLATED
  unsigned vs=sample(2),vn=sample(3),echo=target_mv;
  unsigned now=sample(ADC_MUXPOS_INTREF_gc);
  static unsigned long avg;
  if(now && now<1023){
   avg=avg?avg-(avg+16)/32+now:32UL*now;
   ref=(avg+16)/32;
   unsigned long requested=(((unsigned long)echo*ref+5)/11*220UL/183UL*11UL+CV_REF_MV/2)/CV_REF_MV;
   duty=requested>4096?4096:requested;
   if(!TCA0.SINGLE.CTRLA){
    TCA0.SINGLE.CMP1=duty;
    PORTB.DIRSET=PIN1_bm;
    TCA0.SINGLE.CTRLA=TCA_SINGLE_ENABLE_bm;
   }else TCA0.SINGLE.CMP1BUF=duty;
  }
#endif
  crc=0;tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(v[i]);}
  tx(',');number(lo);tx(',');number(hi);tx(',');number(slow);
#ifdef CV_ISOLATED
  tx(',');number(ref);tx(',');number(duty);tx(',');number(vs);tx(',');number(vn);tx(',');number(echo);
#endif
  unsigned check=crc;tx(',');number(check);tx('\n');
#else
  tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(sample(channels[i]));}
  tx('\n');
  _delay_ms(60);
#endif
 }
}
