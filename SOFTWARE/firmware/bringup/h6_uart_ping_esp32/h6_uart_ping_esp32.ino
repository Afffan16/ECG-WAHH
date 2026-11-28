/*
  Build step H6, ESP32 side: answers PING from the Uno with PONG (load h6_uart_ping_uno on the Uno).
  Board: ESP32 Dev Module. Open Serial Monitor (the ESP32's USB port) at 115200 baud.
  Pass: "From Uno: PING" once per second, and the Uno's OLED counts PONGs.
*/
HardwareSerial &uno = Serial2;
char line[32];
uint8_t len = 0;

void setup() {
  Serial.begin(115200);
  uno.begin(38400, SERIAL_8N1, 16, 17);   // RX2 = GPIO16, TX2 = GPIO17
  Serial.println("\nH6: waiting for PING on GPIO16 (RX2)");
}

void loop() {
  while (uno.available()) {
    char c = uno.read();
    if (c == '\n') {
      line[len] = '\0';
      len = 0;
      Serial.printf("From Uno: %s\n", line);
      if (strcmp(line, "PING") == 0) uno.print("PONG\n");
    } else if (c != '\r' && len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }
}
