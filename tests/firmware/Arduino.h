#pragma once
#include <cstdint>
#include <cstdlib>
#include <string>
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INTERNAL 3
#define A2 16
#define A3 17
#define LED_BUILTIN 13
struct __FlashStringHelper;
#define F(x) (reinterpret_cast<const __FlashStringHelper*>(x))
struct SerialStub {std::string wire; int space=63; int availableForWrite(){return space;} size_t write(const uint8_t *p,size_t n){wire.append(reinterpret_cast<const char*>(p),n);return n;} void begin(int){} template<class... T> void print(T...){} template<class... T> void println(T...){} }; extern SerialStub Serial;
unsigned long millis(); void delay(unsigned long); void delayMicroseconds(unsigned int); void pinMode(uint8_t,uint8_t); void digitalWrite(uint8_t,uint8_t); int analogRead(uint8_t); void analogReference(uint8_t);
