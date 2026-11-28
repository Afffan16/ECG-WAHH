/*
  Build step H3 (Uno): find the OLED on the I2C bus.
  Wiring: OLED VCC-5V, GND-GND, SDA-A4, SCL-A5. Open Serial Monitor at 115200 baud.
  Pass: "Found device at 0x3C" (some modules use 0x3D).
*/
#include <Wire.h>

void setup() {
  Serial.begin(115200);
  Wire.begin();
  Serial.println(F("I2C scanner: the OLED should answer at 0x3C or 0x3D"));
}

void loop() {
  uint8_t found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print(F("Found device at 0x"));
      if (addr < 16) Serial.print('0');
      Serial.println(addr, HEX);
      found++;
    }
  }
  if (!found) Serial.println(F("No I2C device found: check VCC, GND, SDA=A4, SCL=A5 and that it is the 4-pin I2C module"));
  Serial.println(F("---"));
  delay(3000);
}
