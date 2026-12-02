#include <Arduino.h>
#include <math.h>
#include <stdio.h>

// Charge-05 Rev.1 / firmware maintenance. Original Arduino Pro Mini + X9C103.
// No hardware modifications required. Existing thresholds and calibration retained.
// CHANGED: DigiPotX9Cxxx replaced by a small volatile-only driver (see below).
#define UD_PIN 5
#define INC_PIN 4
#define CS_PIN 3
#define AMP_PIN A2
#define VCC_PIN A3
#ifndef LED_BUILTIN
#define LED_BUILTIN 13
#endif
#define VOLTAGE_FACTOR (1.1 / 1023.0)
#define VCC_OFFSET 0.4 // Original unused constant; deliberately NOT applied.
#define VCC_FACTOR (15000.0 / (216000.0 + 15000.0)) // User calibration, NOT 220k.
#define AMP_OFFSET 2.55
#define AMP_DELIMITER 0.1
#define AMP_FACTOR (2200.0 / (10000.0 + 2200.0))
#define ABSORBE_BATTERY_VOLTAGE 13.8
#define ABSORBE_MIN_AMPERAGE 1.5
#define RECOVERY_MAX_BATTERY_VOLTAGE 14.1
#define PULSE_HIGH_BATTERY_VOLTAGE 13.8
#define PULSE_LOW_BATTERY_VOLTAGE 13.6
#define LOW_BATTERY_VOLTAGE 13.0
#define MAX_AMPERAGE 8.0
#define MAX_RESISTANCE 25
#define CHECK_RESISTANCE 99
#define ANALOG_READS_COUNT 10
#define DELAY 200UL

// CHANGED: exact floating-point equality formerly caused chatter. A deadband
// of two ADC counts (~33mV referred to output) is not a new voltage limit.
const float V_DEADBAND = 2.0f * VOLTAGE_FACTOR / VCC_FACTOR;
const unsigned long LOG_INTERVAL = 2000UL;
const unsigned long STARTUP_SETTLE = 200UL;
enum Mode { ABSORB, RECOVERY, PULSE };
Mode mode = ABSORB;
bool pulseUp = false;
uint8_t resistance = MAX_RESISTANCE;
uint8_t actualTap = CHECK_RESISTANCE; // valid after homePot()
unsigned long lastControl = 0, lastLog = 0;
bool overCurrent = false, adcRail = false, limited = false;
unsigned int changes = 0;

// CHANGED: original library may home via tap 0 and store on each change.
// X9C: INC falling edge moves wiper; CS rising while INC LOW = NO STORE.
// U/D HIGH moves towards VH (increases VW-VL resistance), as in old code.
// Delays intentionally exceed digital interface minima. No EEPROM writes.
static void movePot(bool up, uint8_t steps) {
    if (!steps) return;
    digitalWrite(CS_PIN, HIGH);
    digitalWrite(INC_PIN, HIGH);
    digitalWrite(UD_PIN, up ? HIGH : LOW);
    delayMicroseconds(10);
    digitalWrite(CS_PIN, LOW);
    delayMicroseconds(10);
    for (uint8_t i = 0; i < steps; ++i) {
        digitalWrite(INC_PIN, LOW);
        delayMicroseconds(10);
        if (i + 1 < steps) {
            digitalWrite(INC_PIN, HIGH);
            delayMicroseconds(10);
        }
    }
    digitalWrite(CS_PIN, HIGH); // INC still LOW: deselect without saving
    delayMicroseconds(10);
    digitalWrite(INC_PIN, HIGH);
}
static void homePot() {
    // Set output latches before making pins outputs, avoiding a spurious select.
    digitalWrite(CS_PIN, HIGH); pinMode(CS_PIN, OUTPUT);
    digitalWrite(INC_PIN, HIGH); pinMode(INC_PIN, OUTPUT);
    digitalWrite(UD_PIN, HIGH); pinMode(UD_PIN, OUTPUT);
    movePot(true, CHECK_RESISTANCE); // home towards minimum output voltage
    actualTap = CHECK_RESISTANCE;
}
static void setTap(uint8_t tap) {
    if (tap == actualTap) return;
    if (tap > actualTap) movePot(true, tap - actualTap);
    else movePot(false, actualTap - tap);
    actualTap = tap;
    ++changes;
}
static void setResistance(uint8_t tap) {
    resistance = tap;
    setTap(tap);
}
static void upVoltage() {
    if (resistance > 0) setResistance(resistance - 1);
}
static void downVoltage() {
    if (resistance < MAX_RESISTANCE) setResistance(resistance + 1);
}
static void resetVoltage() { setResistance(MAX_RESISTANCE); }

struct Reading { float raw, minRaw, maxRaw; };
static Reading readAnalog(uint8_t pin) {
    // CHANGED: discard first conversion after switching ADC channel; old
    // integer average truncated precision. Track extremes for rail diagnostics.
    analogRead(pin);
    uint16_t sum = 0, lo = 1023, hi = 0;
    for (uint8_t i = 0; i < ANALOG_READS_COUNT; ++i) {
        uint16_t raw = analogRead(pin);
        sum += raw;
        if (raw < lo) lo = raw;
        if (raw > hi) hi = raw;
    }
    return {sum / float(ANALOG_READS_COUNT), float(lo), float(hi)};
}
static float getVoltage(const Reading &r) {
    return r.raw * VOLTAGE_FACTOR / VCC_FACTOR;
}
static float getSignedAmperage(const Reading &r) {
    return (r.raw * VOLTAGE_FACTOR / AMP_FACTOR - AMP_OFFSET) / AMP_DELIMITER;
}
static const __FlashStringHelper *modeName() {
    switch (mode) {
        case ABSORB: return F("ABSORB");
        case RECOVERY: return F("RECOVERY");
        default: return F("PULSE");
    }
}
static void changeMode(Mode next) {
    // CHANGED: mutually exclusive states; old flags logged ABSORB every loop.
    if (next == mode) return;
    mode = next;
    pulseUp = false;
    Serial.print(F("MODE -> ")); Serial.println(modeName());
}
static void reportFlag(bool &old, bool next, const __FlashStringHelper *name,
                       unsigned long &lastEvent) {
    if (old == next) return;
    old = next; // update immediately even when a log message is suppressed
    const unsigned long now = millis();
    // No more than one transition message per second per diagnostic.
    // The periodic summary always reports the actual current flags.
    if (now - lastEvent < 1000UL) return;
    lastEvent = now;
    Serial.print(name); Serial.println(next ? F(" ON") : F(" OFF"));
}
unsigned long lastRailEvent = 0UL - 1000UL;
unsigned long lastCurrentEvent = 0UL - 1000UL;
unsigned long lastLimitedEvent = 0UL - 1000UL;
struct Stats {
    float lo, hi, sum;
    uint16_t n;
    void add(float v) {
        if (!n) lo = hi = v;
        if (v < lo) lo = v;
        if (v > hi) hi = v;
        sum += v; ++n;
    }
    void print() const {
        Serial.print(lo, 2); Serial.print('/');
        Serial.print(n ? sum / n : 0, 2); Serial.print('/');
        Serial.print(hi, 2);
    }
    void clear() { n = 0; sum = 0; }
};
Stats volts = {}, amps = {};

// CHANGED (monitoring): one T1 record per control sample (200 ms).
// Do not wait for UART space: telemetry must never stall regulation.
// seq increments even if a record is dropped; logger detects gaps.
// Raw ADC means are integers in tenths of a count (10 reads); no new reads.
// Tap BEFORE belongs to the measured V/I, tap AFTER to the next setpoint.
// flags: bit0 overcurrent, bit1 ADC rail, bit2 current limit at tap25,
// bit3 pulseUp. mode: 0 ABSORB, 1 RECOVERY, 2 PULSE.
// ADC spans are max-min among the ten conversions (noise diagnostics).
static uint32_t telemetrySeq = 0;
static void emitTelemetry(uint32_t ms, const Reading &vr, const Reading &ar,
                          uint8_t before) {
    const uint32_t seq = telemetrySeq++;
    const unsigned flags = (overCurrent ? 1U : 0U) | (adcRail ? 2U : 0U) |
                           (limited ? 4U : 0U) | (pulseUp ? 8U : 0U);
    char line[64]; // worst-case T1 record fits 63-byte AVR UART buffer
    const int n = snprintf(line, sizeof(line),
        "T1,%lu,%lu,%u,%u,%u,%u,%u,%u,%u,%u\n",
        (unsigned long)ms, (unsigned long)seq,
        (unsigned)(vr.raw * 10.0f + 0.5f),
        (unsigned)(ar.raw * 10.0f + 0.5f),
        (unsigned)before, (unsigned)resistance, (unsigned)mode, flags,
        (unsigned)(vr.maxRaw - vr.minRaw), (unsigned)(ar.maxRaw - ar.minRaw));
    if (n > 0 && n < (int)sizeof(line) && Serial.availableForWrite() >= n) {
        Serial.write((const uint8_t *)line, (size_t)n);
    }
}

static void updateLed(unsigned long now) {
    // CHANGED: diagnostic only, never changes the regulation algorithm.
    // Normal: short heartbeat every 2s. Overcurrent/ADC rail: fast blink.
    // If current limit is reached at tap 25: steady ON (unless ADC fault).
    bool on = adcRail ? ((now / 100UL) % 2 == 0) :
              limited ? true : overCurrent ? ((now / 150UL) % 2 == 0) :
              (now % 2000UL < 80UL);
    digitalWrite(LED_BUILTIN, on ? HIGH : LOW);
}
void setup() {
    // CHANGED: initialise physical tap explicitly instead of relying on
    // library state. First home to 99, then start at original reset tap 25.
    homePot();
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);
    analogReference(INTERNAL);
    Serial.begin(9600);
    delay(STARTUP_SETTLE);
    setResistance(MAX_RESISTANCE);
    delay(STARTUP_SETTLE);
    analogRead(VCC_PIN); analogRead(AMP_PIN);
    Serial.println(F("Charge-05 Rev.1 maintenance; X9C volatile; ADC 1.1V"));
    Serial.println(F("Limits unchanged: 8A; 13.8/14.1V; taps 0..25"));
    Serial.println(F("V=terminal voltage; I signed raw, control uses abs(I)"));
    Serial.println(F("Stats min/avg/max; LED heartbeat/fast/steady"));
    Serial.println(F("T1 schema: ms,seq,vraw10,iraw10,tap_before,tap_after,mode,flags,vspan,ispan"));
    lastControl = millis() - DELAY;
    lastLog = millis();
}
void loop() {
    unsigned long now = millis();
    updateLed(now);
    if (now - lastControl < DELAY) return;
    lastControl = now;
    const uint8_t tapBefore = resistance; // CHANGED: capture before measurement/control
    const Reading ar = readAnalog(AMP_PIN);
    const Reading vr = readAnalog(VCC_PIN);
    const float signedAmp = getSignedAmperage(ar);
    // Original code used absolute current. Preserve that decision because
    // physical ACS712 polarity is not verified; report the sign for diagnosis.
    const float amp = fabs(signedAmp);
    const float volt = getVoltage(vr);
    // CHANGED: old getBatteryVoltage() moved tap to 99 and back every loop,
    // waited only 1ms, and called it battery voltage. With battery directly
    // connected this is not open-circuit voltage. Use measured terminal
    // voltage under load instead; no periodic interruptions or tap cycling.
    // This changes transition timing if there is substantial cable drop.
    const float battVolt = volt;
    volts.add(volt); amps.add(signedAmp);
    // Diagnostic only: saturation is NOT a newly added shutdown condition.
    reportFlag(adcRail, ar.minRaw <= 0 || ar.maxRaw >= 1023 ||
                        vr.minRaw <= 0 || vr.maxRaw >= 1023, F("ADC_RAIL"), lastRailEvent);
    reportFlag(overCurrent, amp > MAX_AMPERAGE, F("OVERCURRENT"), lastCurrentEvent);

    // CHANGED: overcurrent has priority over all state transitions and upward
    // steps. Same 8A threshold, same one-step response, same max tap 25.
    if (overCurrent) {
        downVoltage();
    } else {
        if (battVolt <= LOW_BATTERY_VOLTAGE) changeMode(ABSORB);
        // Original round(amp) <= 1.5 effectively meant amp < 1.5A.
        // Use the actual configured threshold directly, without rounding.
        if (mode == ABSORB && battVolt >= ABSORBE_BATTERY_VOLTAGE &&
            amp <= ABSORBE_MIN_AMPERAGE) {
            changeMode(RECOVERY);
        }
        if (mode == RECOVERY && battVolt >= RECOVERY_MAX_BATTERY_VOLTAGE) {
            changeMode(PULSE);
            resetVoltage();
        }
        // Preserve original rounded-zero reset (|I| < 0.5A at tap 0).
        if (amp < 0.5f && resistance == 0) {
            resetVoltage();
            Serial.println(F("RESET: zero current at tap 0"));
        } else if (mode == ABSORB) {
            if (battVolt < ABSORBE_BATTERY_VOLTAGE - V_DEADBAND) upVoltage();
            else if (battVolt > ABSORBE_BATTERY_VOLTAGE + V_DEADBAND) downVoltage();
        } else if (mode == RECOVERY) {
            if (battVolt < RECOVERY_MAX_BATTERY_VOLTAGE) upVoltage();
        } else {
            if (battVolt >= PULSE_HIGH_BATTERY_VOLTAGE) {
                if (pulseUp) Serial.println(F("PULSE -> hold"));
                pulseUp = false;
                resetVoltage();
            } else if (pulseUp) {
                upVoltage();
            } else if (battVolt <= PULSE_LOW_BATTERY_VOLTAGE) {
                pulseUp = true;
                Serial.println(F("PULSE -> charge"));
            }
        }
    }
    reportFlag(limited, overCurrent && resistance == MAX_RESISTANCE,
               F("CURRENT_LIMIT_AT_TAP25"), lastLimitedEvent);
    // CHANGED: no dynamic String allocations, no repeating mode messages.
    // One compact statistical line per 2s, plus diagnostic state transitions.
    if (now - lastLog >= LOG_INTERVAL) {
        lastLog = now;
        Serial.print(F("V=")); volts.print();
        Serial.print(F(" I=")); amps.print();
        Serial.print(F(" |I|=")); Serial.print(amp, 2);
        Serial.print(F(" raw=")); Serial.print(vr.raw, 1);
        Serial.print('/'); Serial.print(ar.raw, 1);
        Serial.print(F(" tap=")); Serial.print(resistance);
        Serial.print(F(" dTap=")); Serial.print(changes);
        Serial.print(F(" mode=")); Serial.print(modeName());
        Serial.print(F(" flags="));
        Serial.print(overCurrent ? 'I' : '-');
        Serial.print(adcRail ? 'A' : '-');
        Serial.println(limited ? 'L' : '-');
        volts.clear(); amps.clear(); changes = 0;
    }
    // CHANGED: try telemetry AFTER existing human-readable messages, so they
    // cannot be delayed by telemetry in the same control tick. A busy UART
    // means this sample is intentionally skipped (seq gap); control wins.
    emitTelemetry((uint32_t)now, vr, ar, tapBefore);
}
