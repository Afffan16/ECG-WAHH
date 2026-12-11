/*
  WAHHECG - Arduino Uno firmware (uno_ecg.ino), LED version (no OLED)
  Portable Wi-Fi ECG monitor, Embedded Systems Design Lab, Bahria University Karachi.

  - Samples the AD8232 on A0 at exactly 250 Hz: Timer1 CTC interrupt + register-level ADC
  - 5-point moving average in the ISR (zero gain at 50 Hz and 100 Hz), 8-bit samples
  - Finite state machine: IDLE -> RECORDING -> UPLOADING -> RESULT -> IDLE
  - Binary frame to the ESP32 over the hardware USART (38400 baud), reply lines back
  - Every recording goes to the server; results and states are shown with the two LEDs
    and the buzzer. The recordings themselves are viewed on the web dashboard.

  LED and buzzer codes:
    IDLE, electrodes on, Wi-Fi up     green blink every 2 s
    IDLE, electrodes on, Wi-Fi down   red blink every 2 s
    IDLE, an electrode off            red blinks once per second
    Button pressed with electrode off 2 beeps (no recording)
    RECORDING (3 s)                   1 beep, green steady
    UPLOADING                         green and red alternate quickly
    RESULT normal                     green steady, 1 beep
    RESULT abnormal                   red steady, 3 beeps
    RESULT poor signal                both blink together, 2 beeps
    RESULT offline (server not reached): the same colour, but blinking once per second;
                                      the label comes from the Uno's own rules
  The result stays for RESULT_HOLD_MS (or until the button is pressed), then IDLE again.

  Board: Arduino Uno. No libraries needed.
  Wiring: HARDWARE/README.md (the OLED and the joystick are no longer used).
  UNPLUG THE WIRE ON D0 WHILE UPLOADING THIS SKETCH.
  Not a medical device.
*/
#include <Arduino.h>
#include <util/atomic.h>
#include <stdlib.h>
#include <string.h>

// ---------------------------------------------------------------- settings
const uint8_t PIN_BUTTON    = 2;   // INT0: record button to GND (100 nF across it)
const uint8_t PIN_LED_GREEN = 4;   // via 220 ohm
const uint8_t PIN_LED_RED   = 5;   // via 220 ohm
const uint8_t PIN_BUZZER    = 6;   // active buzzer module SIG
const uint8_t PIN_LO_PLUS   = 7;   // AD8232 LO+ (HIGH = electrode off)
const uint8_t PIN_LO_MINUS  = 8;   // AD8232 LO-
// The ECG input is A0, selected directly in ADMUX.

const bool BUZZER_ACTIVE_LOW = false;  // true if your buzzer module sounds on LOW
const uint32_t RESULT_HOLD_MS = 15000; // how long the result LEDs stay on

// 1: toggle D9 in the sampling ISR. An oscilloscope on D9 must show 125 Hz (plan 8.1).
#define SAMPLE_RATE_TEST_PIN 0

const uint16_t FS = 250;                       // samples per second
const uint8_t  RECORD_SECONDS = 3;             // the server accepts 1-4 s (250-1000 samples)
const uint16_t BUF_LEN = FS * RECORD_SECONDS;  // 750 bytes, 8-bit samples

const uint8_t  IRREGULAR_PCT = 20;   // offline rules, same thresholds as the server
const uint8_t  BRADY_BPM = 50;
const uint8_t  TACHY_BPM = 100;

// ---------------------------------------------------------------- USART to the ESP32
// 38400 baud 8N1. Receive: RX-complete interrupt into a ring buffer. Transmit: polled.
const uint8_t RX_SIZE = 48;       // longest burst: a RES line (28 bytes) + a WIFI line (7)
volatile uint8_t rxBuf[RX_SIZE];
volatile uint8_t rxHead = 0, rxTail = 0;

void uartBegin() {
  UBRR0  = F_CPU / 16 / 38400 - 1;          // 25 -> 38462 baud, 0.16 % error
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

// ---------------------------------------------------------------- sampling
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
  while (ADCSRA & _BV(ADSC)) {}   // let the last conversion finish
}

ISR(TIMER1_COMPA_vect) {
  static uint16_t ring[5];        // last 5 raw readings
  static uint16_t sum = 0;
  static uint8_t pos = 0;

  uint16_t raw = ADC;             // result of the conversion started 4 ms ago
  ADCSRA |= _BV(ADSC);            // start the next one: samples stay exactly 4 ms apart

  sum += raw - ring[pos];         // 5-point moving average
  ring[pos] = raw;
  if (++pos == 5) pos = 0;
  uint8_t s = sum / 20;           // /5 (average) then /4 (10-bit -> 8-bit)

  if (recording) {                // RECORDING: fill the buffer once
    ecg[writeIdx] = s;
    if (++writeIdx == BUF_LEN) { recording = false; recordDone = true; }
  }                               // IDLE: the filter keeps running so the first samples are settled
#if SAMPLE_RATE_TEST_PIN
  PINB = _BV(PINB1);              // toggle D9
#endif
}

void beginRecording() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = true; }
}

void restartLive() {              // back to IDLE, or after an aborted recording
  stopSampling();
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = false; }
  startSampling();
}

// ---------------------------------------------------------------- record button (INT0)
volatile bool buttonFlag = false;

void onButton() {                 // falling edge
  static uint32_t last = 0;
  uint32_t now = millis();
  if (now - last > 250) buttonFlag = true;
  last = now;                     // every bounce restarts the 250 ms quiet period
}

bool takeButtonPress() {
  if (!buttonFlag) return false;
  buttonFlag = false;
  return digitalRead(PIN_BUTTON) == LOW;  // a release bounce is short; a real press is still held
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

// ---------------------------------------------------------------- UART link (plan B2)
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
uint8_t resCode;                  // 0 normal, 1 abnormal, 2 poor signal
bool resOffline;

// "RES,<id>,<code>,<bpm>,<label>": only the code is needed; the web dashboard shows the rest.
bool parseResult(const char *s) {
  if (strncmp(s, "RES,", 4) != 0) return false;
  char *p;
  strtoul(s + 4, &p, 10);                     // sample ID (not shown on the device)
  if (*p != ',') return false;
  unsigned long code = strtoul(p + 1, &p, 10);
  if (*p != ',' || code > 2) return false;
  resCode = code;
  return true;
}

void setOfflineResult() {         // the Uno's own rules when the server can't be reached
  if (peakCount < 2)                 resCode = 2;
  else if (irregPct > IRREGULAR_PCT) resCode = 1;
  else if (bpm < BRADY_BPM)          resCode = 1;
  else if (bpm > TACHY_BPM)          resCode = 1;
  else                               resCode = 0;
}

// ---------------------------------------------------------------- LEDs and buzzer
uint8_t beepToggles = 0;          // remaining on/off changes of the beep pattern
uint32_t beepAt = 0;

void setBuzzer(bool on) { digitalWrite(PIN_BUZZER, (on != BUZZER_ACTIVE_LOW) ? HIGH : LOW); }

void setLeds(bool green, bool red) {
  digitalWrite(PIN_LED_GREEN, green ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, red ? HIGH : LOW);
}

void startBeeps(uint8_t n) { beepToggles = 2 * n; beepAt = millis(); setBuzzer(true); }

void updateBuzzer() {             // non-blocking 150 ms on / 150 ms off
  if (beepToggles == 0 || millis() - beepAt < 150) return;
  beepAt = millis();
  beepToggles--;
  setBuzzer(beepToggles != 0 && (beepToggles & 1) == 0);
}

// ---------------------------------------------------------------- state machine
enum State : uint8_t { IDLE, RECORDING, UPLOADING, RESULT };
State state = IDLE;
uint32_t resultAt = 0;

void updateLeds() {
  uint32_t t = millis();
  switch (state) {
    case IDLE:
      if (leadsOff) setLeds(false, t % 1000 < 500);
      else { bool flash = t % 2000 < 80; setLeds(wifiOk && flash, !wifiOk && flash); }
      break;
    case RECORDING:
      setLeds(true, false);
      break;
    case UPLOADING: {
      bool a = t % 300 < 150;
      setLeds(a, !a);
      break;
    }
    case RESULT: {
      bool on = resOffline ? (t % 1000 < 500) : true;
      if (resCode == 0)      setLeds(on, false);
      else if (resCode == 1) setLeds(false, on);
      else { bool f = t % 500 < 250; setLeds(f, f); }
      break;
    }
  }
}

void enterResult(bool offline) {
  resOffline = offline;
  if (offline) setOfflineResult();
  startBeeps(resCode == 0 ? 1 : resCode == 1 ? 3 : 2);
  resultAt = millis();
  state = RESULT;
}

uint8_t attempts;                 // frame send attempts (max 3)
bool gotAck;
uint32_t t0;                      // start of the current wait

void retryOrGiveUp() {
  if (attempts < 3) { attempts++; gotAck = false; sendFrame(); t0 = millis(); }
  else enterResult(true);         // offline: use the Uno's own result
}

void backToIdle() {
  setLeds(false, false);
  restartLive();
  state = IDLE;
}

void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LO_PLUS, INPUT);
  pinMode(PIN_LO_MINUS, INPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  setBuzzer(false);
#if SAMPLE_RATE_TEST_PIN
  pinMode(9, OUTPUT);
#endif
  uartBegin();                    // to the ESP32

  setLeds(true, true);            // start-up: both LEDs and one beep for 0.5 s
  setBuzzer(true);
  delay(150);
  setBuzzer(false);
  delay(350);
  setLeds(false, false);

  leadsOff = leadsOffRaw();
  attachInterrupt(digitalPinToInterrupt(PIN_BUTTON), onButton, FALLING);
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
  updateBuzzer();

  switch (state) {
    case IDLE:
      if (takeButtonPress()) {
        if (leadsOff) startBeeps(2);
        else { startBeeps(1); beginRecording(); state = RECORDING; }
      }
      break;

    case RECORDING:
      buttonFlag = false;         // ignore presses while recording
      if (leadsOff) {
        restartLive();
        startBeeps(2);            // aborted: an electrode came off
        state = IDLE;
      } else if (recordDone) {
        stopSampling();
        analyseRecording();
        attempts = 1; gotAck = false;
        sendFrame();
        t0 = millis();
        state = UPLOADING;
      }
      break;

    case UPLOADING:
      buttonFlag = false;
      if (lineReady) {
        if (strcmp(lineBuf, "ACK") == 0)            { gotAck = true; t0 = millis(); }
        else if (strcmp(lineBuf, "NAK") == 0)       retryOrGiveUp();
        else if (parseResult(lineBuf))              enterResult(false);
        else if (strncmp(lineBuf, "ERR,", 4) == 0)  enterResult(true);
      }
      if (state == UPLOADING) {
        if (!gotAck && millis() - t0 > 1000) retryOrGiveUp();       // no reply from the ESP32
        else if (gotAck && millis() - t0 > 20000) enterResult(true); // server timeout
      }
      break;

    case RESULT:
      if (takeButtonPress() || millis() - resultAt > RESULT_HOLD_MS) backToIdle();
      break;
  }
  updateLeds();
}
