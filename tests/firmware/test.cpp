#include "Arduino.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include "../../src/main.cpp"
SerialStub Serial;
static unsigned long clockMs=0;
static int pins[32]={}; static int physicalTap=0; static int stores=0;
static int vr=0, ar=0;
unsigned long millis(){return clockMs;}
void delay(unsigned long n){clockMs+=n;}
void delayMicroseconds(unsigned int){}
void pinMode(uint8_t,uint8_t){}
void analogReference(uint8_t){}
void digitalWrite(uint8_t p,uint8_t v){
    if(p==INC_PIN && pins[p]==HIGH && v==LOW && pins[CS_PIN]==LOW){
        physicalTap+=pins[UD_PIN]==HIGH?1:-1;
        if(physicalTap<0)physicalTap=0;
        if(physicalTap>99)physicalTap=99;
    }
    if(p==CS_PIN && pins[p]==LOW && v==HIGH && pins[INC_PIN]==HIGH) ++stores;
    pins[p]=v;
}
int analogRead(uint8_t p){return p==AMP_PIN?ar:vr;}
void input(float v,float i){vr=std::lround(v*VCC_FACTOR/VOLTAGE_FACTOR); ar=std::lround((AMP_OFFSET+i*AMP_DELIMITER)*AMP_FACTOR/VOLTAGE_FACTOR);}
void tick(float v,float i){input(v,i);clockMs+=200;loop();assert(physicalTap==actualTap);assert(resistance<=25);}
int main(){
    input(12,3);setup(); assert(physicalTap==25); assert(stores==0);
    tick(12,3); assert(resistance==24 && mode==ABSORB);
    tick(12,9); assert(resistance==25 && overCurrent && limited);
    tick(12,9); assert(resistance==25);
    tick(13.8,4); assert(resistance==25 && mode==ABSORB);
    tick(13.85,1); assert(mode==RECOVERY && resistance==24);
    tick(14.13,1); assert(mode==PULSE && resistance==25 && !pulseUp);
    tick(13.55,0); assert(pulseUp && resistance==25);
    tick(13.65,1); assert(resistance==24);
    tick(13.85,1); assert(!pulseUp && resistance==25);
    tick(12.9,3); assert(mode==ABSORB && resistance==24);
    tick(12,-9); assert(overCurrent && resistance==25);
    for(int i=0;i<30;i++) tick(12,3);
    assert(resistance==0);tick(12,0);assert(resistance==25);
    assert(stores==0);
    assert(Serial.wire.find("T1,") != std::string::npos);
    assert(Serial.wire.find(",25,24,0,0,0,0\n") != std::string::npos);
    auto before = Serial.wire.size(); auto seq = telemetrySeq;
    Serial.space = 0; tick(12,3); assert(Serial.wire.size()==before && telemetrySeq==seq+1);
    Serial.space = 63; tick(12,3); assert(Serial.wire.size()>before && telemetrySeq==seq+2);
    Serial.wire.clear(); telemetrySeq=UINT32_MAX; Reading r={1023,0,1023};
    emitTelemetry(UINT32_MAX,r,r,25); assert(Serial.wire.size()<=63 && !Serial.wire.empty());
    puts("PASS: startup/homing, no EEPROM stores, regulation, overcurrent, mode transitions, pulse, reverse current magnitude and no-load reset");
}
