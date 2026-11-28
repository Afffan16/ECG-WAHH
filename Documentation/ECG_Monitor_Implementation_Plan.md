# Portable Wi-Fi ECG Monitor with Arrhythmia Detection: Implementation Plan

Embedded Systems Design Lab, Bahria University Karachi Campus

Team: Huzaifa Rehman (02-131242-027), Muhammad Affan bin Aamir (02-131242-064), Waqas (02-131242-122), Syed Muhammad Hasan (02-131242-102)

Sources: the team's proposal (`ECG_Monitor_Proposal (1).docx`), the [ECGo project on Devpost](https://devpost.com/software/ecgo) and the [ECGo source code on GitHub](https://github.com/fightingj305/ecgo).

> **Not a medical device.** This is a student project. Its results must not be used to diagnose or treat anyone.

---

## Contents

1. [Project summary](#1-project-summary)
2. [What we take from ECGo and what we change](#2-what-we-take-from-ecgo-and-what-we-change)
3. [System architecture](#3-system-architecture)
4. [Design decisions and constraints](#4-design-decisions-and-constraints)
5. [Components list](#5-components-list)
6. [Part A: Hardware](#part-a-hardware)
7. [Part B: Software](#part-b-software)
8. [Part C: Testing and validation](#8-testing-and-validation)
9. [Project plan and milestones](#9-project-plan-and-milestones)
10. [Safety and privacy](#10-safety-and-privacy)
11. [Troubleshooting](#11-troubleshooting)
12. [Stretch goals](#12-stretch-goals)
13. [References](#13-references)

---

## 1. Project summary

Three electrodes on the chest feed an AD8232 ECG module. An Arduino Uno samples the AD8232 output at a fixed 250 samples per second using a Timer1 interrupt. A push button (external interrupt INT0) starts a 3-second recording. The live waveform, heart rate (BPM) and results appear on a 0.96" I2C OLED. A joystick scrolls and zooms the recorded waveform.

After a recording, the Uno finds the R peaks, computes BPM and how uneven the R-R intervals are, then sends the samples over UART to an ESP32. The ESP32 uploads them over Wi-Fi (HTTP) to a Python server. The server checks signal quality, classifies the rhythm, stores the record in a database and returns a 4-digit sample ID with the result. The OLED shows the ID and result. A red LED and buzzer warn about an abnormal result; a green LED shows a normal one. Anyone with the sample ID can view the stored recording on a web page.

The Uno firmware is a finite state machine with four states: **IDLE, RECORDING, UPLOADING, RESULT**. The whole device runs on batteries and is never connected to mains power while electrodes are attached.

### Course labs covered

| Lab | Topic | Where it appears in this project |
|---|---|---|
| Lab 3 | LCD / display | SSD1306 OLED driven with the U8g2 library: waveform, BPM, status |
| Lab 5 | Finite state machine | Uno main loop: IDLE → RECORDING → UPLOADING → RESULT |
| Lab 6 | ADC and analog sensors | AD8232 on A0 (register-level ADC), joystick on A1/A2 (`analogRead`) |
| Lab 9 | Interrupts and timers | Timer1 CTC interrupt at 250 Hz for sampling; INT0 interrupt for the record button |
| Lab 10 | I2C | OLED on the Uno's TWI bus (A4/A5) at 400 kHz |
| Lab 14 | USART | Uno hardware USART ↔ ESP32 UART2, framed binary protocol with checksum |

---

## 2. What we take from ECGo and what we change

ECGo is a TreeHacks 2025 project. An ESP32 read an AD8232 for 3 seconds, showed the waveform on two OLEDs and sent the samples to an InfluxDB cloud database. A server script ran a transformer-based model trained on MIT-BIH and wrote a diagnosis back to the database. This section uses the [Devpost write-up](https://devpost.com/software/ecgo) and the [source code on GitHub](https://github.com/fightingj305/ecgo), last updated in February 2025.

| Aspect | ECGo (from its source code) | This project | Reason for the change |
|---|---|---|---|
| Controller | ESP32 does everything | Arduino Uno does sampling, display and FSM; ESP32 only handles Wi-Fi | The course labs are on the ATmega328P. The ESP32 alone could do the job, which you can mention in the viva. |
| Sampling | `analogRead()` inside `loop()`, between full redraws of both OLEDs. That gives about 20 samples per second, and the server code assumes 20 Hz. | Timer1 interrupt, exactly 250 samples per second | A QRS complex lasts 80–100 ms, so at 20 Hz it is only about 2 samples wide |
| Displays | Two 0.96" OLEDs at 0x3C and 0x3D (one board modified) | One 0.96" OLED | Avoids the I2C address conflict and saves Uno RAM |
| Upload | One HTTP request per sample to InfluxDB Cloud (60–80 requests per recording) | One JSON POST with all 750 samples, in order | Faster, and samples can't arrive out of order or mix with another recording |
| Storage | InfluxDB cloud database | SQLite file on the laptop | No database server or cloud account needed |
| Result path | The device polls the database for up to 20 s. The server script in the repo runs inference once each time it is started; the polling loop described on Devpost isn't in the repo. | The server classifies the recording and returns the result in the same HTTP response | One request instead of two polling loops |
| Classifier | DETR-style CNN + transformer, about 9 million parameters, trained on MIT-BIH. The code requires a CUDA GPU. | Rule-based rhythm checks first; a small 1D CNN as a stretch goal | Runs on any laptop CPU, needs no training data and is easy to explain |
| Web page | Streamlit page that looks up a sample ID | Streamlit viewer + Flask API | Same idea |
| Sample ID | Random 0–9999, not checked for collisions | Random 4-digit ID chosen by the server, checked for collisions | Two recordings can't get the same ID |
| Without Wi-Fi | Waits forever at start-up until Wi-Fi connects | Records and shows the Uno's own result, marked OFFLINE | The device stays usable |
| Power | AA batteries | AA batteries | Same safety reasoning |

### 2.1 What the ECGo source code shows

The repository contains the ESP32 sketch (`ecg/ecg.ino`), the Streamlit app (`ecg_app.py`), the database and inference scripts (`util.py`, `inference.py`), the model and training code (`models/`, `main.py`, `engine.py`), a training log (`outputs/log.txt`), a notebook (`test.ipynb`) and the script that builds the training set from MIT-BIH (`datasets/MIT_BIH_dataset.py`).

It does not contain the dataset itself or the trained model. `.gitignore` excludes the generated data files (`*.txt`) and the weights (`*.pth`), and every path points to a folder on the author's PC. You can read the code, but you can't run their model from this repo.

**Parts that match this plan:**

- The same core parts: AD8232, 0.96" SSD1306 I2C OLED, joystick, push button, ESP32 Wi-Fi and battery power.
- The same 3-second recording, random sample ID and Streamlit lookup page.
- The same dataset: MIT-BIH read with `wfdb`, with beats grouped into the five AAMI classes (N, S, V, F, Q). The Kaggle dataset in our stretch goal (12.1) uses the same classes. ECGo cut MIT-BIH into 3-second windows at 360 Hz (1,080 samples), the same length as our recording.
- Credentials kept in a git-ignored `credentials.h`, like our `secrets.h`.
- Analog inputs on ESP32 ADC1 pins (GPIO32, 33, 35). On an ESP32 this is necessary, because ADC2 doesn't work while Wi-Fi is on. Remember it if you ever build an ESP32-only version.

**Problems in the code, and how this plan handles each:**

| Where in ECGo | Problem | This plan |
|---|---|---|
| `ecg.ino` samples inside `loop()`; `util.py` sets `sampling_rate_original = 20` | About 20 samples per second can't capture the shape of a QRS complex. The server stretches 60 samples to 1,080 with linear interpolation, which can't restore the missing detail. | Timer1 interrupt at 250 Hz (B1.3) |
| `util.py` `read()` fetches the newest 60 points, sorted newest first | The model receives the recording backwards in time, and only the last 60 of up to 80 samples | All samples sent in order, in one frame and one POST |
| `MIT_BIH_dataset.py` applies a Z-score; in `util.py` the Z-score lines are commented out | The model was trained on normalized millivolt signals but receives raw 12-bit ADC counts (about 1,500–2,300 in the notebook) | The rule-based classifier filters the signal itself and doesn't depend on its scale. The CNN stretch goal must use identical preprocessing for training and inference (12.1). |
| `inference.py` `forward()` returns 0 if `scores[0] > scores[1]`, else 1 | It compares the confidence of the model's first two detection slots and ignores the predicted beat classes. In the repo's notebook, the model classed every detected beat in a window as normal, yet this rule would return 1. | Labels come from explicit rules (B4.2); the CNN decides from per-beat classes (12.1) |
| `main.py` shuffles all windows, then splits them into training and validation | Windows from the same patient, overlapping by 1 second, land in both sets, so the best validation class error of 6.2 % in `outputs/log.txt` is optimistic. For scale, 90.1 % of MIT-BIH's 109,494 beats fall in their normal group, so always answering "normal" would already score about 10 %. | Split by patient (12.1) |
| `MIT_BIH_dataset.py` picks a random lead per record and puts paced beats in the normal group | Training mixes two different leads, and the grouping differs from the AAMI standard, which puts paced beats in Q | Our tests use lead MLII (`channels=[0]`, 8.3); the Kaggle set uses the standard AAMI classes |
| `ecg.ino` only displays the lead-off pins | A recording can start and finish with an electrode off | Recording is blocked or aborted when LO+ or LO- is high (B1.2) |
| `test.ipynb` contains a hard-coded InfluxDB access token | A secret was published even though `credentials.h` and `.env` were git-ignored | Keep keys out of notebooks and scripts as well (B3.2, B4.6). Don't use the token in that notebook. |

Together, these meant the model never received a signal resembling its training data, which fits the inconclusive testing the ECGo team describes on Devpost. They don't affect the hardware idea, which this plan keeps.

One idea from the code is worth copying, and B1.8 now includes it: measure the joystick's rest position at start-up instead of assuming the midpoint. ECGo's code comment calls their joystick "incredibly drifty".

**Lessons from ECGo that this plan acts on:**

- **Fixed-rate sampling.** The Timer1 interrupt keeps samples exactly 4 ms apart. ECGo's loop-based sampling ran at about 20 Hz.
- **Noise was their biggest reported problem.** Noisy recordings were reported as arrhythmia. This plan adds a 50 Hz filter on the Uno and a signal-quality check on the server that returns `POOR_SIGNAL` instead of a false alarm.
- **They had no way to test irregular heartbeats.** This plan tests the classifier with arrhythmia recordings from PhysioNet (section 8.3).
- **Training and inference must see the same kind of signal.** Same sample rate, same scaling, same time order.

---

## 3. System architecture

```
  ELECTRODES            ARDUINO UNO (5 V)                     ESP32 DevKit (3.3 V)         LAPTOP (same Wi-Fi)
 RA  LA  RL                                                                              
  \  |  /          +------------------------------+          +----------------------+     +------------------------+
 +--------+  A0    | Timer1 ISR 250 Hz -> ADC     |  D1 TX   |  UART2 frame parser  |     | Flask API  :5000       |
 | AD8232 |------->| 5-point moving average       |--[LS]--->|  (GPIO16 RX2)        | HTTP|  POST /api/records     |
 | 3.3 V  |  D7/D8 | 750-byte buffer (3 s)        |  D0 RX   |                      |---->|  classifier.py         |
 +--------+------->| R-peak detection, BPM        |<--[LS]---|  (GPIO17 TX2)        |<----|  SQLite ecg.db         |
   LO+/LO-         | FSM: IDLE/REC/UPLOAD/RESULT  |          |  Wi-Fi + HTTPClient  | JSON|                        |
                   +------------------------------+          +----------------------+     | Streamlit viewer :8501 |
  Button --D2(INT0)-->|  |  |  |<--A1/A2/D3-- Joystick                                    |  (look up by sample ID)|
                      |  |  +--D4/D5--> Green/Red LED                                     +------------------------+
                      |  +--D6-------> Buzzer
                      +--A4/A5 (I2C)-> OLED 128x64
  [LS] = level shifter (5 V <-> 3.3 V)

  POWER: 6 x AA (9 V) --switch--> Uno DC jack --> Uno 5 V pin --> ESP32 VIN, OLED, joystick, LEDs, buzzer
                                               --> Uno 3.3 V pin --> AD8232 only
```

### Data flow for one recording

1. User presses the record button. The INT0 interrupt sets a flag; the FSM moves IDLE → RECORDING.
2. The Timer1 interrupt stores 750 filtered 8-bit samples (3 s × 250 Hz).
3. The Uno stops sampling, finds R peaks, computes BPM and R-R irregularity, and shows them.
4. The Uno sends one binary frame (759 bytes) to the ESP32 at 38400 baud (about 0.2 s).
5. The ESP32 checks the checksum, replies `ACK`, and POSTs the samples as JSON to the Flask server.
6. The server checks signal quality, classifies the rhythm, saves the record and returns `{id, label, abnormal, bpm}`.
7. The ESP32 sends `RES,<id>,<code>,<bpm>,<label>` to the Uno.
8. The Uno shows the result, drives the LEDs and buzzer, and lets the user review the waveform with the joystick.
9. Later, anyone with the ID opens the Streamlit page to see the waveform and result.

---

## 4. Design decisions and constraints

These decisions fix problems in the proposal as written. Each one has a reason the team can give in the viva.

| # | Problem | Decision |
|---|---|---|
| D1 | The Uno has only 2 KB of SRAM. 750 samples stored as 16-bit values take 1,500 bytes, and the common Adafruit SSD1306 library needs another 1,024 bytes for its screen buffer. That does not fit. | Store samples as **8-bit** values (750 bytes). Use **U8g2 in page mode** (`_1_` constructor), which needs a 128-byte buffer instead of 1,024. Expected global RAM use is about 1.4–1.5 KB (≈70–75 %), leaving room for the stack. |
| D2 | The AD8232 runs on 2.0–3.5 V. The ESP32 pins are not 5 V tolerant. | Power the AD8232 from the Uno's **3.3 V** pin. Put a **BSS138 level shifter** on both UART lines. |
| D3 | The Uno has one hardware USART (D0/D1), shared with the USB programming chip. | Use the hardware USART for the ESP32 link (this is what Lab 14 covers). **Unplug the wire on D0 while uploading sketches.** Debug the link from the ESP32's USB serial, which stays free because the ESP32 uses UART2. |
| D4 | The joystick and the ECG share the Uno's single ADC. Reading the joystick while the Timer1 interrupt samples the ECG corrupts both readings. | Read the joystick **only in RESULT**, when sampling is stopped. The joystick is only needed for reviewing a finished recording. |
| D5 | Pakistan's mains frequency is 50 Hz, and mains hum is the main noise source. | Average every 5 consecutive samples in the ISR. At 250 Hz, a 5-sample moving average has zero gain at exactly 50 Hz and 100 Hz, and only about 1.3 dB loss at 15 Hz, where most QRS energy is. |
| D6 | UART baud error on a 16 MHz Uno: 115200 and 57600 both have about 2.1 % error with the Arduino core. | Use **38400 baud** (0.16 % error). A full frame still takes only 0.2 s. |
| D7 | A 9 V PP3 battery holds roughly 500 mAh and sags under the ESP32's Wi-Fi current peaks. | Use **6 × AA** (9 V, about 2,000 mAh) into the Uno's DC jack. Expected run time is over 10 hours at about 150 mA. |
| D8 | A 3-second recording holds only 2–4 heartbeats at normal rates. Clinical guidelines use at least 30 seconds of single-lead ECG to diagnose atrial fibrillation. | Keep 3 s as proposed, but report results as "irregular rhythm" or "abnormal rate", not as named diagnoses. `RECORD_SECONDS` is a constant; 4 s at 250 Hz (1,000 bytes) is the most the Uno's RAM allows. |
| D9 | University Wi-Fi usually blocks devices from talking to each other, and the ESP32 only supports 2.4 GHz. | Run the demo on a **phone hotspot set to 2.4 GHz**, with the laptop on the same hotspot. |
| D10 | Classifying noise as arrhythmia (ECGo's problem). | The server checks signal quality first and returns `POOR_SIGNAL` with a "re-record" message instead of an alarm. |

---

## 5. Components list

### 5.1 Electronics

| # | Component | Qty | Purpose | Buying notes |
|---|---|---|---|---|
| 1 | Arduino Uno R3 (ATmega328P) + USB cable | 1 | Main controller: ADC sampling, FSM, display, UART | Clones with a CH340 USB chip are fine (may need the CH340 driver on Windows) |
| 2 | AD8232 single-lead ECG module | 1 | Amplifies and filters the heart signal | The common red board with a 3.5 mm jack; pins GND, 3.3V, OUTPUT, LO-, LO+, SDN |
| 3 | 3-lead ECG cable (3.5 mm jack to snap clips) | 1 | Connects the electrodes to the AD8232 | Usually sold with the module |
| 4 | Disposable Ag/AgCl gel electrodes | 30–50 | Skin contact | Single use: one set per person per session. Buy extra. |
| 5 | ESP32 DevKit V1 (ESP32-WROOM-32, 30 or 38 pin) | 1 | Wi-Fi + HTTP to the server | Prefer the ESP32 over the ESP8266: the ESP32 has a spare UART (UART2), so its USB port stays free for debugging. Avoid S3/C3 variants; pin numbers differ. |
| 6 | 0.96" OLED, 128 × 64, SSD1306, **I2C (4-pin)** | 1 | Live waveform, BPM, status, result | Make sure it is the 4-pin I2C version (GND, VCC, SCL, SDA), not the 7-pin SPI version. Address is usually 0x3C. |
| 7 | Analog joystick module (KY-023 type) | 1 | Scroll and zoom the recorded waveform; press to reset the view | Pins GND, +5V, VRx, VRy, SW |
| 8 | Tactile push button (6 × 6 mm) | 1 | Start a recording (INT0) | |
| 9 | 100 nF ceramic capacitor | 1 | Hardware debounce across the push button | Recommended. With the internal pull-up it filters the contact bounce on release, which software timing alone doesn't catch. |
| 10 | Active buzzer module, 5 V (3-pin, with onboard transistor) | 1 | Abnormal-result alarm | A bare buzzer can draw more than an Uno pin should supply; the module has its own transistor |
| 11 | 5 mm LEDs, 1 red + 1 green | 2 | Abnormal / normal indicator | |
| 12 | 220 Ω resistors | 2 | LED current limiting (about 13 mA each at 5 V) | |
| 13 | 4-channel bi-directional logic level shifter (BSS138) | 1 | Uno 5 V ↔ ESP32 3.3 V UART | Fallback for Uno TX → ESP32 RX only: a 1 kΩ / 2 kΩ voltage divider |
| 14 | 470 µF, 10 V (or higher) electrolytic capacitor | 1 | Buffers the ESP32's Wi-Fi current peaks at its VIN pin | |
| 15 | 6 × AA battery holder with DC plug (5.5 × 2.1 mm, centre positive) | 1 | Battery-only power, about 9 V | Get one with a built-in switch, or add item 17 |
| 16 | AA alkaline batteries | 6 (+6 spare) | Power | Six NiMH cells give only 7.2 V, close to the Uno's minimum of about 7 V, so they run out sooner. Alkaline is the safer choice. |
| 17 | SPST slide or rocker switch | 1 | Main power switch | Not needed if the holder has a switch |
| 18 | Full-size breadboard + jumper wires (M-M, M-F) | 1 set | Prototyping | |
| 19 | Perfboard or Uno prototyping shield, headers | 1 | Final soldered build | Optional but recommended: loose breadboard contacts add noise |
| 20 | Plastic enclosure | 1 | Final packaging | Optional. Plastic, not metal. |

### 5.2 Tools

Multimeter (required), soldering iron and solder, wire stripper, and an oscilloscope if the lab has one (useful for checking the 250 Hz sampling rate and AD8232 output).

### 5.3 Software

| Tool | Version | Purpose |
|---|---|---|
| Arduino IDE | 2.x | Uno and ESP32 firmware |
| Arduino AVR Boards | built-in | Uno support |
| esp32 by Espressif Systems | 3.x (Boards Manager) | ESP32 support |
| U8g2 (by olikraus) | latest | OLED graphics in page mode |
| ArduinoJson (by Benoit Blanchon) | 7.x | JSON on the ESP32 |
| Python | 3.11 or newer | Server |
| Flask, NumPy, SciPy, Streamlit, pandas | latest (pip) | API, signal processing, viewer |
| wfdb (Python) | latest (pip) | Reading PhysioNet test recordings (testing only) |
| Proteus 8 | lab version | Simulating the Uno side with a recorded ECG signal |
| CP210x or CH340 USB driver | | Only if Windows doesn't detect the ESP32 or a clone Uno |

---

# Part A: Hardware

## A1. Power design

```
 6 x AA (9 V) --[switch]--> DC jack (Uno)
                              |
                         Uno 5 V regulator
                              |
        +---------+-----------+-----------+-----------+---------------+
        |         |           |           |           |               |
     ESP32 VIN   OLED VCC   Joystick +5V  LEDs (via   Buzzer VCC   Level shifter HV
     (+470 uF)                            220 ohm)
                              |
                         Uno 3.3 V pin --> AD8232 3.3V (draws ~0.2 mA)
                                           ESP32 3V3 pin --> Level shifter LV
```

- All grounds connect together: battery negative, Uno GND, ESP32 GND, AD8232 GND, OLED, joystick, level shifter, LEDs and buzzer.
- Expected current: Uno ≈ 50 mA, ESP32 ≈ 50–120 mA average with peaks around 300 mA during Wi-Fi transmission, OLED ≈ 15 mA, LEDs and buzzer ≈ 40 mA when on. That is about 150 mA on average.
- The Uno's 5 V regulator drops 9 V to 5 V, so it will run warm (about 0.6 W at 150 mA). That is within its limits. If it becomes too hot to touch, power the ESP32 from a separate fixed 5 V buck converter module connected to the battery.
- Measure the battery voltage with the multimeter before every demo. Below about 7 V (6 × 1.15 V), the Uno regulator can no longer hold 5 V; replace the cells.
- **Do not connect USB to the Uno or ESP32 while electrodes are on a person if the laptop is plugged into its charger.** USB connects the circuit to the laptop, and a charging laptop is connected to mains. For debugging with a person attached, run the laptop on battery with the charger unplugged. See section 10.

## A2. Pin map

### Arduino Uno

| Uno pin | Connects to | Direction | Notes |
|---|---|---|---|
| A0 | AD8232 OUTPUT | In (analog) | Sampled by the Timer1 ISR |
| A1 | Joystick VRx | In (analog) | Read only in RESULT |
| A2 | Joystick VRy | In (analog) | Read only in RESULT |
| A4 (SDA) | OLED SDA | I2C | |
| A5 (SCL) | OLED SCL | I2C | |
| D0 (RX) | Level shifter HV2 ← LV2 ← ESP32 GPIO17 (TX2) | In | **Unplug during sketch upload** |
| D1 (TX) | Level shifter HV1 → LV1 → ESP32 GPIO16 (RX2) | Out | |
| D2 (INT0) | Record push button to GND | In, `INPUT_PULLUP` | Falling-edge interrupt; 100 nF capacitor across the button |
| D3 | Joystick SW to GND | In, `INPUT_PULLUP` | Press = reset zoom and scroll |
| D4 | 220 Ω → green LED anode; cathode → GND | Out | Normal result |
| D5 | 220 Ω → red LED anode; cathode → GND | Out | Abnormal result |
| D6 | Buzzer module SIG | Out | Abnormal result |
| D7 | AD8232 LO+ | In | HIGH = an electrode is off |
| D8 | AD8232 LO- | In | HIGH = an electrode is off |
| 5V | ESP32 VIN, OLED VCC, joystick +5V, buzzer VCC, level shifter HV | Power | |
| 3.3V | AD8232 3.3V | Power | Only the AD8232 |
| GND | Every module's GND | Ground | |

D9–D13 stay free. Timer1 runs in CTC mode with its output pins (D9, D10) disconnected, so they can be used as normal GPIO.

### AD8232

| AD8232 pin | Connects to |
|---|---|
| GND | Uno GND (use a wire straight to the Uno, not via the ESP32 side) |
| 3.3V | Uno 3.3V |
| OUTPUT | Uno A0 |
| LO- | Uno D8 |
| LO+ | Uno D7 |
| SDN | Leave unconnected (the board keeps the chip on) |

### ESP32 DevKit V1

| ESP32 pin | Connects to | Notes |
|---|---|---|
| VIN (5V) | Uno 5V | Put the 470 µF capacitor between VIN and GND, close to the ESP32 |
| GND | Uno GND | Required for the UART to work |
| 3V3 | Level shifter LV | Reference for the 3.3 V side |
| GPIO16 (RX2) | Level shifter LV1 (from Uno TX) | |
| GPIO17 (TX2) | Level shifter LV2 (to Uno RX) | |
| USB | Laptop, for programming and debug logs only | Don't connect USB and VIN power at the same time unless your board has a diode between them; disconnect VIN while using USB if unsure |

### Level shifter (BSS138, 4-channel)

| Shifter pin | Connects to |
|---|---|
| HV | Uno 5V |
| LV | ESP32 3V3 |
| GND (both sides) | Common GND |
| HV1 / LV1 | Uno D1 (TX) / ESP32 GPIO16 (RX2) |
| HV2 / LV2 | Uno D0 (RX) / ESP32 GPIO17 (TX2) |

## A3. Electrode placement

Check the letters printed on the snap clips (RA/LA/RL or R/L/F). Cable colours differ between sellers, so don't rely on them.

| Electrode | Position (chest placement, least motion noise) |
|---|---|
| RA (right arm) | Right side of the chest, just below the collarbone |
| LA (left arm) | Left side of the chest, just below the collarbone. If the R peaks are small, move it down to the left lower ribcage. |
| RL (right leg, reference) | Right side of the lower abdomen, below the ribs |

For a clean signal: wipe the skin with an alcohol swab and let it dry, use fresh electrodes, sit still, breathe normally, don't talk, keep hands off metal, keep the electrode cable away from laptop chargers and mains cables, and record away from fluorescent lights.

If the waveform appears upside down, swap the RA and LA clips. The BPM calculation still works either way.

## A4. Hardware build steps

Do the steps in order. Each step ends with a check; don't move on until it passes.

| Step | Action | Check |
|---|---|---|
| H1 | Solder header pins on the AD8232 and level shifter if they came loose. Inspect all boards for solder bridges. | Visual inspection |
| H2 | Wire battery holder → switch → Uno DC jack. Insert batteries. | Multimeter: about 9 V at the plug, centre positive. Uno power LED on, with no USB connected. 5 V pin reads 4.9–5.1 V, 3.3 V pin reads 3.2–3.4 V. |
| H3 | Connect the OLED (VCC 5V, GND, SDA A4, SCL A5). | Run an I2C scanner sketch: it should find 0x3C (sometimes 0x3D). Then run the U8g2 `HelloWorld` example with the `U8G2_SSD1306_128X64_NONAME_1_HW_I2C` constructor. |
| H4 | Connect the AD8232 (table in A2). Attach electrodes to a team member, with the laptop on battery and the charger unplugged. | Upload a sketch that prints `analogRead(A0)` every 4 ms and open the Serial Plotter. You should see a heartbeat waveform. LO+ and LO- read LOW with all electrodes on and go HIGH when one is removed. |
| H5 | Connect the push button (D2 to GND), joystick (A1, A2, D3, 5V, GND), LEDs (D4, D5 via 220 Ω) and buzzer module (D6). | Test sketch: button press prints a message; joystick prints 0–1023 on both axes (about 512 at rest); each LED and the buzzer switch on. |
| H6 | Mount the ESP32 at the far end of the breadboard, away from the AD8232. Connect VIN, GND, the 470 µF capacitor, and the level shifter (table in A2). | UART loopback: the Uno sends `PING\n` every second; the ESP32 prints it on its USB serial monitor and answers `PONG\n`; the Uno shows `PONG` on the OLED. |
| H7 | Tidy the layout: short wire from AD8232 OUTPUT to A0, AD8232 ground wired directly to the Uno, electrode cable routed away from the ESP32 antenna and the buzzer. | Recording with Wi-Fi active looks the same as with the ESP32 unpowered (no periodic spikes) |
| H8 | (Final build) Move the circuit to a perfboard or Uno proto shield, solder it, and fit it into a plastic box with openings for the OLED, button, joystick, LEDs, switch and the 3.5 mm electrode jack. Add strain relief to wires. | Repeat H2–H7 checks after soldering |

## A5. Simulating the Uno side in Proteus

Proteus can't simulate the ESP32's Wi-Fi or the AD8232, so simulate only the Uno part.

1. Compile the Uno sketch in Arduino IDE with **Sketch → Export Compiled Binary** and load the `.hex` file into the ATmega328P / Arduino Uno model.
2. Replace the AD8232 with a **FILE** generator connected to A0. The FILE generator reads time-value pairs from a text file. Generate the file from a PhysioNet recording or from NeuroKit2's `ecg_simulate`, scaled to swing around 1.65 V (between about 0.5 V and 2.8 V) to match the AD8232 output.
3. Use two potentiometers for the joystick axes, a button on D2, and LEDs on D4 and D5.
4. Connect the Uno TX pin to a **Virtual Terminal** at 38400 baud to see the frames the Uno sends.
5. Add the SSD1306 OLED only if your Proteus version includes a model for it. Otherwise, test the display on real hardware.

---

# Part B: Software

The software has three programs. They talk to each other through two interfaces, the UART frame (B2) and the HTTP API (B4.2). Agree on both before splitting the work.

| Program | Runs on | Language | Main job |
|---|---|---|---|
| `uno_ecg` | Arduino Uno | Arduino C++ (register-level for ADC and Timer1) | Sampling, FSM, OLED, R-peak detection, UART frames |
| `esp32_bridge` | ESP32 | Arduino C++ (ESP32 core) | UART frames ↔ HTTP requests over Wi-Fi |
| `server` | Laptop | Python (Flask, SciPy, SQLite, Streamlit) | Classification, storage, web viewer |

Suggested repository layout:

```
ecg-monitor/
├─ firmware/
│  ├─ uno_ecg/uno_ecg.ino
│  └─ esp32_bridge/
│     ├─ esp32_bridge.ino
│     ├─ secrets.example.h     # committed template
│     └─ secrets.h             # real Wi-Fi password and API key, listed in .gitignore
├─ server/
│  ├─ app.py                   # Flask API
│  ├─ classifier.py            # signal quality + rhythm rules
│  ├─ viewer.py                # Streamlit page
│  ├─ send_test_record.py      # posts PhysioNet test data (section 8.3)
│  └─ requirements.txt
├─ ml/                         # stretch goal: CNN training notebook
└─ .gitignore                  # secrets.h, ecg.db, .venv/
```

## B1. Arduino Uno firmware

### B1.1 Setup

1. Install Arduino IDE 2.x. Install the **U8g2** library from the Library Manager.
2. Select **Tools → Board → Arduino Uno** and the right COM port.
3. Upload with the wire on **D0 unplugged**. Plug it back in after the upload finishes.
4. After each compile, check the line `Global variables use N bytes`. Keep N below about 1,600 bytes (78 %) so the stack has room. Wrap constant strings in `F("...")` to keep them in flash instead of RAM.

### B1.2 State machine

| State | OLED shows | LEDs / buzzer | Inputs used | Next state |
|---|---|---|---|---|
| **IDLE** | Status line (`READY`, Wi-Fi OK/–, LEADS OK/OFF), live 2-second waveform, messages | Off | Record button, LO+/LO- | Button with electrodes on → RECORDING. Button with an electrode off → stay, show "Check electrodes". |
| **RECORDING** | `REC 1.8/3.0 s` with a progress bar, live waveform | Off | LO+/LO- | 750 samples stored → stop sampling, analyse, send frame → UPLOADING. Electrode off → IDLE ("Lead off - aborted"). |
| **UPLOADING** | `Uploading (try 1/3)`, the Uno's own BPM | Off | ESP32 replies | `RES` → RESULT. `ERR`, 3 failed attempts or 20 s without a result → RESULT in offline mode. |
| **RESULT** | `ID 4821  72 BPM`, label, the recorded waveform with zoom level | Green = normal. Red + 3 beeps = abnormal. Neither for `POOR_SIGNAL` (shows "Re-record"). | Joystick X = scroll, Y = zoom, SW = reset view. Record button = back to IDLE. | Button → IDLE (restart sampling) |

In offline mode the result line shows `OFFLINE` and the LEDs follow the Uno's own rules: irregularity above 20 %, or BPM outside 50–100.

### B1.3 Sampling: Timer1 + ADC (Labs 6 and 9)

Timer1 runs in CTC mode at exactly 250 Hz: 16 MHz / 64 / (999 + 1). Each interrupt reads the conversion started on the previous tick and starts the next one. The ISR therefore never waits for the ADC (a conversion takes 104 µs at the 125 kHz ADC clock), and every sample is taken exactly 4 ms apart.

```cpp
#include <U8g2lib.h>
#include <Wire.h>
#include <util/atomic.h>

const uint16_t FS = 250;                       // samples per second
const uint8_t  RECORD_SECONDS = 3;
const uint16_t BUF_LEN = FS * RECORD_SECONDS;  // 750 bytes, 8-bit samples (decision D1)

// Not volatile: the main code reads it only after taking an atomic snapshot of writeIdx,
// and ATOMIC_BLOCK acts as a compiler memory barrier.
uint8_t ecg[BUF_LEN];
volatile uint16_t writeIdx = 0;
volatile bool recording = false;   // true: fill ecg[] once from 0 to 749
volatile bool recordDone = false;  // set by the ISR when the recording is complete

void startSampling() {
  ADMUX  = _BV(REFS0);                                       // AVcc (5 V) reference, channel A0
  ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0); // ADC on, 16 MHz / 128 = 125 kHz
  ADCSRA |= _BV(ADSC);                                       // first conversion
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    TCCR1A = 0;
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);             // CTC mode 4, prescaler 64
    OCR1A  = 999;                                            // 250 kHz / 1000 = 250 Hz
    TCNT1  = 0;
    TIFR1  = _BV(OCF1A);                                     // clear any old match flag
    TIMSK1 = _BV(OCIE1A);                                    // enable compare-match A interrupt
  }
}

void stopSampling() {
  TIMSK1 = 0;                       // no more sampling interrupts
  TCCR1B = 0;                       // stop Timer1
  while (ADCSRA & _BV(ADSC)) {}     // let the last conversion finish before any analogRead()
}

ISR(TIMER1_COMPA_vect) {
  static uint16_t ring[5];          // last 5 raw readings
  static uint16_t sum = 0;
  static uint8_t  pos = 0;

  uint16_t raw = ADC;               // result of the conversion started 4 ms ago
  ADCSRA |= _BV(ADSC);              // start the next conversion

  sum += raw - ring[pos];           // 5-point moving average: zero gain at 50 Hz and 100 Hz (D5)
  ring[pos] = raw;
  if (++pos == 5) pos = 0;
  uint8_t s = sum / 20;             // divide by 5 (average), then by 4 (10-bit -> 8-bit)

  if (recording) {                  // RECORDING: fill the buffer once
    ecg[writeIdx] = s;
    if (++writeIdx == BUF_LEN) { recording = false; recordDone = true; }
  } else if (!recordDone) {         // IDLE: ring buffer for the live preview
    ecg[writeIdx] = s;
    if (++writeIdx == BUF_LEN) writeIdx = 0;
  }                                 // after recordDone: keep the recording untouched
}

void beginRecording() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = true; }
}

void restartLive() {                // RESULT -> IDLE, or after an aborted recording
  stopSampling();
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { writeIdx = 0; recordDone = false; recording = false; }
  startSampling();
}
```

Check the sampling rate once: toggle a spare pin (for example D9) inside the ISR and measure 125 Hz on an oscilloscope (two toggles per period). Without a scope, count interrupts for 10 seconds and expect 2,500.

### B1.4 Record button: INT0 (Lab 9)

```cpp
const uint8_t PIN_BUTTON = 2;
volatile bool buttonFlag = false;

void onButton() {                       // INT0, falling edge
  static uint32_t last = 0;
  uint32_t now = millis();              // readable in an ISR; it just doesn't advance during it
  if (now - last > 250) buttonFlag = true;
  last = now;                           // every bounce restarts the 250 ms quiet period
}

bool takeButtonPress() {                // call from loop()
  if (!buttonFlag) return false;
  buttonFlag = false;
  return digitalRead(PIN_BUTTON) == LOW; // a release bounce is a short glitch; a real press is still held
}

// in setup():
//   pinMode(PIN_BUTTON, INPUT_PULLUP);
//   attachInterrupt(digitalPinToInterrupt(PIN_BUTTON), onButton, FALLING);
```

### B1.5 Main loop: the FSM (Lab 5)

```cpp
enum State : uint8_t { IDLE, RECORDING, UPLOADING, RESULT };
State state = IDLE;

char lineBuf[32];                       // one reply line from the ESP32
uint8_t attempts;                       // frame send attempts (max 3)
bool gotAck;
uint32_t t0;                            // start time of the current wait
bool wifiOk = false;

bool leadsOff() { return digitalRead(7) == HIGH || digitalRead(8) == HIGH; }  // LO+ = D7, LO- = D8

void loop() {
  bool lineReady = readLine();          // non-blocking, see B2.4
  if (lineReady && strncmp(lineBuf, "WIFI,", 5) == 0) wifiOk = (lineBuf[5] == '1');

  switch (state) {
    case IDLE:
      if (takeButtonPress()) {
        if (leadsOff()) showMessage(F("Check electrodes"));
        else { beginRecording(); state = RECORDING; }
      }
      drawLive();
      break;

    case RECORDING:
      if (leadsOff()) {
        restartLive(); showMessage(F("Lead off - aborted")); state = IDLE;
      } else if (recordDone) {
        stopSampling();                 // frees the ADC for the joystick (D4)
        analyseRecording();             // R peaks, BPM, irregularity (B1.6)
        sendFrame(); attempts = 1; gotAck = false; t0 = millis();
        state = UPLOADING;
      }
      drawLive();
      break;

    case UPLOADING:
      if (lineReady) {
        if (strcmp(lineBuf, "ACK") == 0)        { gotAck = true; t0 = millis(); }
        else if (strcmp(lineBuf, "NAK") == 0)   retryOrGiveUp();
        else if (parseResult(lineBuf))          enterResult(false);  // "RES,..." line
        else if (strncmp(lineBuf, "ERR", 3) == 0) enterResult(true); // offline result
      }
      if (state == UPLOADING) {
        if (!gotAck && millis() - t0 > 1000) retryOrGiveUp();       // no ACK within 1 s
        else if (gotAck && millis() - t0 > 20000) enterResult(true); // server too slow
      }
      drawUploading();
      break;

    case RESULT:
      handleJoystick();                 // analogRead(A1/A2) is safe: sampling is stopped
      drawReview();
      updateBuzzer();                   // non-blocking beep pattern using millis()
      if (takeButtonPress()) { outputsOff(); restartLive(); state = IDLE; }
      break;
  }
}

void retryOrGiveUp() {
  if (attempts < 3) { attempts++; gotAck = false; sendFrame(); t0 = millis(); }
  else enterResult(true);               // true = offline: use the Uno's own result
}
// enterResult(offline): sets the LEDs and buzzer from the result, resets the review view,
// then sets state = RESULT.
```

`showMessage()` stores a flash string and an expiry time (about 2 s); the draw functions print it on the bottom line until it expires.

### B1.6 R-peak detection, BPM and irregularity

The R wave has the steepest upslope in the ECG. The algorithm finds the steepest upslope in the recording, treats every upslope above half of it as a QRS complex, and takes the highest sample in the next 100 ms as the R peak. A 200 ms refractory period stops one beat from being counted twice. If the electrodes are swapped and the QRS points down, the detected point moves, but it moves by the same amount in every beat, so the R-R intervals and BPM stay correct.

```cpp
const uint8_t MAX_PEAKS = 16;           // 3 s at up to 300 BPM
uint16_t peaks[MAX_PEAKS];
uint8_t peakCount, bpm, irregPct;

uint8_t findRPeaks(const uint8_t *x, uint16_t n, uint16_t *out, uint8_t maxOut) {
  int16_t maxSlope = 0;
  for (uint16_t i = 2; i < n - 2; i++) {
    int16_t d = (int16_t)x[i + 2] - x[i - 2];        // slope over 16 ms
    if (d > maxSlope) maxSlope = d;
  }
  if (maxSlope < 6) return 0;                        // flat signal: no beats
  int16_t thr = maxSlope / 2;

  uint8_t count = 0;
  uint16_t i = 2;
  while (i < n - 2 && count < maxOut) {
    if ((int16_t)x[i + 2] - x[i - 2] >= thr) {
      uint16_t best = i, end = min(n, i + 25);       // search the next 100 ms
      for (uint16_t j = i; j < end; j++) if (x[j] > x[best]) best = j;
      out[count++] = best;
      i = best + 50;                                 // 200 ms refractory period
    } else {
      i++;
    }
  }
  return count;
}

void analyseRecording() {
  peakCount = findRPeaks(ecg, BUF_LEN, peaks, MAX_PEAKS);
  bpm = 0; irregPct = 0;
  if (peakCount < 2) return;                         // shown as "No beats found"
  uint16_t rrMin = 0xFFFF, rrMax = 0;
  uint32_t rrSum = 0;
  for (uint8_t k = 1; k < peakCount; k++) {
    uint16_t rr = peaks[k] - peaks[k - 1];           // in samples (4 ms each)
    rrSum += rr;
    if (rr < rrMin) rrMin = rr;
    if (rr > rrMax) rrMax = rr;
  }
  uint16_t rrMean = rrSum / (peakCount - 1);
  bpm = min(255UL, 60UL * FS / rrMean);              // e.g. 15000 / 208 samples = 72 BPM
  if (peakCount >= 3) irregPct = min(255UL, (uint32_t)(rrMax - rrMin) * 100 / rrMean);
}
```

One large motion spike can raise `maxSlope` enough to hide real beats. That is acceptable here because the server repeats the analysis with better filtering and a signal-quality check.

### B1.7 OLED display: U8g2 page mode (Labs 3 and 10)

```cpp
U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);  // "_1_" = 128-byte page buffer
// in setup(): oled.setBusClock(400000); oled.begin(); oled.setFont(u8g2_font_6x10_tr);
```

Layout: rows 0–9 for the status line, rows 12–63 for the waveform, and the message line drawn over the bottom of the waveform when a message is active.

How the waveform is drawn:

- **Time scale.** At 250 Hz, one sample per pixel shows only 0.5 s, less than one heartbeat. Each pixel column covers `step` samples. Live view uses `step = 4` (2 s on screen). In RESULT the joystick Y axis picks `step` from 1, 2, 4 or 6 (0.5, 1, 2 or 3 s); at step 6 the whole recording fits in 125 columns.
- **Min/max per column.** Each column draws a vertical line from the smallest to the largest sample it covers, the way a digital oscilloscope does. Taking every 4th sample instead could skip the R peak.
- **Autoscale.** Find the minimum and maximum of the visible window first, then scale it to the waveform area.
- **No tearing.** In page mode U8g2 runs the drawing code 8 times per frame, once per 8-pixel band. Take one atomic snapshot of `writeIdx` before `firstPage()` and draw relative to it. The ISR only overwrites samples older than the visible window, so the data doesn't change mid-frame.

```cpp
// Draws up to 128 columns starting at sample 'start'. 'ring' = true wraps around the buffer (live view).
void drawTrace(uint16_t start, uint8_t step, bool ring, uint8_t top) {
  uint8_t cols = ring ? 128 : min(128, (BUF_LEN - start) / step);
  uint8_t lo = 255, hi = 0;
  for (uint16_t i = 0; i < (uint16_t)cols * step; i++) {
    uint16_t k = start + i; if (k >= BUF_LEN) k -= BUF_LEN;
    if (ecg[k] < lo) lo = ecg[k];
    if (ecg[k] > hi) hi = ecg[k];
  }
  uint8_t span = max(hi - lo, 8), h = 63 - top;
  for (uint8_t x = 0; x < cols; x++) {              // called inside the firstPage()/nextPage() loop
    uint8_t cMin = 255, cMax = 0;
    for (uint8_t j = 0; j < step; j++) {
      uint16_t k = start + x * step + j; if (k >= BUF_LEN) k -= BUF_LEN;
      if (ecg[k] < cMin) cMin = ecg[k];
      if (ecg[k] > cMax) cMax = ecg[k];
    }
    uint8_t yTop = top + h - (uint16_t)(cMax - lo) * h / span;
    uint8_t yBot = top + h - (uint16_t)(cMin - lo) * h / span;
    oled.drawVLine(x, yTop, yBot - yTop + 1);
  }
}
// Live view: start = (snapshot of writeIdx + BUF_LEN - 512) % BUF_LEN, step = 4, ring = true.
// Recording: draw the last 512 samples before writeIdx, or from 0 while fewer than 512 exist.
```

For speed, compute the window's min and max once before `firstPage()` and pass them in. The version above recomputes them on every page pass, which still runs at about 20 frames per second.

### B1.8 Joystick review (RESULT only)

- In `setup()`, before `startSampling()`, average 16 readings of A1 and A2 and store them as the rest position. Cheap joysticks rarely rest at exactly 512, and ECGo's code calls theirs "incredibly drifty".
- In RESULT, read `analogRead(A1)` and `analogRead(A2)` every 120 ms and compare them with the stored rest position.
- X more than 200 below or above rest: scroll left or right by `16 × step` samples, clamped so the window stays inside the recording.
- Y more than 200 below or above rest: zoom in or out through `step` = 1, 2, 4, 6.
- Joystick press (D3, `INPUT_PULLUP`, LOW when pressed): reset to `step = 6`, start = 0.
- Mark the detected R peaks with small ticks above the waveform, and show the zoom level (for example `x2`) in the corner.

## B2. Uno ↔ ESP32 UART protocol (Lab 14)

Settings: **38400 baud, 8 data bits, no parity, 1 stop bit**. The Uno uses `Serial` (D0/D1); the ESP32 uses `Serial2` (GPIO16 RX, GPIO17 TX).

### B2.1 Data frame: Uno → ESP32 (binary)

| Offset | Bytes | Field | Value |
|---|---|---|---|
| 0 | 2 | Sync | `0xAA 0x55` |
| 2 | 1 | Type | `'E'` (0x45) = ECG recording |
| 3 | 2 | Sample count N | Big-endian, 750 |
| 5 | 1 | Sample rate | 250 |
| 6 | 1 | Device BPM | 0–255 (0 = no beats found) |
| 7 | 1 | Device irregularity | 0–255 % |
| 8 | N | Samples | 8-bit, oldest first |
| 8 + N | 1 | Checksum | XOR of every byte from Type to the last sample |

Total: 9 + N = 759 bytes, about 0.2 s at 38400 baud.

```cpp
void sendFrame() {
  uint8_t header[6] = { 'E', highByte(BUF_LEN), lowByte(BUF_LEN), (uint8_t)FS, bpm, irregPct };
  uint8_t chk = 0;
  Serial.write(0xAA);
  Serial.write(0x55);
  for (uint8_t b : header) { Serial.write(b); chk ^= b; }
  for (uint16_t i = 0; i < BUF_LEN; i++) { Serial.write(ecg[i]); chk ^= ecg[i]; }
  Serial.write(chk);
}
```

### B2.2 Reply lines: ESP32 → Uno (ASCII, end with `\n`)

| Line | Meaning | Uno action |
|---|---|---|
| `ACK` | Frame received and checksum correct | Wait up to 20 s for `RES` or `ERR` |
| `NAK` | Bad checksum or bad header | Resend (at most 3 attempts in total) |
| `RES,<id>,<code>,<bpm>,<label>` | Server result. Example: `RES,4821,0,72,NORMAL` | Show it. `code`: 0 = normal, 1 = abnormal, 2 = poor signal. |
| `ERR,<n>` | Upload failed: 1 = no Wi-Fi, 2 = HTTP error or timeout, 3 = unreadable server reply | Show the offline result |
| `WIFI,<0/1>` | Sent every 5 s | Update the Wi-Fi indicator in IDLE |

### B2.3 Rules both sides follow

- The Uno sends nothing else on `Serial` in the final firmware. A stray `Serial.print()` would arrive at the ESP32 parser; it would be ignored because it lacks the sync bytes, but it wastes time.
- The ESP32 resets its parser if a frame stops arriving for more than 500 ms.
- The ESP32 replies `ACK` before starting the HTTP request, so the Uno can tell a link problem from a network problem.

### B2.4 Non-blocking line reader (Uno)

```cpp
bool readLine() {                        // true when a complete line is in lineBuf
  static uint8_t len = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { lineBuf[len] = '\0'; len = 0; return true; }
    if (c != '\r' && len < sizeof(lineBuf) - 1) lineBuf[len++] = c;
  }
  return false;
}

bool parseResult(const char *s) {        // "RES,4821,0,72,NORMAL"
  unsigned id, code, b;
  char label[16];
  if (sscanf(s, "RES,%u,%u,%u,%15s", &id, &code, &b, label) != 4) return false;
  // copy id, code, b and label into the result variables shown in RESULT
  return true;
}
```

## B3. ESP32 firmware (Wi-Fi bridge)

### B3.1 Setup

1. In Arduino IDE, open **Boards Manager** and install **esp32 by Espressif Systems**. If it isn't listed, add `https://espressif.github.io/arduino-esp32/package_esp32_index.json` under **File → Preferences → Additional boards manager URLs**.
2. Install the **ArduinoJson** library (version 7). `WiFi` and `HTTPClient` come with the ESP32 core.
3. Select **Tools → Board → ESP32 Dev Module**. If the upload stalls at `Connecting...`, hold the board's **BOOT** button until it starts writing.
4. Debug output goes to the ESP32's own USB serial at 115200 baud. The Uno link uses UART2, so the two never mix, and the ESP32's boot messages never reach the Uno.

### B3.2 Secrets

Keep the Wi-Fi password and API key out of the main sketch and out of git. Commit `secrets.example.h`; copy it to `secrets.h` and add `secrets.h` to `.gitignore`.

```cpp
// secrets.example.h -> copy to secrets.h and fill in
#pragma once
#define WIFI_SSID  "your-2.4GHz-hotspot"
#define WIFI_PASS  "your-hotspot-password"
#define SERVER_URL "http://192.168.43.20:5000/api/records"  // laptop IP from ipconfig
#define API_KEY    "same-value-as-ECG_API_KEY-on-the-server"
#define DEVICE_ID  "ecg-01"
```

### B3.3 Sketch

```cpp
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "secrets.h"

HardwareSerial &uno = Serial2;               // GPIO16 = RX2, GPIO17 = TX2
const uint16_t MAX_SAMPLES = 1000;
uint8_t samples[MAX_SAMPLES];
uint8_t header[6];                           // type, count hi, count lo, fs, bpm, irregularity
uint16_t count = 0;

enum RxState { SYNC1, SYNC2, HEADER, PAYLOAD, CHECKSUM };

bool pollFrame() {                           // true when a complete, valid frame has arrived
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
          else { rx = SYNC1; uno.print("NAK\n"); }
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
        break;
    }
  }
  return false;
}

void uploadAndReply() {
  if (WiFi.status() != WL_CONNECTED) { uno.print("ERR,1\n"); return; }

  JsonDocument doc;
  doc["device_id"]  = DEVICE_ID;
  doc["fs"]         = header[3];
  doc["bpm_device"] = header[4];
  doc["irr_device"] = header[5];
  JsonArray arr = doc["samples"].to<JsonArray>();
  for (uint16_t i = 0; i < count; i++) arr.add(samples[i]);
  String body;
  serializeJson(doc, body);                  // about 3 KB for 750 samples

  HTTPClient http;
  http.begin(SERVER_URL);
  http.setConnectTimeout(5000);
  http.setTimeout(10000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", API_KEY);
  int code = http.POST(body);
  String reply = (code == 201) ? http.getString() : String();
  http.end();
  Serial.printf("POST -> %d %s\n", code, reply.c_str());
  if (code != 201) { uno.print("ERR,2\n"); return; }

  JsonDocument res;
  if (deserializeJson(res, reply)) { uno.print("ERR,3\n"); return; }
  int id = res["id"] | 0;
  int resultCode = res["code"] | 2;
  float bpm = res["bpm"] | 0.0f;             // null for POOR_SIGNAL -> 0
  const char *label = res["label"] | "UNKNOWN";
  uno.printf("RES,%d,%d,%d,%s\n", id, resultCode, (int)lroundf(bpm), label);
}

void setup() {
  Serial.begin(115200);                      // USB debug log
  uno.setRxBufferSize(1024);                 // must come before begin()
  uno.begin(38400, SERIAL_8N1, 16, 17);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

void loop() {
  if (pollFrame()) uploadAndReply();
  static uint32_t lastStatus = 0;
  if (millis() - lastStatus > 5000) {
    lastStatus = millis();
    uno.print(WiFi.status() == WL_CONNECTED ? "WIFI,1\n" : "WIFI,0\n");
    Serial.printf("WiFi %s, IP %s\n", WiFi.status() == WL_CONNECTED ? "up" : "down",
                  WiFi.localIP().toString().c_str());
  }
}
```

### B3.4 Testing the link before the full Uno firmware is ready

Load a small test sketch on the Uno that fills `ecg[]` with a sine wave and calls `sendFrame()` (B2.1) every 10 seconds. With the server running, the ESP32's USB log should show `POST -> 201 {...}`, and the Uno should receive a `RES,...` line. A sine wave has no heartbeats, so expect `POOR_SIGNAL`.

## B4. Server (laptop)

### B4.1 Setup on Windows

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Create the API key once, then put the same value in the ESP32's secrets.h
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"
```

`requirements.txt`:

```
flask>=3.0
numpy>=1.26
scipy>=1.11
pandas>=2.1
streamlit>=1.30
wfdb>=4.1
```

Calling `.venv\Scripts\python.exe` directly avoids activating the virtual environment, so you don't need to change PowerShell's script execution policy.

### B4.2 HTTP API

**`POST /api/records`**

| Item | Value |
|---|---|
| Headers | `Content-Type: application/json`, `X-API-Key: <key>` |
| Body | `{"device_id": "ecg-01", "fs": 250, "samples": [84, 85, ...], "bpm_device": 72, "irr_device": 4}` |
| Validation | `fs` must be 250; 250–1000 samples; every sample an integer 0–255 |
| 201 response | `{"id": 4821, "label": "NORMAL", "code": 0, "abnormal": false, "bpm": 72.0, "details": {...}}` |
| Errors | 400 invalid payload, 401 wrong API key, 503 no free IDs |

Labels and codes:

| Label | Code | Rule (checked in this order) |
|---|---|---|
| `POOR_SIGNAL` | 2 | Flat or clipped signal, fewer than 2 beats found, or beats that don't look alike (noise) |
| `IRREGULAR` | 1 | (longest R-R − shortest R-R) / mean R-R > 0.20 |
| `BRADYCARDIA` | 1 | Below 50 BPM (2018 ACC/AHA/HRS guideline; many textbooks use 60) |
| `TACHYCARDIA` | 1 | Above 100 BPM |
| `NORMAL` | 0 | None of the above |

The thresholds are constants at the top of `classifier.py`. Tune `IRREGULAR_RATIO` with your own recordings: in young people, normal breathing changes the heart rate slightly (respiratory sinus arrhythmia), and that variation can come close to 20 %.

### B4.3 `classifier.py`

Tested on synthetic 8-bit recordings: normal 72 BPM (also upside down, with baseline wander, and with tall R peaks reaching the 3.3 V limit) → `NORMAL`; 120 BPM → `TACHYCARDIA`; 42 BPM → `BRADYCARDIA`; uneven beat spacing → `IRREGULAR`; flat line, one second stuck at 3.3 V, and random noise → `POOR_SIGNAL`.

With the Uno's 5 V ADC reference, the AD8232's 0–3.3 V output covers 8-bit values 0 to about 168, centred near 84. Values above 168 never occur.

```python
"""Rule-based rhythm check for short, 8-bit, 250 Hz ECG recordings."""
import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

BRADY_BPM = 50
TACHY_BPM = 100
IRREGULAR_RATIO = 0.20  # (longest RR - shortest RR) / mean RR
MIN_BEAT_CORR = 0.7     # every beat must resemble the average beat
RAIL_LOW, RAIL_HIGH = 2, 166  # AD8232 output limits: 0 V and 3.3 V read as 0 and ~168 (5 V ADC, 8-bit)
CODES = {"NORMAL": 0, "BRADYCARDIA": 1, "TACHYCARDIA": 1, "IRREGULAR": 1, "POOR_SIGNAL": 2}


def _result(label, bpm=None, **details):
    code = CODES[label]
    return {"label": label, "code": code, "abnormal": code == 1,
            "bpm": None if bpm is None else round(float(bpm), 1), "details": details}


def classify(samples, fs=250):
    x = np.asarray(samples, dtype=float)

    # 1. Signal quality: flat line, or stuck at the AD8232's output limits
    clipped = float(np.mean((x <= RAIL_LOW) | (x >= RAIL_HIGH)))
    if x.std() < 2 or clipped > 0.05:
        return _result("POOR_SIGNAL", reason="flat or clipped signal", clipped=round(clipped, 3))

    # 2. Band-pass 0.5-40 Hz: removes baseline wander and high-frequency noise
    b, a = butter(2, [0.5, 40], btype="bandpass", fs=fs)
    y = filtfilt(b, a, x - x.mean())
    if abs(y.min()) > abs(y.max()):  # electrodes swapped: flip so R peaks point up
        y = -y

    # 3. R peaks: at least 250 ms apart, taller than half the typical R height
    peaks, _ = find_peaks(y, height=0.5 * np.percentile(y, 99), distance=int(0.25 * fs))
    if len(peaks) < 2:
        return _result("POOR_SIGNAL", reason="fewer than 2 beats found")

    # 4. Real beats look alike; noise spikes don't
    w = int(0.1 * fs)
    beats = [y[p - w:p + w] for p in peaks if w <= p < len(y) - w]
    if len(beats) >= 2:
        template = np.mean(beats, axis=0)
        corr = min(float(np.corrcoef(beat, template)[0, 1]) for beat in beats)
        if corr < MIN_BEAT_CORR:
            return _result("POOR_SIGNAL", reason="beats differ in shape", min_corr=round(corr, 2))

    # 5. Rate and rhythm
    rr = np.diff(peaks) / fs
    bpm = 60.0 / rr.mean()
    irregularity = float((rr.max() - rr.min()) / rr.mean()) if len(rr) >= 2 else 0.0
    details = {"rr_s": [round(v, 3) for v in rr.tolist()], "irregularity": round(irregularity, 3)}
    if irregularity > IRREGULAR_RATIO:
        return _result("IRREGULAR", bpm, **details)
    if bpm < BRADY_BPM:
        return _result("BRADYCARDIA", bpm, **details)
    if bpm > TACHY_BPM:
        return _result("TACHYCARDIA", bpm, **details)
    return _result("NORMAL", bpm, **details)
```

Step 4 has a known limit: a premature ventricular beat also has a different shape, so it can be reported as `POOR_SIGNAL`. With 3 seconds of 8-bit data, the rules can't reliably tell an ectopic beat from noise. Reporting "re-record" is the honest result. The CNN stretch goal (section 12.1) targets this case.

### B4.4 `app.py`

Tested with Flask's test client: valid upload → 201 and a stored row; wrong key, non-ASCII key, out-of-range values, booleans, non-JSON body and wrong sample rate → 401 or 400.

```python
"""Flask API: receives recordings from the ESP32, classifies them and stores them."""
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone

from flask import Flask, jsonify, request

from classifier import classify

API_KEY = os.environ["ECG_API_KEY"]  # set in the terminal; never hard-code it
DB_PATH = os.environ.get("ECG_DB", "ecg.db")

app = Flask(__name__)

with sqlite3.connect(DB_PATH) as con:
    con.execute("""CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, device_id TEXT NOT NULL,
        fs INTEGER NOT NULL, samples TEXT NOT NULL, bpm_device INTEGER, irr_device INTEGER,
        label TEXT NOT NULL, code INTEGER NOT NULL, bpm REAL, details TEXT)""")


def is_valid(d):
    s = d.get("samples")
    return (d.get("fs") == 250
            and isinstance(s, list) and 250 <= len(s) <= 1000
            and all(type(v) is int and 0 <= v <= 255 for v in s)
            and all(type(d.get(k, 0)) is int for k in ("bpm_device", "irr_device")))


@app.post("/api/records")
def create_record():
    key = request.headers.get("X-API-Key", "").encode()
    if not hmac.compare_digest(key, API_KEY.encode()):  # constant-time comparison
        return jsonify(error="unauthorized"), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not is_valid(data):
        return jsonify(error="invalid payload"), 400

    result = classify(data["samples"], data["fs"])
    row = [None, datetime.now(timezone.utc).isoformat(timespec="seconds"),
           str(data.get("device_id", "unknown"))[:32], data["fs"], json.dumps(data["samples"]),
           data.get("bpm_device"), data.get("irr_device"),
           result["label"], result["code"], result["bpm"], json.dumps(result["details"])]
    with sqlite3.connect(DB_PATH) as con:
        for _ in range(100):  # random 4-digit sample ID; retry if it is taken
            row[0] = 1000 + secrets.randbelow(9000)
            try:
                con.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
                break
            except sqlite3.IntegrityError:
                continue
        else:
            return jsonify(error="no free sample IDs"), 503
    return jsonify(id=row[0], **result), 201
```

### B4.5 `viewer.py` (Streamlit)

```python
"""Streamlit page: look up a stored recording by its sample ID."""
import json
import os
import sqlite3

import numpy as np
import pandas as pd
import streamlit as st

DB_PATH = os.environ.get("ECG_DB", "ecg.db")

st.title("ECG record viewer")
st.caption("Student project. Not a medical device.")
rid = st.number_input("Sample ID (shown on the device)", min_value=1000, max_value=9999, step=1)

if st.button("Show record"):
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)  # the viewer can only read
    row = con.execute("SELECT created_at, fs, samples, label, bpm, details FROM records WHERE id = ?",
                      (int(rid),)).fetchone()
    con.close()
    if row is None:
        st.error("No record with that ID.")
    else:
        created, fs, samples, label, bpm, details = row
        x = json.loads(samples)
        st.subheader(label if bpm is None else f"{label}: {bpm:.0f} BPM")
        st.write(f"Recorded {created} (UTC)")
        st.line_chart(pd.DataFrame({"ECG (ADC counts)": x}, index=np.arange(len(x)) / fs),
                      x_label="Time (s)")
        st.json(json.loads(details))
```

### B4.6 Running the server

Terminal 1 (API):

```powershell
cd server
$env:ECG_API_KEY = "<the key you generated>"
.\.venv\Scripts\python.exe -m flask --app app run --host 0.0.0.0 --port 5000
```

Terminal 2 (viewer):

```powershell
cd server
.\.venv\Scripts\python.exe -m streamlit run viewer.py
```

Streamlit prints a **Network URL** (port 8501) that phones on the same hotspot can open.

Network checklist:

1. Turn on the phone hotspot and set it to **2.4 GHz** (on iPhone: **Maximize Compatibility**). Connect the laptop to it.
2. Run `ipconfig` and note the laptop's **IPv4 Address** under the Wi-Fi adapter. Put it in `SERVER_URL` in `secrets.h` and re-upload the ESP32 sketch. Hotspot IPs can change between sessions, so check this before every demo.
3. Flask must run with `--host 0.0.0.0`. The default (127.0.0.1) only accepts connections from the laptop itself.
4. When Windows Firewall asks about Python, allow **Private networks**. If the hotspot shows as a Public network, change it under **Settings → Network & internet → Wi-Fi → (hotspot) → Network profile type → Private**.
5. Quick test from the laptop (a flat line, so the expected label is `POOR_SIGNAL`):

```powershell
$body = @{ device_id = "pc-test"; fs = 250; samples = @(84) * 750 } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/records -ContentType "application/json" -Headers @{ "X-API-Key" = $env:ECG_API_KEY } -Body $body
```

---

# Part C: Testing, delivery and safety

## 8. Testing and validation

### 8.1 Firmware checks

| Test | Method | Pass condition |
|---|---|---|
| Sampling rate | Toggle a pin in the ISR (oscilloscope), or count ISR calls for 10 s | 125 Hz toggle, or 2,500 ± 2 calls |
| RAM | Compiler output after every build | Global variables under about 1,600 bytes |
| 50 Hz filter | Touch the A0 wire with a finger (picks up mains hum) and watch the live view, with and without the moving average | Hum much smaller with the filter |
| Leads off | Remove one electrode in IDLE and during RECORDING | IDLE shows LEADS OFF; recording aborts with a message |
| Button | Press 20 times quickly and slowly | Exactly one action per press |
| Joystick | Scroll and zoom across the whole recording in RESULT | No jumps past either end; reset works |

### 8.2 Link and network checks

| Test | Method | Pass condition |
|---|---|---|
| Checksum | Temporarily change one sample byte after computing the checksum on the Uno | ESP32 replies `NAK`; Uno retries; after 3 failures shows OFFLINE |
| No Wi-Fi | Switch off the hotspot, then record | `ERR,1`; OFFLINE result with the Uno's BPM |
| Server down | Stop Flask, then record | `ERR,2` within about 15 s; OFFLINE result |
| Wrong API key | Change the key in `secrets.h` | Server log shows 401; Uno shows OFFLINE |
| End to end | Record with the full system | `RES` within about 3 s; the ID opens the same recording in the viewer |

### 8.3 Classifier checks with PhysioNet recordings

This answers ECGo's problem of not being able to test irregular heartbeats. `send_test_record.py` downloads a 3-second excerpt from the MIT-BIH Arrhythmia Database, converts it to the device's format and posts it to the server.

```python
"""Send a 3-second MIT-BIH excerpt to the server in the device's format (250 Hz, 8-bit)."""
import json
import os
import sys
import urllib.request

import numpy as np
import wfdb
from scipy.signal import resample_poly

URL = os.environ.get("ECG_URL", "http://127.0.0.1:5000/api/records")
API_KEY = os.environ["ECG_API_KEY"]


def to_device_format(mv):
    """MIT-BIH millivolts at 360 Hz -> AD8232-like 8-bit samples at 250 Hz."""
    x = resample_poly(mv, 25, 36)        # 360 Hz x 25/36 = 250 Hz
    x = 84 + 56 * (x - np.median(x))     # 1.65 V baseline; about 1.1 V per mV; 5 V ADC -> 8-bit
    return np.clip(np.round(x), 0, 255).astype(int).tolist()


def send(record, start_s):
    rec = wfdb.rdrecord(record, pn_dir="mitdb", channels=[0],
                        sampfrom=int(start_s * 360), sampto=int((start_s + 3) * 360))
    body = json.dumps({"device_id": f"mitdb-{record}", "fs": 250,
                       "samples": to_device_format(rec.p_signal[:, 0])}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "X-API-Key": API_KEY})
    with urllib.request.urlopen(req, timeout=10) as resp:
        print(f"record {record} at {start_s:.0f} s ->", json.loads(resp.read()))


if __name__ == "__main__":
    # usage: python send_test_record.py <record> <start seconds>, e.g. 100 60
    send(sys.argv[1], float(sys.argv[2]))
```

To find where a rhythm starts inside a record, list its rhythm annotations:

```python
import wfdb
ann = wfdb.rdann("221", "atr", pn_dir="mitdb")
for sample, note in zip(ann.sample, ann.aux_note):
    if note:
        print(f"{sample / 360:7.1f} s  {note}")   # e.g. "(AFIB", "(N"
```

| MIT-BIH record | Rhythm in the record | Expected label |
|---|---|---|
| 100 | Mostly normal sinus rhythm | `NORMAL` |
| 201, 203, 219, 221 | Contain atrial fibrillation (pick a start time inside an `(AFIB` episode) | `IRREGULAR` most of the time |
| 119 | Frequent premature ventricular beats (bigeminy) | `POOR_SIGNAL` or `IRREGULAR` (see the limit in B4.3) |
| 232 | Sinus bradycardia with long pauses | `BRADYCARDIA`, or `POOR_SIGNAL` if fewer than 2 beats fit in 3 s |

Run about 20 excerpts per group and put a table of expected vs. actual labels in the report. A 3-second window will miss some cases. Report that limit as a finding.

### 8.4 Human recordings

- Each team member records 5 times while sitting still. Count the pulse at the wrist for 30 seconds at the same time and double it.
- Pass: device BPM within ±5 of the pulse count, server label `NORMAL` for resting team members, and device BPM within ±3 of the server BPM.
- Make one deliberately bad recording per person (talking, moving an arm). It should come back `POOR_SIGNAL`, not abnormal.

---

## 9. Project plan and milestones

### 9.1 Suggested roles

| Role | Owns |
|---|---|
| Hardware and power | Wiring, power, electrodes, layout and noise, perfboard and enclosure, Proteus simulation |
| Uno firmware | Sampling, FSM, OLED interface, joystick, R-peak detection |
| ESP32 and link | UART protocol on both sides, Wi-Fi, HTTP, network setup for the demo |
| Server and data | Flask API, classifier, SQLite, Streamlit viewer, PhysioNet testing, CNN stretch goal |

Assign names by preference. Everyone should be able to explain the whole data flow in section 3.

### 9.2 Milestones

The weeks assume about six weeks until the demo. Shift them to your deadline. Work in a phase can run in parallel across roles.

| Phase | Week | Work | Done when |
|---|---|---|---|
| 0. Start | 1 | Buy components (buy extra electrodes); install tools; create the repository; agree on the UART frame (B2) and the API (B4.2) | Everyone can build an empty sketch or run Flask |
| 1. Bring-up | 1–2 | Hardware steps H1–H5; Timer1 sampling and live OLED view; classifier tested on synthetic and PhysioNet data | Live ECG on the OLED at a measured 250 Hz; classifier table from 8.3 started |
| 2. Subsystems | 2–3 | FSM and R-peak detection on the Uno; ESP32 bridge (H6, B3); Flask API with SQLite | Uno shows BPM after a recording; ESP32 posts a test frame and gets a 201 |
| 3. Integration | 3–4 | Full chain Uno → ESP32 → server → Uno; RESULT screen with joystick, LEDs and buzzer; Streamlit viewer | End-to-end test in 8.2 passes |
| 4. Hardening | 4–5 | All tests in section 8; noise fixes (H7); perfboard and enclosure (H8) | Every test in section 8 passes on the soldered build |
| 5. Finish | 5–6 | Report, block diagram, demo script, spare batteries and electrodes; stretch goals only if all tests pass | Two full rehearsals of the demo on the hotspot |

### 9.3 Demo script

1. Show the hardware and the battery-only power. Explain why there is no mains connection.
2. Attach electrodes to a team member. Show the live waveform and LEADS OK; pull one electrode off to show the leads-off warning.
3. Record. Point out the FSM states as the screen changes.
4. Show the result: ID, BPM, label, green LED. Scroll and zoom with the joystick.
5. Open the viewer on a phone and enter the ID.
6. Post an atrial fibrillation excerpt with `send_test_record.py` to show an `IRREGULAR` result.
7. Turn off the hotspot and record again to show the OFFLINE fallback.

---

## 10. Safety and privacy

- **Battery power only.** Never connect the device to a mains adapter while electrodes are attached.
- **USB counts as a mains connection when the laptop is charging.** With electrodes on a person, the Uno or ESP32 may only be plugged into a laptop running on battery with its charger unplugged. Otherwise, debug with the Proteus model or with PhysioNet data.
- **Not a medical device.** Show "not a medical device" in the viewer and say it in the demo. A result here says nothing reliable about anyone's health; a worrying result means seeing a doctor, not trusting the device.
- **Electrodes are single use.** Don't share them between people, don't place them on broken or irritated skin, and stop if the skin reacts to the gel.
- Don't test on anyone with a pacemaker or other implanted heart device.
- **Privacy.** Records are stored under a random ID with no names. ECG data is health data: keep `ecg.db` out of git, don't upload it anywhere, and delete it after the project. The API key keeps other devices on the hotspot from adding records. The system uses plain HTTP, which is acceptable on a private hotspot for a lab demo but not for real patient data.

---

## 11. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Sketch upload to the Uno fails | The ESP32 is driving D0 | Unplug the D0 wire during upload |
| OLED stays blank | Wrong address, SDA/SCL swapped, or the SPI version of the module | Run the I2C scanner; check wiring; check for 4 pins |
| Compile says low memory, or the Uno resets randomly | RAM exhausted | Use the `_1_` U8g2 constructor, `F("...")` strings, 8-bit samples; check the global variable figure |
| Flat line | Electrode off, AD8232 not powered, or OUTPUT not reaching A0 | Check LO+/LO-; measure 3.3 V at the AD8232's 3.3V pin; check the A0 wire |
| Waveform stuck near 0 or 168 (the AD8232's 0 V and 3.3 V limits) | Signal saturating | Re-seat electrodes; let the AD8232 settle for a few seconds after attaching |
| Thick, fuzzy trace | 50 Hz mains interference | Move away from chargers and fluorescent lights; keep the electrode cable away from mains cables; confirm the moving average is on |
| Wandering baseline | Breathing or movement | Sit still, breathe normally; the server's 0.5 Hz high-pass removes the rest |
| Waveform upside down | RA and LA swapped | Swap the clips; BPM still works either way |
| Spikes every few hundred milliseconds | Wi-Fi activity coupling into the analog signal | Move the ESP32 away from the AD8232; keep grounds short; add the 470 µF capacitor |
| ESP32 never connects | 5 GHz hotspot, or wrong password | Set the hotspot to 2.4 GHz; check `secrets.h` |
| ESP32 resets during upload | Supply dips during Wi-Fi transmission | Add or check the 470 µF capacitor; replace weak batteries; consider a separate 5 V buck module |
| `ERR,2` but the server is running | Wrong IP, Flask on 127.0.0.1, or the firewall | Re-check `ipconfig`; use `--host 0.0.0.0`; allow Python on private networks |
| Every recording comes back `POOR_SIGNAL` | Noisy signal, or `MIN_BEAT_CORR` too strict | Check the trace in the viewer; improve electrode contact; tune the threshold with saved recordings |
| Healthy team members get `IRREGULAR` | Normal breathing-related heart rate variation | Raise `IRREGULAR_RATIO` slightly, based on your 8.4 recordings |

---

## 12. Stretch goals

Start these only after every test in section 8 passes.

### 12.1 1D CNN beat classifier

ECGo's model (a DETR-style transformer based on Hu et al., 2022) has about 9 million parameters and its code requires a CUDA GPU, which is too heavy for this project. A small CNN trained on single beats is enough.

1. Use the [Kaggle ECG Heartbeat Categorization Dataset](https://www.kaggle.com/datasets/shayanfazeli/heartbeat). It contains single heartbeats from MIT-BIH, resampled to 125 Hz and padded to 187 samples, in five classes (N, S, V, F, Q). About 83 % of the beats are normal, so use class weights and report per-class F1 scores, not only accuracy.
2. **Test on patients the model hasn't seen.** The Kaggle CSV files have no record numbers, so you can't check whether the same patient appears in both their training and test files. ECGo's random split had exactly this problem (section 2.1). For a fair test score, also build beats directly from MIT-BIH with `wfdb` and split by record, as de Chazal et al. (2004) did. Train on records 101, 106, 108, 109, 112, 114, 115, 116, 118, 119, 122, 124, 201, 203, 205, 207, 208, 209, 215, 220, 223 and 230. Test on the other 22 records, and leave out the paced records 102, 104, 107 and 217.
3. Train a small 1D CNN (for example two Conv1D blocks of 32 and 64 filters, global average pooling and a dense layer) in Keras or PyTorch. Save the model next to `classifier.py`.
4. Prepare device recordings exactly the way the training beats were built: band-pass filter, resample 250 → 125 Hz (`resample_poly(x, 1, 2)`), scale to 0–1, cut one segment per R peak and pad with zeros to 187 samples. Put this in one function that both the training script and `classifier.py` call. Then plot one training beat and one device beat side by side to confirm they look alike. ECGo skipped this check, and its model received raw ADC counts instead of the normalized signal it was trained on.
5. Run the CNN after the rule checks. Base the decision on the class predicted for each beat: if any beat is class S or V with high confidence, return a new label such as `ECTOPIC_BEATS` (code 1). Keep the rules as the fallback.
6. Expect lower accuracy on AD8232 data than on the test set: MIT-BIH comes from clinical Holter recorders with a different lead and less noise. Measure the CNN on your own recordings and PhysioNet excerpts and report both.

### 12.2 Other extensions

- **Longer recordings.** 4 s at 250 Hz uses 1,000 bytes, the most the Uno's RAM allows. Longer recordings need the ESP32 to receive samples while they are being recorded, or a board with more RAM.
- **Second OLED.** Buy a module with an address jumper or resistor for 0x3D, so you don't have to rework it the way ECGo did.
- **HTTPS** with a hosted server, if the device needs to work away from the hotspot.

---

## 13. References

- [ECGo on Devpost](https://devpost.com/software/ecgo): the project this design is based on
- [ECGo source code on GitHub](https://github.com/fightingj305/ecgo): ESP32 sketch, Streamlit app, model and dataset scripts (reviewed in section 2.1)
- Hu R, Chen J, Zhou L. A transformer-based deep neural network for arrhythmia detection using continuous ECG signals. *Computers in Biology and Medicine*, 2022, 144: 105325. The model ECGo credits.
- de Chazal P, O'Dwyer M, Reilly RB. Automatic classification of heartbeats using ECG morphology and heartbeat interval features. *IEEE Transactions on Biomedical Engineering*, 2004, 51(7): 1196–1206. The patient-wise split of MIT-BIH used in 12.1.
- [SparkFun AD8232 Heart Rate Monitor Hookup Guide](https://learn.sparkfun.com/tutorials/ad8232-heart-rate-monitor-hookup-guide): module pins, electrode placement, example code
- [Analog Devices AD8232 product page and datasheet](https://www.analog.com/en/products/ad8232.html)
- ATmega328P datasheet (Microchip): Timer/Counter1 CTC mode, ADC, external interrupts, USART
- [U8g2 library](https://github.com/olikraus/u8g2): page-buffer mode and drawing functions
- [Arduino-ESP32 documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/): Wi-Fi, HTTPClient, UART
- [ArduinoJson](https://arduinojson.org/)
- [MIT-BIH Arrhythmia Database on PhysioNet](https://physionet.org/content/mitdb/1.0.0/) and the [wfdb Python package](https://github.com/MIT-LCP/wfdb-python)
- [Flask](https://flask.palletsprojects.com/) and [Streamlit](https://docs.streamlit.io/) documentation
