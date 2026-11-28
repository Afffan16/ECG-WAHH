/*
  WAHHECG - Arduino Uno firmware (uno_ecg.ino)
  Portable Wi-Fi ECG monitor, Embedded Systems Design Lab, Bahria University Karachi.

  - Samples the AD8232 on A0 at exactly 250 Hz: Timer1 CTC interrupt + register-level ADC
  - 5-point moving average in the ISR (zero gain at 50 Hz and 100 Hz), 8-bit samples
  - Finite state machine: IDLE -> RECORDING -> UPLOADING -> RESULT
  - 128x64 SSD1306 OLED with U8g2 in page mode (128-byte buffer)
  - Binary frame to the ESP32 over the hardware USART (38400 baud), reply lines back
  - Joystick review (scroll, zoom) of the recording, LEDs and buzzer for the result

  ADC, Timer1, USART and TWI (I2C) are all driven at register level. With the Arduino
  Serial object and the Wire library, global RAM use was 1,769 bytes (86 %); without them
  it is about 1,540 bytes (75 %), under the plan's limit of 1,600 (decision D1).

  Board: Arduino Uno. Library: U8g2 (Library Manager).
  Wiring: HARDWARE/README.md. UNPLUG THE WIRE ON D0 WHILE UPLOADING THIS SKETCH.
  Not a medical device.
*/
#include <Arduino.h>
#include <U8g2lib.h>
#include <util/atomic.h>
#include <stdlib.h>
#include <string.h>

// ---------------------------------------------------------------- settings
const uint8_t PIN_BUTTON    = 2;   // INT0: record button to GND (100 nF across it)
const uint8_t PIN_JOY_SW    = 3;   // joystick press to GND
const uint8_t PIN_LED_GREEN = 4;   // via 220 ohm
const uint8_t PIN_LED_RED   = 5;   // via 220 ohm
const uint8_t PIN_BUZZER    = 6;   // active buzzer module SIG
const uint8_t PIN_LO_PLUS   = 7;   // AD8232 LO+ (HIGH = electrode off)
const uint8_t PIN_LO_MINUS  = 8;   // AD8232 LO-
const uint8_t PIN_JOY_X     = A1;  // read only in RESULT (decision D4)
const uint8_t PIN_JOY_Y     = A2;
// The ECG input is A0, selected directly in ADMUX.

const uint8_t OLED_I2C_ADDR = 0x3C;    // 7-bit address from the I2C scanner (some modules: 0x3D)
const bool BUZZER_ACTIVE_LOW = false;  // true if your buzzer module sounds on LOW
const bool JOY_INVERT_X = false;       // flip if scrolling goes the wrong way
const bool JOY_INVERT_Y = false;       // flip if zoom goes the wrong way

// 1: toggle D9 in the sampling ISR. An oscilloscope on D9 must show 125 Hz (plan 8.1).
#define SAMPLE_RATE_TEST_PIN 0

const uint16_t FS = 250;                       // samples per second
const uint8_t  RECORD_SECONDS = 3;             // 4 s (1000 bytes) is the most the RAM allows
const uint16_t BUF_LEN = FS * RECORD_SECONDS;  // 750 bytes, 8-bit samples (decision D1)

const uint8_t  IRREGULAR_PCT = 20;   // offline rules, same thresholds as the server
const uint8_t  BRADY_BPM = 50;
const uint8_t  TACHY_BPM = 100;

struct Trace {                    // one waveform on the screen (declared before any function)
  uint16_t start;                 // first sample
  uint8_t step;                   // samples per pixel column
  uint8_t cols;                   // columns to draw (max 128)
  bool ring;                      // wrap around the buffer (live view)
  uint8_t lo, span;               // autoscale, computed once per frame
};

// ---------------------------------------------------------------- USART to the ESP32 (Lab 14)
// 38400 baud 8N1. Receive: RX-complete interrupt into a ring buffer. Transmit: polled.
const uint8_t RX_SIZE = 48;       // longest burst: a RES line (28 bytes) + a WIFI line (7)
volatile uint8_t rxBuf[RX_SIZE];
volatile uint8_t rxHead = 0, rxTail = 0;

void uartBegin() {
  UBRR0  = F_CPU / 16 / 38400 - 1;          // 25 -> 38462 baud, 0.16 % error (decision D6)
  UCSR0A = 0;                               // normal speed (U2X0 = 0)
  UCSR0C = _BV(UCSZ01) | _BV(UCSZ00);       // 8 data bits, no parity, 1 stop bit
  UCSR0B = _BV(RXEN0) | _BV(TXEN0) | _BV(RXCIE0);
}

ISR(USART_RX_vect) {
  uint8_t c = UDR0;
  uint8_t next = rxHead + 1;
  if (next == RX_SIZE) next = 0;
  if (next != rxTail) { rxBuf[rxHead] = c; rxHead = next; }  // buffer full: drop the byte
}

int uartRead() {                  // next received byte, or -1
  if (rxTail == rxHead) return -1;
  uint8_t c = rxBuf[rxTail];
  uint8_t next = rxTail + 1;
  rxTail = (next == RX_SIZE) ? 0 : next;
  return c;
}

void uartWrite(uint8_t b) {
  while (!(UCSR0A & _BV(UDRE0))) {}         // wait until the transmit register is empty
  UDR0 = b;
}

// ---------------------------------------------------------------- I2C (TWI) for the OLED (Lab 10)
// Register-level TWI master at 400 kHz, given to U8g2 as its byte-transfer callback.
bool twiOk = true;                // false after a timeout (OLED missing): stop sending

bool twiWait() {                  // wait for TWINT, at most about 2 ms
  for (uint16_t n = 0; n < 4000; n++) if (TWCR & _BV(TWINT)) return true;
  return false;
}

uint8_t oledByteCb(u8x8_t *u8x8, uint8_t msg, uint8_t argInt, void *argPtr) {
  switch (msg) {
    case U8X8_MSG_BYTE_INIT:
      PORTC |= _BV(PC4) | _BV(PC5);         // internal pull-ups on SDA (A4) and SCL (A5)
      TWSR = 0;                             // prescaler 1
      TWBR = (F_CPU / 400000UL - 16) / 2;   // 12 -> 400 kHz SCL
      TWCR = _BV(TWEN);
      break;
    case U8X8_MSG_BYTE_START_TRANSFER:
      TWCR = _BV(TWINT) | _BV(TWSTA) | _BV(TWEN);          // START condition
      twiOk = twiWait();
      if (twiOk) {
        TWDR = u8x8_GetI2CAddress(u8x8);                    // 0x78 = 0x3C << 1, write
        TWCR = _BV(TWINT) | _BV(TWEN);
        twiOk = twiWait();
      }
      break;
    case U8X8_MSG_BYTE_SEND: {
      const uint8_t *p = (const uint8_t *)argPtr;
      while (argInt-- && twiOk) {
        TWDR = *p++;
        TWCR = _BV(TWINT) | _BV(TWEN);
        twiOk = twiWait();
      }
      break;
    }
    case U8X8_MSG_BYTE_END_TRANSFER:
      TWCR = _BV(TWINT) | _BV(TWSTO) | _BV(TWEN);          // STOP condition
      for (uint16_t n = 0; n < 4000 && (TWCR & _BV(TWSTO)); n++) {}
      break;
    case U8X8_MSG_BYTE_SET_DC:
      break;
    default:
      return 0;
  }
  return 1;
}

// U8g2 with the SSD1306 128x64 driver in page mode ("_1": 128-byte buffer) on our TWI driver.
class OledTwi : public U8G2 {
 public:
  OledTwi() : U8G2() {
    u8g2_Setup_ssd1306_i2c_128x64_noname_1(&u8g2, U8G2_R0, oledByteCb, u8x8_gpio_and_delay_arduino);
  }
};
OledTwi oled;

// ---------------------------------------------------------------- sampling (Labs 6 and 9)
// Not volatile: the main code reads it only after taking an atomic snapshot of writeIdx,
// and ATOMIC_BLOCK acts as a compiler memory barrier.
uint8_t ecg[BUF_LEN];
volatile uint16_t writeIdx = 0;
volatile bool recording = false;   // true: fill ecg[] once from 0 to BUF_LEN-1
volatile bool recordDone = false;  // set by the ISR when the recording is complete

void startSampling() {
  ADMUX  = _BV(REFS0);                                        // AVcc (5 V) reference, channel A0
  ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);  // ADC on, 16 MHz / 128 = 125 kHz
  ADCSRA |= _BV(ADSC);                                        // first conversion
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    TCCR1A = 0;
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);  // CTC mode 4, prescaler 64
    OCR1A  = 999;                                 // 250 kHz / 1000 = 250 Hz
    TCNT1  = 0;
    TIFR1  = _BV(OCF1A);                          // clear any old match flag
    TIMSK1 = _BV(OCIE1A);                         // enable compare-match A interrupt
  }
}

void stopSampling() {
  TIMSK1 = 0;                     // no more sampling interrupts
  TCCR1B = 0;                     // stop Timer1
  while (ADCSRA & _BV(ADSC)) {}   // let the last conversion finish before any analogRead()
}

ISR(TIMER1_COMPA_vect) {
  static uint16_t ring[5];        // last 5 raw readings
  static uint16_t sum = 0;
  static uint8_t pos = 0;

  uint16_t raw = ADC;             // result of the conversion started 4 ms ago
  ADCSRA |= _BV(ADSC);            // start the next one: samples stay exactly 4 ms apart

  sum += raw - ring[pos];         // 5-point moving average (decision D5)
  ring[pos] = raw;
  if (++pos == 5) pos = 0;
  uint8_t s = sum / 20;           // /5 (average) then /4 (10-bit -> 8-bit)

  if (recording) {                // RECORDING: fill the buffer once
    ecg[writeIdx] = s;
    if (++writeIdx == BUF_LEN) { recording = false; recordDone = true; }
  } else if (!recordDone) {       // IDLE: ring buffer for the live view
    ecg[writeIdx] = s;
    if (++writeIdx == BUF_LEN) writeIdx = 0;
  }                               // after recordDone: keep the recording untouched
#if SAMPLE_RATE_TEST_PIN
  PINB = _BV(PINB1);              // toggle D9
#endif
}

uint16_t snapshotWriteIdx() {
  uint16_t w;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { w = writeIdx; }
  return w;
}

void beginRecording() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = true; }
}

void restartLive() {              // RESULT -> IDLE, or after an aborted recording
  stopSampling();
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = false; }
  startSampling();
}

// ---------------------------------------------------------------- record button (INT0)
volatile bool buttonFlag = false;

void onButton() {                 // falling edge
  static uint32_t last = 0;
  uint32_t now = millis();        // readable in an ISR; it just doesn't advance during it
  if (now - last > 250) buttonFlag = true;
  last = now;                     // every bounce restarts the 250 ms quiet period
}

bool takeButtonPress() {
  if (!buttonFlag) return false;
  buttonFlag = false;
  return digitalRead(PIN_BUTTON) == LOW;  // a release bounce is a short glitch; a real press is still held
}

// ---------------------------------------------------------------- electrodes
bool leadsOff = false;            // debounced: must be stable for 100 ms
uint32_t leadsStableSince = 0;

bool leadsOffRaw() { return digitalRead(PIN_LO_PLUS) == HIGH || digitalRead(PIN_LO_MINUS) == HIGH; }

void updateLeads() {
  bool raw = leadsOffRaw();
  if (raw == leadsOff) { leadsStableSince = millis(); return; }
  if (millis() - leadsStableSince >= 100) leadsOff = raw;
}

// ---------------------------------------------------------------- analysis (plan B1.6)
const uint8_t MAX_PEAKS = 16;     // 3 s at up to 300 BPM
uint16_t peaks[MAX_PEAKS];
uint8_t peakCount, bpm, irregPct;

uint8_t findRPeaks(const uint8_t *x, uint16_t n, uint16_t *out, uint8_t maxOut) {
  int16_t maxSlope = 0;
  for (uint16_t i = 2; i < n - 2; i++) {
    int16_t d = (int16_t)x[i + 2] - x[i - 2];  // slope over 16 ms
    if (d > maxSlope) maxSlope = d;
  }
  if (maxSlope < 6) return 0;                  // flat signal: no beats
  int16_t thr = maxSlope / 2;

  uint8_t count = 0;
  uint16_t i = 2;
  while (i < n - 2 && count < maxOut) {
    if ((int16_t)x[i + 2] - x[i - 2] >= thr) {
      uint16_t best = i, end = min(n, (uint16_t)(i + 25));  // search the next 100 ms
      for (uint16_t j = i; j < end; j++) if (x[j] > x[best]) best = j;
      out[count++] = best;
      i = best + 50;                           // 200 ms refractory period
    } else {
      i++;
    }
  }
  return count;
}

void analyseRecording() {
  peakCount = findRPeaks(ecg, BUF_LEN, peaks, MAX_PEAKS);
  bpm = 0; irregPct = 0;
  if (peakCount < 2) return;
  uint16_t rrMin = 0xFFFF, rrMax = 0;
  uint32_t rrSum = 0;
  for (uint8_t k = 1; k < peakCount; k++) {
    uint16_t rr = peaks[k] - peaks[k - 1];     // in samples (4 ms each)
    rrSum += rr;
    if (rr < rrMin) rrMin = rr;
    if (rr > rrMax) rrMax = rr;
  }
  uint16_t rrMean = rrSum / (peakCount - 1);
  bpm = min(255UL, 60UL * FS / rrMean);        // e.g. 15000 / 208 samples = 72 BPM
  if (peakCount >= 3) irregPct = min(255UL, (uint32_t)(rrMax - rrMin) * 100 / rrMean);
}

// ---------------------------------------------------------------- UART link (Lab 14, plan B2)
char lineBuf[32];                 // one reply line from the ESP32
bool wifiOk = false;
uint32_t lastWifiLine = 0;

void sendFrame() {                // 759 bytes, about 0.2 s at 38400 baud
  uint8_t header[6] = { 'E', highByte(BUF_LEN), lowByte(BUF_LEN), (uint8_t)FS, bpm, irregPct };
  uint8_t chk = 0;
  uartWrite(0xAA);
  uartWrite(0x55);
  for (uint8_t b : header) { uartWrite(b); chk ^= b; }
  for (uint16_t i = 0; i < BUF_LEN; i++) { uartWrite(ecg[i]); chk ^= ecg[i]; }
  uartWrite(chk);
}

bool readLine() {                 // non-blocking; true when a complete line is in lineBuf
  static uint8_t len = 0;
  int c;
  while ((c = uartRead()) >= 0) {
    if (c == '\n') { lineBuf[len] = '\0'; len = 0; return true; }
    if (c != '\r' && len < sizeof(lineBuf) - 1) lineBuf[len++] = (char)c;
  }
  return false;
}

// ---------------------------------------------------------------- result
uint16_t resId;
uint8_t resCode;                  // 0 normal, 1 abnormal, 2 poor signal
uint8_t resBpm;
char resLabel[16];
bool resOffline;

bool parseResult(const char *s) { // "RES,4821,0,72,NORMAL"
  if (strncmp(s, "RES,", 4) != 0) return false;
  char *p;
  unsigned long id = strtoul(s + 4, &p, 10);
  if (*p != ',') return false;
  unsigned long code = strtoul(p + 1, &p, 10);
  if (*p != ',') return false;
  unsigned long b = strtoul(p + 1, &p, 10);
  if (*p != ',' || p[1] == '\0' || id > 9999 || code > 2) return false;
  resId = id; resCode = code; resBpm = min(b, 255UL);
  strncpy(resLabel, p + 1, sizeof(resLabel) - 1);
  resLabel[sizeof(resLabel) - 1] = '\0';
  return true;
}

void setOfflineResult() {         // the Uno's own rules when the server can't be reached
  resId = 0; resBpm = bpm;
  if (peakCount < 2)                { resCode = 2; strcpy_P(resLabel, PSTR("NO_BEATS")); }
  else if (irregPct > IRREGULAR_PCT) { resCode = 1; strcpy_P(resLabel, PSTR("IRREGULAR")); }
  else if (bpm < BRADY_BPM)         { resCode = 1; strcpy_P(resLabel, PSTR("BRADYCARDIA")); }
  else if (bpm > TACHY_BPM)         { resCode = 1; strcpy_P(resLabel, PSTR("TACHYCARDIA")); }
  else                              { resCode = 0; strcpy_P(resLabel, PSTR("NORMAL")); }
}

// ---------------------------------------------------------------- LEDs and buzzer
uint8_t beepToggles = 0;          // remaining on/off changes of the beep pattern
uint32_t beepAt = 0;

void setBuzzer(bool on) { digitalWrite(PIN_BUZZER, (on != BUZZER_ACTIVE_LOW) ? HIGH : LOW); }

void outputsOff() {
  digitalWrite(PIN_LED_GREEN, LOW);
  digitalWrite(PIN_LED_RED, LOW);
  setBuzzer(false);
  beepToggles = 0;
}

void startBeeps(uint8_t n) { beepToggles = 2 * n; beepAt = millis(); setBuzzer(true); }

void updateBuzzer() {             // non-blocking 150 ms on / 150 ms off
  if (beepToggles == 0 || millis() - beepAt < 150) return;
  beepAt = millis();
  beepToggles--;
  setBuzzer(beepToggles != 0 && (beepToggles & 1) == 0);
}

// ---------------------------------------------------------------- joystick review (plan B1.8)
const uint8_t ZOOM_STEPS[] = { 6, 4, 2, 1 };  // samples per column: 3, 2, 1, 0.5 s on screen
uint8_t zoomIdx = 0;
uint16_t viewStart = 0;
uint16_t joyRestX = 512, joyRestY = 512;
uint32_t joyLastRead = 0;
bool zoomArmed = true;

uint16_t visibleSamples(uint8_t step) { uint16_t v = 128u * step; return v > BUF_LEN ? BUF_LEN : v; }
uint16_t maxStart(uint8_t step) { return BUF_LEN - visibleSamples(step); }

void calibrateJoystick() {        // in setup(), before sampling starts
  uint32_t sx = 0, sy = 0;
  for (uint8_t i = 0; i < 16; i++) { sx += analogRead(PIN_JOY_X); sy += analogRead(PIN_JOY_Y); delay(2); }
  joyRestX = sx / 16;
  joyRestY = sy / 16;
}

void handleJoystick() {           // analogRead() is safe here: sampling is stopped
  if (digitalRead(PIN_JOY_SW) == LOW) { zoomIdx = 0; viewStart = 0; return; }
  if (millis() - joyLastRead < 120) return;
  joyLastRead = millis();
  int dx = (int)analogRead(PIN_JOY_X) - (int)joyRestX;
  int dy = (int)analogRead(PIN_JOY_Y) - (int)joyRestY;
  if (JOY_INVERT_X) dx = -dx;
  if (JOY_INVERT_Y) dy = -dy;
  uint8_t step = ZOOM_STEPS[zoomIdx];

  if (dx > 200 || dx < -200) {    // scroll by 16 columns
    int32_t s = (int32_t)viewStart + (dx > 0 ? 16 : -16) * (int32_t)step;
    viewStart = constrain(s, 0, (int32_t)maxStart(step));
  }
  if (dy > 200 || dy < -200) {    // zoom: one step per push, keeping the centre in view
    if (zoomArmed) {
      zoomArmed = false;
      uint8_t idx = zoomIdx;
      if (dy > 0 && idx < sizeof(ZOOM_STEPS) - 1) idx++;
      else if (dy < 0 && idx > 0) idx--;
      if (idx != zoomIdx) {
        uint16_t centre = viewStart + visibleSamples(step) / 2;
        zoomIdx = idx;
        uint8_t ns = ZOOM_STEPS[zoomIdx];
        int32_t s = (int32_t)centre - visibleSamples(ns) / 2;
        viewStart = constrain(s, 0, (int32_t)maxStart(ns));
      }
    }
  } else if (dy > -100 && dy < 100) {
    zoomArmed = true;             // back near the centre: the next push zooms again
  }
}

// ---------------------------------------------------------------- drawing (Labs 3 and 10)
const __FlashStringHelper *msgText = nullptr;
uint32_t msgUntil = 0;

void showMessage(const __FlashStringHelper *m, uint16_t ms = 2500) { msgText = m; msgUntil = millis() + ms; }

bool messageActive() {
  if (msgText && (int32_t)(millis() - msgUntil) >= 0) msgText = nullptr;
  return msgText != nullptr;
}

void drawMessage() {              // bottom line, drawn over the waveform
  oled.setDrawColor(0);
  oled.drawBox(0, 53, 128, 11);
  oled.setDrawColor(1);
  oled.drawHLine(0, 53, 128);
  oled.setCursor(2, 54);
  oled.print(msgText);
}

void printTenths(uint16_t tenths) { oled.print(tenths / 10); oled.print('.'); oled.print(tenths % 10); }

void printLabel(const char *s) {  // "ECTOPIC_BEATS" -> "ECTOPIC BEATS"
  for (; *s; s++) oled.print(*s == '_' ? ' ' : *s);
}

inline uint8_t sampleAt(const Trace &t, uint16_t i) {
  uint16_t k = t.start + i;
  if (t.ring && k >= BUF_LEN) k -= BUF_LEN;
  return ecg[k];
}

void autoscale(Trace &t) {
  uint8_t lo = 255, hi = 0;
  uint16_t n = (uint16_t)t.cols * t.step;
  for (uint16_t i = 0; i < n; i++) {
    uint8_t v = sampleAt(t, i);
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (n == 0) { lo = 0; hi = 0; }
  t.lo = lo;
  t.span = max(hi - lo, 8);
}

// Min/max per column, like a digital oscilloscope, so no R peak is skipped.
void drawTrace(const Trace &t, uint8_t top, uint8_t bottom) {
  uint8_t h = bottom - top;
  for (uint8_t x = 0; x < t.cols; x++) {
    uint8_t cMin = 255, cMax = 0;
    for (uint8_t j = 0; j < t.step; j++) {
      uint8_t v = sampleAt(t, (uint16_t)x * t.step + j);
      if (v < cMin) cMin = v;
      if (v > cMax) cMax = v;
    }
    uint8_t yTop = bottom - (uint16_t)(cMax - t.lo) * h / t.span;
    uint8_t yBot = bottom - (uint16_t)(cMin - t.lo) * h / t.span;
    oled.drawVLine(x, yTop, yBot - yTop + 1);
  }
}

void drawSplash() {
  oled.firstPage();
  do {
    oled.setCursor(43, 8);  oled.print(F("WAHHECG"));
    oled.setCursor(10, 24); oled.print(F("Wi-Fi ECG monitor"));
    oled.setCursor(4, 44);  oled.print(F("Not a medical device"));
  } while (oled.nextPage());
}

void drawIdle() {
  uint16_t w = snapshotWriteIdx();   // the ISR only overwrites samples older than the window
  Trace t = { (uint16_t)((w + BUF_LEN - 512) % BUF_LEN), 4, 128, true, 0, 0 };
  autoscale(t);
  bool msg = messageActive();
  oled.firstPage();
  do {
    oled.setCursor(0, 0);  oled.print(F("READY"));
    oled.setCursor(42, 0); oled.print(wifiOk ? F("W:OK") : F("W:--"));
    oled.setCursor(80, 0); oled.print(leadsOff ? F("LEAD OFF") : F("LEAD OK"));
    drawTrace(t, 12, 63);
    if (msg) drawMessage();
  } while (oled.nextPage());
}

void drawRecording() {
  uint16_t w = snapshotWriteIdx();
  uint16_t start = w > 512 ? w - 512 : 0;
  Trace t = { start, 4, (uint8_t)((w - start) / 4), false, 0, 0 };
  autoscale(t);
  oled.firstPage();
  do {
    oled.setCursor(0, 0);
    oled.print(F("REC "));
    printTenths((uint32_t)w * 10 / FS);
    oled.print('/');
    printTenths(RECORD_SECONDS * 10);
    oled.print('s');
    oled.drawFrame(80, 1, 48, 8);
    oled.drawBox(80, 1, (uint32_t)w * 48 / BUF_LEN, 8);
    drawTrace(t, 12, 63);
  } while (oled.nextPage());
}

uint8_t attempts;                 // frame send attempts (max 3)
bool gotAck;
uint32_t t0;                      // start of the current wait

void drawUploading() {
  oled.firstPage();
  do {
    oled.setCursor(0, 0);
    oled.print(F("UPLOADING try "));
    oled.print(attempts);
    oled.print(F("/3"));
    oled.setCursor(0, 14);
    if (peakCount < 2) oled.print(F("Uno: no beats found"));
    else { oled.print(F("Uno: ")); oled.print(bpm); oled.print(F(" BPM  irr ")); oled.print(irregPct); oled.print('%'); }
    oled.setCursor(0, 28);
    if (gotAck) { oled.print(F("Server: waiting ")); oled.print((millis() - t0) / 1000); oled.print('s'); }
    else oled.print(F("Sending to ESP32..."));
    oled.setCursor(0, 44);
    oled.print(wifiOk ? F("Wi-Fi connected") : F("Wi-Fi not connected"));
  } while (oled.nextPage());
}

void drawReview() {
  uint8_t step = ZOOM_STEPS[zoomIdx];
  uint16_t avail = (BUF_LEN - viewStart) / step;
  Trace t = { viewStart, step, (uint8_t)min(128u, avail), false, 0, 0 };
  autoscale(t);
  bool msg = messageActive();
  oled.firstPage();
  do {
    oled.setCursor(0, 0);
    if (resOffline) oled.print(F("OFFLINE"));
    else { oled.print(F("ID ")); oled.print(resId); }
    oled.setCursor(74, 0);
    if (resBpm) { oled.print(resBpm); oled.print(F(" BPM")); } else oled.print(F("-- BPM"));
    oled.setCursor(0, 10);
    if (resCode == 2) oled.print(F("Re-record"));
    else printLabel(resLabel);
    oled.setCursor(104, 10);
    printTenths((uint32_t)visibleSamples(step) * 10 / FS);
    oled.print('s');
    for (uint8_t k = 0; k < peakCount; k++) {   // tick above each R peak found by the Uno
      if (peaks[k] < viewStart) continue;
      uint16_t x = (peaks[k] - viewStart) / step;
      if (x < t.cols) oled.drawVLine(x, 21, 3);
    }
    drawTrace(t, 25, 63);
    if (msg) drawMessage();
  } while (oled.nextPage());
}

// ---------------------------------------------------------------- state machine (Lab 5)
enum State : uint8_t { IDLE, RECORDING, UPLOADING, RESULT };
State state = IDLE;

// offlineWhy: reason shown on the bottom line when the server result is not available.
void enterResult(const __FlashStringHelper *offlineWhy) {
  resOffline = offlineWhy != nullptr;
  if (resOffline) setOfflineResult();
  digitalWrite(PIN_LED_GREEN, resCode == 0 ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, resCode == 1 ? HIGH : LOW);
  if (resCode == 1) startBeeps(3);
  if (resOffline) showMessage(offlineWhy, 6000);
  else if (resCode == 2) showMessage(F("Poor signal"));
  zoomIdx = 0;
  viewStart = 0;
  zoomArmed = true;
  state = RESULT;
}

const __FlashStringHelper *errReason(char n) {  // "ERR,<n>" from the ESP32
  if (n == '1') return F("No Wi-Fi");
  if (n == '2') return F("Server error/timeout");
  if (n == '3') return F("Bad server reply");
  return F("Upload failed");
}

void retryOrGiveUp(const __FlashStringHelper *why) {
  if (attempts < 3) { attempts++; gotAck = false; sendFrame(); t0 = millis(); }
  else enterResult(why);          // offline: use the Uno's own result
}

void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_JOY_SW, INPUT_PULLUP);
  pinMode(PIN_LO_PLUS, INPUT);
  pinMode(PIN_LO_MINUS, INPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  outputsOff();
#if SAMPLE_RATE_TEST_PIN
  pinMode(9, OUTPUT);
#endif
  uartBegin();                    // to the ESP32 (decision D6)

  oled.setI2CAddress(OLED_I2C_ADDR * 2);  // U8g2 stores the 8-bit (shifted) address
  oled.begin();                   // runs U8X8_MSG_BYTE_INIT: TWI at 400 kHz
  oled.setFont(u8g2_font_6x10_tr);
  oled.setFontPosTop();
  drawSplash();

  calibrateJoystick();            // analogRead() is still allowed: sampling not started yet
  leadsOff = leadsOffRaw();
  attachInterrupt(digitalPinToInterrupt(PIN_BUTTON), onButton, FALLING);
  delay(1500);
  startSampling();
}

void loop() {
  bool lineReady = readLine();
  if (lineReady && strncmp(lineBuf, "WIFI,", 5) == 0) {
    wifiOk = (lineBuf[5] == '1');
    lastWifiLine = millis();
  }
  // ESP32 silent for 12 s: no Wi-Fi status. Not while uploading: the ESP32 sends no
  // status lines during an HTTP request, which can take up to 15 s.
  if (state != UPLOADING && millis() - lastWifiLine > 12000) wifiOk = false;
  updateLeads();

  switch (state) {
    case IDLE:
      if (takeButtonPress()) {
        if (leadsOff) showMessage(F("Check electrodes"));
        else { msgText = nullptr; beginRecording(); state = RECORDING; }
      }
      if (state == IDLE) drawIdle();
      break;

    case RECORDING:
      buttonFlag = false;         // ignore presses while recording
      if (leadsOff) {
        restartLive();
        showMessage(F("Lead off - aborted"));
        state = IDLE;
      } else if (recordDone) {
        stopSampling();           // frees the ADC for the joystick (decision D4)
        analyseRecording();
        attempts = 1; gotAck = false;
        drawUploading();
        sendFrame();
        t0 = millis();
        state = UPLOADING;
      } else {
        drawRecording();
      }
      break;

    case UPLOADING:
      buttonFlag = false;
      if (lineReady) {
        if (strcmp(lineBuf, "ACK") == 0)            { gotAck = true; t0 = millis(); }
        else if (strcmp(lineBuf, "NAK") == 0)       retryOrGiveUp(F("Link error (NAK)"));
        else if (parseResult(lineBuf))              enterResult(nullptr);
        else if (strncmp(lineBuf, "ERR,", 4) == 0)  enterResult(errReason(lineBuf[4]));
      }
      if (state == UPLOADING) {
        if (!gotAck && millis() - t0 > 1000) retryOrGiveUp(F("No reply from ESP32"));
        else if (gotAck && millis() - t0 > 20000) enterResult(F("Server timeout"));
      }
      if (state == UPLOADING) drawUploading();
      break;

    case RESULT:
      handleJoystick();
      updateBuzzer();
      if (takeButtonPress()) {
        outputsOff();
        msgText = nullptr;
        restartLive();
        state = IDLE;
      } else {
        drawReview();
      }
      break;
  }
}
