/*
  Build step H4 (Uno): see the raw AD8232 signal in the Arduino IDE Serial Plotter.
  Wiring: AD8232 GND-GND, 3.3V-3.3V, OUTPUT-A0, LO- -D8, LO+ -D7.
  SAFETY: laptop on battery with the charger unplugged while electrodes are on a person.
  Open Tools > Serial Plotter at 115200 baud.
  Pass: a heartbeat waveform on "ecg"; lo_plus and lo_minus stay 0 with all electrodes on
  and jump up when one electrode is removed.
*/
const uint8_t PIN_LO_PLUS = 7;
const uint8_t PIN_LO_MINUS = 8;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LO_PLUS, INPUT);
  pinMode(PIN_LO_MINUS, INPUT);
}

void loop() {
  static uint32_t next = micros();
  if ((int32_t)(micros() - next) < 0) return;
  next += 4000;                                  // one line every 4 ms = 250 Hz
  Serial.print(F("ecg:"));
  Serial.print(analogRead(A0));                  // 0-1023; the AD8232 output stays below ~675 (3.3 V)
  Serial.print(F(",lo_plus:"));
  Serial.print(digitalRead(PIN_LO_PLUS) ? 100 : 0);
  Serial.print(F(",lo_minus:"));
  Serial.println(digitalRead(PIN_LO_MINUS) ? 200 : 0);
}
