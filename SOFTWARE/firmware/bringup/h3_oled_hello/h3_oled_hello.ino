/*
  Build step H3 (Uno): U8g2 "hello world" with the constructor the project uses (page mode).
  Library: U8g2. Pass: the text, a frame and a counting number appear on the OLED.
  If the scanner found 0x3D, uncomment the setI2CAddress line.
*/
#include <U8g2lib.h>
#include <Wire.h>

U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);

void setup() {
  // oled.setI2CAddress(0x3D * 2);
  oled.begin();
  oled.setFont(u8g2_font_6x10_tr);
}

void loop() {
  static uint16_t n = 0;
  oled.firstPage();
  do {
    oled.drawFrame(0, 0, 128, 64);
    oled.drawStr(10, 20, "WAHHECG OLED OK");
    oled.drawStr(10, 36, "U8g2 page mode");
    oled.setCursor(10, 52);
    oled.print(F("count "));
    oled.print(n);
  } while (oled.nextPage());
  n++;
  delay(200);
}
