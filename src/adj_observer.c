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
#ifdef CCCV_DUAL
// Separate experimental current command, in mA. 0xa6, hi, lo, CRC8;
// voltage command 0xa5 is preserved. No current-limit safety claim.
static unsigned cc_target_ma=0;
#endif
static void poll_set(void){
 static unsigned char state,hi,lo,check,command;
 while(USART0.STATUS & USART_RXCIF_bm){
  unsigned char flags=USART0.RXDATAH,x=USART0.RXDATAL;
  if(flags&(USART_FERR_bm|USART_BUFOVF_bm|USART_PERR_bm)){state=0;continue;}
  if(!state){
#ifdef CCCV_DUAL
   if(x==0xa5 || x==0xa6){command=x;state=1;check=x;}
#else
   if(x==0xa5){state=1;check=x;}
#endif
   continue;
  }
  if(state==3){
   if(check==x){
   unsigned value=((unsigned)hi<<8)|lo;
#ifdef CCCV_DUAL
   if(command==0xa6){if(value<=5000)cc_target_ma=value;}
   else
#endif

#ifdef CCCV_DUAL
   if(value>=10000 && value<=14200) target_mv=value;
#else
   target_mv=value;
#endif
   }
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
#ifdef CV_ISOLATED
// Diagnostic sweep only; restore all ADC settings before the next normal frame.
static unsigned convert(void){
 ADC0.INTFLAGS=ADC_RESRDY_bm;
 ADC0.COMMAND=ADC_STCONV_bm;
 while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){POLL();}
 return ADC0.RES;
}
struct cv_burst {
 unsigned values[8],ticks[8],lo,hi,sum;
 unsigned char mode;
};
static void cv_adc_burst(struct cv_burst *b){
 static unsigned char mode;
 unsigned char m=mode, ch=2, prev=2, discard=0, samp=0, phase=255;
 if(m<54){
  ch=2+m/27;
  unsigned char config=m%27;
  samp=(config/9==0)?0:(config/9==1)?12:31;
  prev=(config/3%3==0)?ch:(config/3%3==1)?7:5-ch;
  discard=(config%3==2)?3:config%3;
 }else{
  // Modes 54..69: PA2; 70..85: PA3, both at 0/12 sample cycles.
  // Keep existing modes stable for previously captured diagnostic logs.
  ch=m>=70?3:2;
  unsigned char offset=(m>=70)?m-70:m-54;
  phase=offset%8;
  samp=offset<8?0:12;
  prev=ch;
 }
 ADC0.CTRLC=ADC_PRESC_DIV16_gc|ADC_REFSEL_VDDREF_gc;
 ADC0.SAMPCTRL=samp;
 unsigned lo=1023, hi=0, sum=0;
 ADC0.MUXPOS=ch;
 (void)convert(); // establish same-channel initial condition
 for(unsigned char i=0;i<8;i++){
  if(prev!=ch){
   ADC0.MUXPOS=prev;
   (void)convert();
   ADC0.MUXPOS=ch;
  }
  for(unsigned char j=0;j<discard;j++) (void)convert();
  ADC0.INTFLAGS=ADC_RESRDY_bm;
  unsigned tick;
  if(phase!=255){
   // Arm near the first 128 timer ticks of the chosen 512-tick bin.
   // Timestamp is software trigger time, not the ADC aperture center.
   do { POLL(); tick=TCA0.SINGLE.CNT; }
   while((tick>>9)!=phase || (tick&511)>=128);
  }else tick=TCA0.SINGLE.CNT;
  ADC0.COMMAND=ADC_STCONV_bm;
  while(!(ADC0.INTFLAGS&ADC_RESRDY_bm)){POLL();}
  unsigned x=ADC0.RES;
  b->values[i]=x; b->ticks[i]=tick; sum+=x;
  if(x<lo)lo=x;
  if(x>hi)hi=x;
 }
 ADC0.SAMPCTRL=12;
 ADC0.CTRLC=ADC_PRESC_DIV32_gc|ADC_REFSEL_VDDREF_gc;
 ADC0.MUXPOS=ADC_MUXPOS_INTREF_gc;
 (void)convert(); // restore previous-channel S/H condition for legacy frame
 b->mode=m; b->lo=lo; b->hi=hi; b->sum=sum;
 mode=(m+1)%86;
}
static void cv_adc_tx(const struct cv_burst *b){
 tx(',');number(b->mode);tx(',');number(b->lo);tx(',');number(b->hi);tx(',');number(b->sum);
 for(unsigned char i=0;i<8;i++){tx(',');number(b->values[i]);tx(',');number(b->ticks[i]);}
}
#endif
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
 #ifdef CCCV_DUAL
 // PB0 is WO0; PA5 remains ADC AIN5. No split-mode or PORTMUX.
 PORTB.OUTCLR=PIN0_bm|PIN1_bm;
#else
 PORTB.OUTCLR=PIN1_bm;
#endif
 TCA0.SINGLE.PER=4095;
 TCA0.SINGLE.CTRLB=TCA_SINGLE_WGMODE_SINGLESLOPE_gc|TCA_SINGLE_CMP1EN_bm
#ifdef CCCV_DUAL
 |TCA_SINGLE_CMP0EN_bm
#endif
 ;
#ifdef CCCV_DUAL
 TCA0.SINGLE.CMP0=0;
 unsigned cc_duty=0;
#endif
 unsigned duty=0,ref=0;
#endif
 unsigned seq=0;
 while(1){
  #ifdef CV_RETAINED_ADC
  // CV-A2: PA5/physical pin3 ACS712, PA7/physical pin5 VS_PA7.
  // Removed PA4/PA6/PA1/PA2/PA3 are not sampled. 0 is a wire placeholder,
  // never a measured value; explicit wire marker 77 distinguishes this mode.
  unsigned channels[]={5,7};
#else
  unsigned channels[]={4,5,6,7,1};
#endif
#ifdef ADJ_DIAG
  unsigned v[5],lo=1023,hi=0,sum=0;
  ADC0.CTRLC=ADC_PRESC_DIV16_gc | ADC_REFSEL_VDDREF_gc;
  #ifdef CV_RETAINED_ADC
  v[0]=0; v[1]=sample(channels[0]); v[2]=0;
  v[3]=sample(channels[1]); v[4]=0;
#else
  for(unsigned i=0;i<5;i++) v[i]=sample(channels[i]);
#endif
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
  #ifdef CV_RETAINED_ADC
  unsigned vs=0,vn=0,echo=target_mv;
#else
  unsigned vs=sample(2),vn=sample(3),echo=target_mv;
#endif
  unsigned now=sample(ADC_MUXPOS_INTREF_gc);
  static unsigned long avg;
  if(now && now<1023){
   avg=avg?avg-(avg+16)/32+now:32UL*now;
   ref=(avg+16)/32;
   unsigned long requested=(((unsigned long)echo*ref+5)/11*220UL/183UL*11UL+CV_REF_MV/2)/CV_REF_MV;
   duty=requested>4096?4096:requested;
   if(!TCA0.SINGLE.CTRLA){
    TCA0.SINGLE.CMP1=duty;
#ifdef CCCV_DUAL
    TCA0.SINGLE.CMP0=380;
#endif
    #ifdef CCCV_DUAL
    // Compare values are initialized before enabling both PWM outputs.
    PORTB.DIRSET=PIN0_bm|PIN1_bm;
#else
    PORTB.DIRSET=PIN1_bm;
#endif
    TCA0.SINGLE.CTRLA=TCA_SINGLE_ENABLE_bm;
   }else TCA0.SINGLE.CMP1BUF=duty;
#ifdef CCCV_DUAL
   // R30=20k(VDD), R31=40k(PWM), R32=12.2k(GND), RPD optional.
   // Nominal current command mapping; zero/gain calibration still required.
   // 0 mA -> ~380/4096; 5000 mA -> ~2095/4096.
   unsigned long cc_counts=(380UL+((unsigned long)cc_target_ma*1715UL+2500UL)/5000UL);
   if(cc_counts>4095)cc_counts=4095;
   cc_duty=(unsigned)cc_counts;
   TCA0.SINGLE.CMP0BUF=cc_duty;
#endif
  }
  struct cv_burst burst;
  unsigned char burst_ready=TCA0.SINGLE.CTRLA;
  #ifndef CV_RETAINED_ADC
  if(burst_ready) cv_adc_burst(&burst);
#else
  (void)burst_ready;
#endif
#endif
  crc=0;tx('@');number(seq++);
  for(unsigned i=0;i<5;i++){tx(',');number(v[i]);}
  tx(',');number(lo);tx(',');number(hi);tx(',');number(slow);
#ifdef CV_ISOLATED
  tx(',');number(ref);tx(',');number(duty);tx(',');number(vs);tx(',');number(vn);tx(',');number(echo);
  #ifndef CV_RETAINED_ADC
  if(burst_ready) cv_adc_tx(&burst);
#else
  tx(',');number(77); // explicit v5 retained-ADC mode marker
#endif
#ifdef CCCV_DUAL
  tx(',');number(cc_target_ma);tx(',');number(cc_duty);
#endif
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
