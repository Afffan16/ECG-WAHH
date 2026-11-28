/*
  Plan B3.4 (Uno): test the whole link before the full firmware is ready.
  Every 10 s the Uno sends a frame with a 750-sample sine wave (same format as uno_ecg).
  Needs: esp32_bridge on the ESP32 (with secrets.h), the Flask server running.
  UNPLUG THE D0 WIRE WHILE UPLOADING, then plug it back in.
  Pass: the OLED shows ACK, then a RES line. A sine wave has no heartbeats, so expect
  RES,<id>,2,0,POOR_SIGNAL. The ESP32's USB log shows "POST -> 201".
*/
#include <U8g2lib.h>
#include <Wire.h>

U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
const uint16_t BUF_LEN = 750;
uint8_t ecg[BUF_LEN];
char line[28];
uint8_t len = 0;
char shown[2][28] = { "-", "-" };         // last two reply lines (the RAM is nearly full)
uint16_t frames = 0;

void sendFrame() {
  uint8_t header[6] = { 'E', highByte(BUF_LEN), lowByte(BUF_LEN), 250, 0, 0 };
  uint8_t chk = 0;
  Serial.write(0xAA);
  Serial.write(0x55);
  for (uint8_t b : header) { Serial.write(b); chk ^= b; }
  for (uint16_t i = 0; i < BUF_LEN; i++) { Serial.write(ecg[i]); chk ^= ecg[i]; }
  Serial.write(chk);
}

void setup() {
  Serial.begin(38400);
  for (uint16_t i = 0; i < BUF_LEN; i++) ecg[i] = 84 + 40 * sin(2 * PI * 1.2 * i / 250.0);  // 1.2 Hz
  oled.begin();
  oled.setFont(u8g2_font_6x10_tr);
}

void loop() {
  static uint32_t last = 0;
  if (frames == 0 || millis() - last >= 10000) {
    last = millis();
    sendFrame();
    frames++;
  }
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line[len] = '\0';
      len = 0;
      if (strncmp(line, "WIFI,", 5) != 0) {    // keep the screen for ACK/NAK/RES/ERR
        strcpy(shown[0], shown[1]);
        strncpy(shown[1], line, sizeof shown[1] - 1);
      }
    } else if (c != '\r' && len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }
  oled.firstPage();
  do {
    oled.drawStr(0, 10, "B3.4 link test");
    oled.setCursor(0, 24); oled.print(F("frames sent: ")); oled.print(frames);
    for (uint8_t i = 0; i < 2; i++) { oled.setCursor(0, 42 + 14 * i); oled.print(shown[i]); }
  } while (oled.nextPage());
}
