/*
  Build step H6, Uno side: UART link test with the ESP32 (load h6_uart_ping_esp32 on the ESP32).
  Wiring: Uno D1 (TX) -> level shifter HV1 -> LV1 -> ESP32 GPIO16 (RX2)
          Uno D0 (RX) <- level shifter HV2 <- LV2 <- ESP32 GPIO17 (TX2), common GND.
  UNPLUG THE D0 WIRE WHILE UPLOADING, then plug it back in.
  Pass: the OLED shows the PONG count going up once per second.
*/
#include <U8g2lib.h>
#include <Wire.h>

U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
char line[24];
uint8_t len = 0;
uint16_t sent = 0, pongs = 0;
char lastLine[24] = "-";

void setup() {
  Serial.begin(38400);
  oled.begin();
  oled.setFont(u8g2_font_6x10_tr);
}

void loop() {
  static uint32_t lastPing = 0;
  if (millis() - lastPing >= 1000) {
    lastPing = millis();
    Serial.print(F("PING\n"));
    sent++;
  }
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line[len] = '\0';
      len = 0;
      strncpy(lastLine, line, sizeof lastLine);
      if (strcmp(line, "PONG") == 0) pongs++;
    } else if (c != '\r' && len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }
  oled.firstPage();
  do {
    oled.drawStr(0, 10, "H6 UART link test");
    oled.setCursor(0, 26); oled.print(F("PING sent: ")); oled.print(sent);
    oled.setCursor(0, 40); oled.print(F("PONG recv: ")); oled.print(pongs);
    oled.setCursor(0, 56); oled.print(F("last: ")); oled.print(lastLine);
  } while (oled.nextPage());
}
