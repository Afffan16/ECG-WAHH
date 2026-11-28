/*
  WAHHECG - ESP32 Wi-Fi bridge (esp32_bridge.ino)

  Receives the binary ECG frame from the Uno on UART2 (GPIO16 RX2, GPIO17 TX2, 38400 baud),
  checks it, answers ACK or NAK, posts the samples as one JSON document to the Flask server
  and sends the result back to the Uno as a text line:
      RES,<id>,<code>,<bpm>,<label>    or    ERR,<n>   (1 no Wi-Fi, 2 HTTP error/timeout, 3 bad reply)
  Every 5 s it also sends WIFI,1 or WIFI,0.

  Board: ESP32 Dev Module (esp32 by Espressif Systems). Library: ArduinoJson 7.
  Debug log: the ESP32's own USB serial at 115200 baud (the Uno link uses UART2).
  Before compiling: copy secrets.example.h to secrets.h and fill it in.
*/
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "secrets.h not found: copy secrets.example.h to secrets.h and fill in Wi-Fi, server URL and API key."
#endif

HardwareSerial &uno = Serial2;              // UART2
const int PIN_RX2 = 16;                     // from Uno TX (D1) via the level shifter
const int PIN_TX2 = 17;                     // to Uno RX (D0) via the level shifter
const uint16_t MAX_SAMPLES = 1000;          // 4 s at 250 Hz, the Uno's maximum
uint8_t samples[MAX_SAMPLES];
uint8_t header[6];                          // type, count hi, count lo, fs, bpm, irregularity
uint16_t count = 0;

enum RxState { SYNC1, SYNC2, HEADER, PAYLOAD, CHECKSUM };

bool pollFrame() {                          // true when a complete, valid frame has arrived
  static RxState rx = SYNC1;
  static uint16_t pos = 0;
  static uint8_t chk = 0;
  static uint32_t lastByte = 0;

  if (rx != SYNC1 && millis() - lastByte > 500) rx = SYNC1;   // frame stalled: start over
  while (uno.available()) {
    uint8_t b = uno.read();
    lastByte = millis();
    switch (rx) {
      case SYNC1: if (b == 0xAA) rx = SYNC2; break;
      case SYNC2:
        if (b == 0x55) { rx = HEADER; pos = 0; chk = 0; }
        else if (b != 0xAA) rx = SYNC1;
        break;
      case HEADER:
        header[pos++] = b; chk ^= b;
        if (pos == 6) {
          count = (header[1] << 8) | header[2];
          if (header[0] == 'E' && count > 0 && count <= MAX_SAMPLES) { rx = PAYLOAD; pos = 0; }
          else { rx = SYNC1; uno.print("NAK\n"); Serial.println("Bad header -> NAK"); }
        }
        break;
      case PAYLOAD:
        samples[pos++] = b; chk ^= b;
        if (pos == count) rx = CHECKSUM;
        break;
      case CHECKSUM:
        rx = SYNC1;
        if (b == chk) { uno.print("ACK\n"); return true; }
        uno.print("NAK\n");
        Serial.println("Bad checksum -> NAK");
        break;
    }
  }
  return false;
}

// Keep only A-Z, 0-9 and '_' (at most 15 characters) so the Uno's parser always works.
void sanitizeLabel(const char *in, char *out, size_t size) {
  size_t n = 0;
  for (; *in && n < size - 1; in++) {
    char c = toupper((unsigned char)*in);
    if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_') out[n++] = c;
  }
  out[n] = '\0';
  if (n == 0) strncpy(out, "UNKNOWN", size);
}

void uploadAndReply() {
  Serial.printf("Frame: %u samples at %u Hz, Uno %u BPM, irregularity %u %%\n",
                count, header[3], header[4], header[5]);
  if (WiFi.status() != WL_CONNECTED) { uno.print("ERR,1\n"); Serial.println("No Wi-Fi -> ERR,1"); return; }

  JsonDocument doc;
  doc["device_id"]  = DEVICE_ID;
  doc["fs"]         = header[3];
  doc["bpm_device"] = header[4];
  doc["irr_device"] = header[5];
  JsonArray arr = doc["samples"].to<JsonArray>();
  for (uint16_t i = 0; i < count; i++) arr.add(samples[i]);
  String body;
  serializeJson(doc, body);                 // about 3 KB for 750 samples

  HTTPClient http;
  http.begin(SERVER_URL);
  http.setConnectTimeout(5000);
  http.setTimeout(10000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", API_KEY);
  uint32_t t0 = millis();
  int code = http.POST(body);
  String reply = (code == 201) ? http.getString() : String();
  http.end();
  Serial.printf("POST -> %d in %lu ms %s\n", code, (unsigned long)(millis() - t0), reply.c_str());
  if (code != 201) { uno.print("ERR,2\n"); return; }

  JsonDocument res;
  if (deserializeJson(res, reply)) { uno.print("ERR,3\n"); return; }
  int id = constrain(res["id"] | 0, 0, 9999);
  int resultCode = constrain(res["code"] | 2, 0, 2);
  float bpm = constrain(res["bpm"] | 0.0f, 0.0f, 255.0f);  // null for POOR_SIGNAL -> 0
  char label[16];
  sanitizeLabel(res["label"] | "UNKNOWN", label, sizeof label);
  uno.printf("RES,%d,%d,%d,%s\n", id, resultCode, (int)lroundf(bpm), label);
  Serial.printf("-> RES,%d,%d,%d,%s\n", id, resultCode, (int)lroundf(bpm), label);
}

void setup() {
  Serial.begin(115200);                     // USB debug log
  uno.setRxBufferSize(1024);                // must come before begin(): a frame is 759 bytes
  uno.begin(38400, SERIAL_8N1, PIN_RX2, PIN_TX2);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.printf("\nWAHHECG bridge: connecting to \"%s\", server %s\n", WIFI_SSID, SERVER_URL);
}

void loop() {
  if (pollFrame()) {
    uploadAndReply();
    while (uno.available()) uno.read();     // drop anything sent during the upload (e.g. a resent copy)
  }
  static uint32_t lastStatus = 0;
  static bool lastUp = false;
  bool up = WiFi.status() == WL_CONNECTED;
  if (millis() - lastStatus > 5000 || up != lastUp) {
    lastStatus = millis();
    lastUp = up;
    uno.print(up ? "WIFI,1\n" : "WIFI,0\n");
    Serial.printf("WiFi %s, IP %s\n", up ? "up" : "down", WiFi.localIP().toString().c_str());
  }
}
