/*
  Plan 8.1 (Uno): check that the Timer1 sampling interrupt runs at exactly 250 Hz.
  Uses the same Timer1 and ADC set-up as uno_ecg. Open Serial Monitor at 115200 baud
  (ESP32 not connected).
  Pass: about 2500 interrupts per 10 s (2,500 +-2), and 125 Hz on D9 with an oscilloscope
  (D9 toggles once per interrupt, so one period = two interrupts).
*/
#include <util/atomic.h>

volatile uint32_t isrCount = 0;
volatile uint16_t lastAdc = 0;

ISR(TIMER1_COMPA_vect) {
  lastAdc = ADC;                  // the conversion started 4 ms ago
  ADCSRA |= _BV(ADSC);            // start the next one
  isrCount++;
  PINB = _BV(PINB1);              // toggle D9
}

void setup() {
  Serial.begin(115200);
  pinMode(9, OUTPUT);
  ADMUX  = _BV(REFS0);                                        // AVcc reference, A0
  ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);  // 125 kHz ADC clock
  ADCSRA |= _BV(ADSC);
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    TCCR1A = 0;
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);  // CTC, prescaler 64
    OCR1A  = 999;                                 // 16 MHz / 64 / 1000 = 250 Hz
    TCNT1  = 0;
    TIFR1  = _BV(OCF1A);
    TIMSK1 = _BV(OCIE1A);
  }
  Serial.println(F("Counting Timer1 interrupts for 10 s at a time..."));
}

void loop() {
  static uint32_t start = millis();
  static uint32_t startCount = 0;
  if (millis() - start >= 10000) {
    uint32_t n, adc;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { n = isrCount; adc = lastAdc; }
    Serial.print(F("Interrupts in 10 s: "));
    Serial.print(n - startCount);
    Serial.print(F(" (expected 2500)   last A0 reading: "));
    Serial.println(adc);
    startCount = n;
    start += 10000;
  }
}
