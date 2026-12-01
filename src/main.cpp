#include <Arduino.h>
#include <DigiPotX9Cxxx.h>

#define UD_PIN 5
#define INC_PIN 4
#define CS_PIN 3
#define AMP_PIN A2
#define VCC_PIN A3

#define VOLTAGE_FACTOR (1.1 / 1023.0)

#define VCC_OFFSET 0.4
#define VCC_FACTOR (15000.0 / (216000.0 + 15000.0))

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
#define DELAY 200

const int maxElements = 1000 / DELAY;

bool absorbe = true;
bool recovery = false;
bool pulse = false;
bool pulseUp = false;

DigiPot pot(INC_PIN, UD_PIN, CS_PIN);
uint8_t resistance = MAX_RESISTANCE;

int readAnalog(int pin) {
    int sum = 0;
    for (int i = 0; i < ANALOG_READS_COUNT; i++) {
        sum += analogRead(pin);
    }

    return sum / ANALOG_READS_COUNT;
}

double getAmperage() {
    int raw = readAnalog(AMP_PIN);

    double voltage = raw * VOLTAGE_FACTOR;
    voltage = voltage / AMP_FACTOR;

    double amperage = (voltage - AMP_OFFSET) / AMP_DELIMITER;
    if (amperage < 0) {
        amperage *= -1;
    }

    return amperage;
}

double getVoltage() {
    int raw = readAnalog(VCC_PIN);

    double voltage = raw * VOLTAGE_FACTOR;
    voltage = voltage / VCC_FACTOR;

    return voltage;
}

double getBatteryVoltage() {
    pot.set(CHECK_RESISTANCE);
    delay(1);

    double voltage = getVoltage();

    pot.set(resistance);

    return voltage;
}

void upVoltage() {
    if (resistance > 0) {
        resistance -= 1;
        pot.set(resistance);
    }
}

void downVoltage() {
    if (resistance < MAX_RESISTANCE) {
        resistance += 1;
        pot.set(resistance);
    }
}

void reset() {
    resistance = MAX_RESISTANCE;
    pot.set(resistance);
}

void setup() {
    analogReference(INTERNAL);
    Serial.begin(9600);
}

String getAverage(double array[]) {
    double sum = 0;
    double max = 0;
    double min = array[0];
    for (int i = 0; i < maxElements; i++) {
        sum += array[i];
        if (array[i] > max) {
            max = array[i];
        }
        if (array[i] < min) {
            min = array[i];
        }
    }

    return String(max) + "/" + String(sum / maxElements) + "/" + String(min);
}

int cursor = 0;
double volts[maxElements];
double battVolts[maxElements];
double ampers[maxElements];
double resistances[maxElements];

void addValues(double amp, double volt, double battVolt) {
    if (cursor >= maxElements) {
        cursor = 0;

        Serial.print("Amperage: " + getAverage(ampers));
        Serial.print(" Resistance: " + getAverage(resistances));
        Serial.print(" Voltage: " + getAverage(volts));
        Serial.println(" Battery voltage: " + getAverage(battVolts));
    }

    volts[cursor] = volt;
    battVolts[cursor] = battVolt;
    ampers[cursor] = amp;
    resistances[cursor] = (double)resistance;

    cursor++;
}

void loop() {
    double amp = getAmperage();
    double volt = getVoltage();
    double battVolt = getBatteryVoltage();

    addValues(amp, volt, battVolt);

    if (battVolt <= LOW_BATTERY_VOLTAGE) {
        Serial.println("Absorbe mode");
        absorbe = true;
        recovery = false;
        pulse = false;
    }

    if (absorbe && battVolt >= ABSORBE_BATTERY_VOLTAGE && (int)round(amp) <= ABSORBE_MIN_AMPERAGE) {
        Serial.println("Recovery mode");
        recovery = true;
        pulse = false;
        absorbe = false;
    }

    if (recovery && battVolt >= RECOVERY_MAX_BATTERY_VOLTAGE) {
        Serial.println("Pulse mode");
        reset();
        pulse = true;
        absorbe = false;
        recovery = false;
    }

    if (amp > MAX_AMPERAGE) {
        downVoltage();
    } else if ((int)round(amp) == 0 && resistance == 0) {
        reset();
    } else if (absorbe) {
        if (battVolt == ABSORBE_BATTERY_VOLTAGE) {
            // nothing
        } else if (battVolt < ABSORBE_BATTERY_VOLTAGE) {
            upVoltage();
        } else if (battVolt > ABSORBE_BATTERY_VOLTAGE) {
            downVoltage();
        }
    } else if (recovery) {
        if (battVolt < RECOVERY_MAX_BATTERY_VOLTAGE) {
            upVoltage();
        }
    } else if (pulse) {
        if (battVolt >= PULSE_HIGH_BATTERY_VOLTAGE) {
            pulseUp = false;
            reset();
        } else if (pulseUp) {
            upVoltage();
        } else if (battVolt <= PULSE_LOW_BATTERY_VOLTAGE) {
            pulseUp = true;
        }
    }

    delay(DELAY);
}