/*
  Build step H5 (Uno): record button, joystick, LEDs and buzzer.
  Wiring: button D2-GND (100 nF across it), joystick VRx-A1, VRy-A2, SW-D3, +5V, GND;
  green LED D4 and red LED D5 through 220 ohm to GND; buzzer module SIG-D6.
  Open Serial Monitor at 115200 baud.
  Pass:
    - at start-up: green LED, red LED, then a short beep
    - joystick prints 0-1023 on both axes, about 512 at rest; SW shows PRESSED
    - each record-button press prints exactly one "Button press #n" (also try 20 fast presses)
*/
const uint8_t PIN_BUTTON = 2, PIN_JOY_SW = 3, PIN_GREEN = 4, PIN_RED = 5, PIN_BUZZER = 6;
const bool BUZZER_ACTIVE_LOW = false;   // set true if your module beeps on LOW

volatile bool buttonFlag = false;

void onButton() {                       // same debounce as the main firmware
  static uint32_t last = 0;
  uint32_t now = millis();
  if (now - last > 250) buttonFlag = true;
  last = now;
}

void buzzer(bool on) { digitalWrite(PIN_BUZZER, (on != BUZZER_ACTIVE_LOW) ? HIGH : LOW); }

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_JOY_SW, INPUT_PULLUP);
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  buzzer(false);
  attachInterrupt(digitalPinToInterrupt(PIN_BUTTON), onButton, FALLING);

  Serial.println(F("Green LED"));  digitalWrite(PIN_GREEN, HIGH); delay(700); digitalWrite(PIN_GREEN, LOW);
  Serial.println(F("Red LED"));    digitalWrite(PIN_RED, HIGH);   delay(700); digitalWrite(PIN_RED, LOW);
  Serial.println(F("Buzzer"));     buzzer(true); delay(200); buzzer(false);
}

void loop() {
  static uint16_t presses = 0;
  if (buttonFlag) {
    buttonFlag = false;
    if (digitalRead(PIN_BUTTON) == LOW) {       // a release bounce is not a press
      Serial.print(F("Button press #"));
      Serial.println(++presses);
      digitalWrite(PIN_GREEN, HIGH); delay(60); digitalWrite(PIN_GREEN, LOW);
    }
  }
  static uint32_t last = 0;
  if (millis() - last >= 200) {
    last = millis();
    Serial.print(F("X="));  Serial.print(analogRead(A1));
    Serial.print(F(" Y=")); Serial.print(analogRead(A2));
    Serial.println(digitalRead(PIN_JOY_SW) == LOW ? F("  SW PRESSED") : F(""));
  }
}
