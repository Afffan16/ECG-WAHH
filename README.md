# WAHHECG

**Portable Wi-Fi ECG monitor with arrhythmia detection**

WAHHECG is a battery-powered ECG monitor built around an Arduino Uno. Three electrodes on the chest feed an AD8232 heart-signal amplifier. The Uno records 3 seconds at exactly 250 samples per second, finds the heartbeats, and shows the waveform and heart rate on a small OLED screen. An ESP32 then sends the recording over Wi-Fi to a laptop, where signal-quality rules and a small neural network check the rhythm. The reply carries the result back to the device, and anyone with the recording's 4-digit sample ID can open it on a phone.

Embedded Systems Design Lab, Bahria University Karachi Campus. *WAHH* stands for the team: **W**aqas, **A**ffan, **H**uzaifa and **H**asan.

> **Not a medical device.** This is a student project. Its results must not be used to diagnose or treat anyone. The device runs on batteries only and is never connected to mains power while electrodes are attached.

![WAHHECG system overview: electrodes, AD8232, Arduino Uno, level shifter, ESP32, laptop server and viewer](HARDWARE/images/block_diagram.png)

## Contents

- [WAHHECG](#wahhecg)
  - [Contents](#contents)
  - [1. The objective](#1-the-objective)
  - [2. What it tells you](#2-what-it-tells-you)
  - [3. How it works](#3-how-it-works)
  - [4. Inside the hardware](#4-inside-the-hardware)
  - [5. Inside the software](#5-inside-the-software)
  - [6. Course labs in action](#6-course-labs-in-action)
  - [7. Results so far](#7-results-so-far)
  - [8. What we improved over ECGo](#8-what-we-improved-over-ecgo)
  - [9. Key design decisions](#9-key-design-decisions)
  - [10. Get started](#10-get-started)
    - [Try it without hardware](#try-it-without-hardware)
    - [Build the real device](#build-the-real-device)
  - [11. Find your way around](#11-find-your-way-around)
  - [12. Safety and privacy](#12-safety-and-privacy)
  - [13. Team](#13-team)
  - [14. Status and next steps](#14-status-and-next-steps)
  - [15. References](#15-references)

---

## 1. The objective

Build a complete embedded system that turns a raw heart signal into a clear and honest result, on a microcontroller with 2 KB of RAM, powered by AA batteries.

| Goal | How WAHHECG meets it |
|---|---|
| **Record a clean ECG** | A Timer1 interrupt samples at exactly 250 Hz, a 5-point moving average removes 50 Hz mains hum, and recording is blocked while an electrode is off |
| **Always give a result** | The Uno computes heart rate and rhythm itself, so it still shows a result (marked OFFLINE) without Wi-Fi or a server |
| **Warn without false alarms** | Slow, fast and irregular heartbeats and ectopic beats are flagged; a noisy recording gets "re-record" instead of an alarm |
| **Keep and share recordings** | Each recording is stored under a random 4-digit sample ID that opens in a web viewer on any phone on the same hotspot |
| **Apply the course** | Six lab topics do real work in the firmware ([section 6](#6-course-labs-in-action)) |
| **Stay safe** | Battery power only, and labelled "not a medical device" on the start-up screen and in the viewer |

## 2. What it tells you

Every recording ends with a heart rate and one of six results:

| Result | Meaning | On the device |
|---|---|---|
| `NORMAL` | Regular rhythm, 50 to 100 beats per minute | Green LED |
| `BRADYCARDIA` | Slow heart rate: below 50 BPM | Red LED and 3 beeps |
| `TACHYCARDIA` | Fast heart rate: above 100 BPM | Red LED and 3 beeps |
| `IRREGULAR` | The gaps between beats vary by more than 20 % of their average | Red LED and 3 beeps |
| `ECTOPIC_BEATS` | The neural network found an extra beat that starts in the ventricles | Red LED and 3 beeps |
| `POOR_SIGNAL` | Flat, clipped or noisy recording | "Re-record" on the screen, no LED |

A 3-second recording holds only 2 to 4 heartbeats, and guidelines use at least 30 seconds of ECG to diagnose atrial fibrillation. So the results describe the rate and rhythm ("irregular rhythm"), not a named disease.

## 3. How it works

One recording, from the button press to a phone screen:

1. **Press record.** The button triggers an interrupt (INT0), and the Uno's state machine moves from IDLE to RECORDING.
2. **Sample.** A Timer1 interrupt reads the AD8232 every 4 ms, averages the last 5 readings and stores 750 8-bit samples (3 s).
3. **Analyse on the Uno.** It finds the R peaks (the tall spike of each heartbeat) and computes the heart rate and how uneven the beats are.
4. **Send to the ESP32.** One 759-byte frame with a checksum crosses the serial link at 38400 baud in about 0.2 s. The ESP32 answers ACK, or NAK and the Uno sends again (up to 3 tries).
5. **Upload.** The ESP32 posts the samples as one JSON request to the laptop's Flask server over a 2.4 GHz phone hotspot.
6. **Classify and store.** The server checks signal quality, filters the signal, runs the neural network on every beat, applies the rhythm rules and stores the recording under a new sample ID.
7. **Show the result.** The reply travels back through the ESP32 to the Uno. The OLED shows the ID, heart rate and result, the LEDs and buzzer react, and the joystick scrolls and zooms the recording.
8. **Review anywhere.** Anyone with the ID opens the Streamlit viewer and sees the waveform and the network's verdict on each beat.

If Wi-Fi or the server is down at step 5, the Uno shows its own result from step 3, marked OFFLINE.

![What the OLED shows in each state: IDLE, RECORDING, UPLOADING, RESULT, an abnormal result and an offline result](HARDWARE/images/oled_screens.png)

## 4. Inside the hardware

| Part | Job |
|---|---|
| Arduino Uno R3 | Samples the ECG, runs the state machine, drives the screen, LEDs and buzzer |
| AD8232 module, ECG cable, gel electrodes | Amplifies the heart signal 1,100 times and filters it to 0.5-40 Hz |
| ESP32 DevKit V1 | Wi-Fi bridge between the Uno and the laptop |
| 0.96" OLED (SSD1306, I2C) | Live waveform, heart rate and results |
| Joystick and push button | Review the recording; start a recording |
| Green and red LEDs, active buzzer | Show a normal or abnormal result |
| BSS138 level shifter | Joins the Uno's 5 V serial pins to the ESP32's 3.3 V pins |
| 6 x AA batteries | Power for more than 10 hours (estimated), with no mains connection |

The [hardware guide](HARDWARE/README.md) is the single source of truth for building it: all 20 parts with an image of each, the pin map, wiring images, electrode placement, and 8 build steps that each end with a check.

![Final circuit diagram](HARDWARE/images/circuit_diagram.png)

<table>
  <tr>
    <td align="center"><a href="HARDWARE/images/wiring/02_ad8232_to_uno.png"><img src="HARDWARE/images/wiring/02_ad8232_to_uno.png" width="260" alt="AD8232 to Uno wiring"></a><br>AD8232 to Uno</td>
    <td align="center"><a href="HARDWARE/images/wiring/06_esp32_level_shifter.png"><img src="HARDWARE/images/wiring/06_esp32_level_shifter.png" width="260" alt="ESP32 and level shifter wiring"></a><br>ESP32 and level shifter</td>
    <td align="center"><a href="HARDWARE/images/wiring/07_electrode_placement.png"><img src="HARDWARE/images/wiring/07_electrode_placement.png" width="260" alt="Electrode placement"></a><br>Electrode placement</td>
  </tr>
</table>

## 5. Inside the software

| Program | Runs on | Job |
|---|---|---|
| [`uno_ecg`](SOFTWARE/firmware/uno_ecg/uno_ecg.ino) | Arduino Uno | Sampling, state machine, OLED, R-peak detection, serial frame |
| [`esp32_bridge`](SOFTWARE/firmware/esp32_bridge/esp32_bridge.ino) | ESP32 | Serial frame in, HTTP request out, result back to the Uno |
| [`server`](SOFTWARE/server/) | Laptop (Python) | Flask API, classifier and neural network, SQLite database, Streamlit viewer |
| [`ml`](SOFTWARE/ml/) | Laptop (Python) | Builds the training set from MIT-BIH and trains the neural network |

**The neural network.** A small 1D convolutional neural network (CNN) with 17,588 weights looks at each heartbeat and sorts it into the standard classes: normal, supraventricular ectopic, ventricular ectopic or fusion. It was trained on the MIT-BIH Arrhythmia Database after every recording was converted into exactly the format the device produces (250 Hz, 8-bit, the AD8232's filters), by the same code the server runs. Training and test patients are kept apart. The server runs the network in plain NumPy on the laptop's CPU and falls back to the rules if the model file is missing.

The [software guide](SOFTWARE/README.md) explains every file, the serial frame and the API, and how to install, run and test each part on Windows.

## 6. Course labs in action

| Lab | Topic | What it does in WAHHECG | Where in `uno_ecg.ino` |
|---|---|---|---|
| 3 | Display | U8g2 in page mode on the 128 x 64 OLED: live trace, progress bar, result screen, zoomable review | `drawIdle()`, `drawRecording()`, `drawReview()` |
| 5 | Finite state machine | IDLE, RECORDING, UPLOADING, RESULT | `loop()` |
| 6 | ADC | Register-level ADC on A0 for the ECG; `analogRead()` on A1 and A2 for the joystick | `startSampling()`, `handleJoystick()` |
| 9 | Interrupts and timers | Timer1 CTC interrupt at exactly 250 Hz; INT0 interrupt for the record button | `ISR(TIMER1_COMPA_vect)`, `onButton()` |
| 10 | I2C | Register-level TWI driver at 400 kHz for the OLED | `oledByteCb()` |
| 14 | USART | Register-level USART at 38400 baud with a receive interrupt; binary frame with a checksum, ACK/NAK and retries | `uartBegin()`, `ISR(USART_RX_vect)`, `sendFrame()` |

## 7. Results so far

Everything below was checked on a Windows PC. The hardware hasn't been assembled yet.

| Check | Result |
|---|---|
| Firmware | All 10 sketches compile. `uno_ecg` uses 1,543 of the Uno's 2,048 bytes of RAM (budget: 1,600) and 50 % of its flash. |
| Automated tests | 60 of 60 pass, covering the classifier, the API, the serial protocol and the neural network |
| Full chain in software | A Python copy of the Uno and ESP32 logic sent normal, fast, slow, irregular and ectopic recordings, a corrupted frame and a wrong API key to the live server. Every reply was the expected one. |
| Neural network on 22 patients it never saw | Ventricular ectopic beats: F1 score 0.776. Per 3-second recording, it flagged 73 % of the recordings containing a ventricular (or fusion) beat, with 0.7 % false alarms. |

3-second MIT-BIH excerpts, converted to the device's format:

| Rhythm (MIT-BIH records) | Expected | Rules only | Rules + neural network |
|---|---|---|---|
| Normal sinus rhythm (100) | `NORMAL` | 19 of 20 | 19 of 20 |
| Atrial fibrillation (201, 203, 219, 221) | `IRREGULAR` | 15 of 20 | 12 of 20, plus 3 `ECTOPIC_BEATS` on excerpts that contain ventricular beats |
| Premature ventricular beats (119, 200, 233) | `ECTOPIC_BEATS` | Can't name them: 10 `POOR_SIGNAL`, 9 `IRREGULAR`, 2 `BRADYCARDIA` | **16 of 21** |
| Sinus bradycardia with pauses (232) | `BRADYCARDIA` or `POOR_SIGNAL` | 5 of 20 | 5 of 20 |

What the numbers mean:

- The neural network gives a specific answer for ventricular ectopic beats, which the rules alone could only call "irregular" or "re-record".
- Some misses come from the 3-second window, not from bugs. In 5 atrial fibrillation excerpts the beats happened to be evenly spaced, and record 232 is slow because of pauses longer than the window.
- The network doesn't reliably spot supraventricular ectopic beats (F1 0.065), so they don't trigger `ECTOPIC_BEATS`. When they come early, they usually trigger `IRREGULAR`.
- The test data are clinical recordings converted to the device's format. Real AD8232 recordings, with chest placement and more noise, still need to be checked.

![Left: median normal and ventricular beats from the training set in the device format. Right: a synthetic recording passed through the same code.](SOFTWARE/ml/results/beat_comparison.png)

*Left: the median normal (blue) and ventricular (red) beat in the training set, after conversion to the device's format. Right: a synthetic recording passed through the same code. The network sees every beat in this form.* Full reports: [training](SOFTWARE/ml/results/training_report.md) and [MIT-BIH excerpts](SOFTWARE/ml/results/physionet_eval.md).

## 8. What we improved over ECGo

WAHHECG builds on [ECGo](https://devpost.com/software/ecgo), a TreeHacks 2025 project with the same idea: an ESP32 read an AD8232 for 3 seconds, and a server ran a neural network on the recording. Reading [ECGo's source code](https://github.com/fightingj305/ecgo) showed why its model never received a signal like the one it was trained on. WAHHECG keeps the hardware idea and fixes each problem:

| | ECGo | WAHHECG |
|---|---|---|
| Sampling | `analogRead()` in the main loop, between screen redraws: about 20 samples per second | Timer1 interrupt: exactly 250 samples per second |
| Upload | One HTTP request per sample (60-80 per recording), read back newest first | One JSON request with all 750 samples, in order |
| Model input | Trained on normalised millivolts, then fed raw ADC counts | One preprocessing function, used for training and on the server |
| Model size | Transformer with about 9 million parameters; needs a CUDA GPU | Rules plus a 17,588-weight CNN that runs on any laptop CPU |
| Model testing | Random split, so the same patients appear in training and validation | Split by patient (de Chazal et al., 2004): 22 test patients never seen in training |
| Noise | Noisy recordings reported as arrhythmia | Signal-quality check answers `POOR_SIGNAL` ("re-record") |
| Electrode off | Only displayed | Recording blocked or aborted |
| No Wi-Fi | Waits at start-up until Wi-Fi connects | Records anyway and shows the Uno's own result, marked OFFLINE |
| Sample IDs | Random 0-9999, not checked for repeats | Random 1000-9999, checked against the database |
| Secrets | A database token published in a notebook | Keys only in a git-ignored `secrets.h` and an environment variable |

## 9. Key design decisions

- **2 KB of RAM.** 8-bit samples (750 bytes), U8g2 in page mode (a 128-byte screen buffer instead of 1,024) and register-level serial and I2C drivers keep global RAM at 1,543 bytes.
- **Two voltages.** The AD8232 and the ESP32 run on 3.3 V and the Uno on 5 V. The AD8232 takes the Uno's 3.3 V pin, and a level shifter joins the serial lines.
- **One ADC.** The ECG and the joystick share the Uno's converter, so the joystick is read only after recording, when sampling has stopped.
- **50 Hz mains hum.** At 250 Hz, averaging 5 samples cancels 50 Hz and 100 Hz exactly.
- **A reliable serial link.** 38400 baud has a 0.16 % timing error on a 16 MHz Uno, against about 2.1 % at 115200. Each frame carries a checksum, and the ESP32 confirms it before uploading.
- **Battery life.** 6 x AA cells hold about 2,000 mAh, four times a 9 V block, and cope better with the ESP32's Wi-Fi current bursts.
- **Networking.** University Wi-Fi usually blocks devices from reaching each other, and the ESP32 only uses 2.4 GHz, so the demo runs on a 2.4 GHz phone hotspot.
- **Noise isn't arrhythmia.** The server checks signal quality first and answers `POOR_SIGNAL` rather than raising an alarm.

## 10. Get started

### Try it without hardware

You need Python 3.11 or newer on Windows. In a PowerShell window, install and start the server (any key value works for a local test):

```powershell
cd WAHHECG\SOFTWARE\server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ECG_API_KEY = "local-test"
.\.venv\Scripts\python.exe -m flask --app app run --port 5000
```

In a second PowerShell window, send a simulated recording through the device logic, then open the viewer:

```powershell
cd WAHHECG\SOFTWARE\server
$env:ECG_API_KEY = "local-test"
.\.venv\Scripts\python.exe simulate_device.py --pvc
.\.venv\Scripts\python.exe -m streamlit run viewer.py
```

Output from our run (your sample ID will differ):

```
4. ESP32 checks the frame and answers ACK
5. ESP32 POST http://127.0.0.1:5000/api/records -> HTTP 201
6. ESP32 -> Uno: RES,8228,1,72,ECTOPIC_BEATS
7. Uno shows ID 8228, 72 BPM, ECTOPIC_BEATS (red LED + 3 beeps)
   CNN beats: 0.31s N 0.94, 1.14s N 0.94, 1.68s V 0.99, 2.80s N 0.96
```

Enter the ID in the viewer to see the recording. Other scenarios: `--bpm 120`, `--irregular`, `--corrupt`, or a real MIT-BIH excerpt with `--record 233 --start 120`.

### Build the real device

1. **Get the parts:** [hardware guide, section 1](HARDWARE/README.md#1-components).
2. **Build and test it in 8 steps**, with a small test sketch for each: [build steps H1-H8](HARDWARE/README.md#6-build-steps-h1-to-h8).
3. **Flash the firmware.** Copy `secrets.example.h` to `secrets.h` first: [firmware](SOFTWARE/README.md#3-firmware-uno-and-esp32).
4. **Start the server and viewer** on a laptop connected to a 2.4 GHz phone hotspot: [server](SOFTWARE/README.md#4-server-set-up-and-run).
5. **Attach the electrodes** ([placement](HARDWARE/README.md#5-electrode-placement)), press record and read the result ([using the device](SOFTWARE/README.md#5-using-the-device)).

## 11. Find your way around

| I want to... | Go to |
|---|---|
| See and buy the parts | [Components](HARDWARE/README.md#1-components) |
| Wire it up | [Pin map and wiring](HARDWARE/README.md#4-pin-map-and-wiring), [final circuit diagram](HARDWARE/README.md#7-final-circuit-diagram-and-wire-list) |
| Place the electrodes | [Electrode placement](HARDWARE/README.md#5-electrode-placement) |
| Build and test it step by step | [Build steps H1-H8](HARDWARE/README.md#6-build-steps-h1-to-h8), [hardware tests](HARDWARE/README.md#8-hardware-tests) |
| Know what each software file does | [What each file does](SOFTWARE/README.md#2-what-each-file-does) |
| Flash the firmware | [Firmware: Uno and ESP32](SOFTWARE/README.md#3-firmware-uno-and-esp32) |
| Run the server and viewer | [Server: set up and run](SOFTWARE/README.md#4-server-set-up-and-run) |
| Use the device | [Using the device](SOFTWARE/README.md#5-using-the-device) |
| Understand the serial frame and the API | [Interfaces](SOFTWARE/README.md#6-interfaces) |
| Understand or retrain the neural network | [Classifier and CNN](SOFTWARE/README.md#7-classifier-and-cnn) |
| Run the tests | [Software testing](SOFTWARE/README.md#8-testing) |
| Prepare the demo | [Demo script](SOFTWARE/README.md#9-demo-script) |
| Fix a problem | [Software troubleshooting](SOFTWARE/README.md#10-troubleshooting), [hardware troubleshooting](HARDWARE/README.md#10-troubleshooting) |

```
WAHHECG/
├─ README.md            this overview
├─ HARDWARE/
│  ├─ README.md         build guide: parts, power, wiring, electrodes, build steps, tests
│  ├─ images/           component and wiring images, circuit and block diagrams, screen mock-ups
│  └─ tools/            regenerates every image from code
└─ SOFTWARE/
   ├─ README.md         software guide: files, set-up, interfaces, testing, demo
   ├─ firmware/         uno_ecg, esp32_bridge, and a test sketch for each build step
   ├─ server/           Flask API, classifier, neural network, viewer, tools, 60 tests
   └─ ml/               training-set builder, CNN training, results reports
```

The design behind all of this is in [`ECG_Monitor_Implementation_Plan.md`](../ECG_Monitor_Implementation_Plan.md), in the folder above `WAHHECG`.

## 12. Safety and privacy

- **Battery power only.** Never connect the device to mains power while electrodes are attached.
- **USB counts as mains when the laptop is charging.** With electrodes on a person, connect the Uno or ESP32 only to a laptop running on battery with its charger unplugged.
- **Electrodes are single use** and never go on broken or irritated skin. Don't test on anyone with a pacemaker or another implanted heart device.
- **Privacy.** Recordings are stored under a random ID with no names, but they are health data. Keep `ecg.db` out of git (it is in `.gitignore`), don't upload it anywhere, and delete it after the project. The API key stops other devices on the hotspot from adding records.

## 13. Team

| Name | Student ID |
|---|---|
| Muhammad Affan bin Aamir | 02-131242-064 (TEAM LEAD) |
| Huzaifa Rehman | 02-131242-027 |
| Waqas | 02-131242-122 |
| Syed Muhammad Hasan | 02-131242-102 |

The work splits into four areas: hardware and power, Uno firmware, the ESP32 and the link, and the server and data.

## 14. Status and next steps

**Done**

- Software: Uno and ESP32 firmware, a test sketch for each build step, the Flask server, the classifier with the trained neural network, the viewer, and simulation and test tools. All 60 tests pass.
- Hardware documentation: 20 component images, 7 wiring images, the circuit diagram, and 8 build steps with checks.

**Next**

1. Create `secrets.h` with the hotspot name and password, the laptop's IP address and the API key.
2. Assemble and test the hardware, steps H1 to H8.
3. Record each team member 5 times and compare the device's BPM with a pulse count.
4. Rehearse the demo twice on the hotspot.

**Ideas for later**

- Teach the network to recognise movement noise, so it is never reported as an ectopic beat.
- Stream samples to the ESP32 while recording, to allow 30-second recordings.
- Show the battery level on the screen.
- Set up Wi-Fi on the device without recompiling.

## 15. References

- [ECGo on Devpost](https://devpost.com/software/ecgo) and [its source code](https://github.com/fightingj305/ecgo): the project this design builds on.
- de Chazal P, O'Dwyer M, Reilly RB. Automatic classification of heartbeats using ECG morphology and heartbeat interval features. *IEEE Transactions on Biomedical Engineering*, 2004, 51(7): 1196-1206. The patient-wise split used to test the network.
- Hu R, Chen J, Zhou L. A transformer-based deep neural network for arrhythmia detection using continuous ECG signals. *Computers in Biology and Medicine*, 2022, 144: 105325. The model ECGo credits.
- [MIT-BIH Arrhythmia Database on PhysioNet](https://physionet.org/content/mitdb/1.0.0/) and the [wfdb Python package](https://github.com/MIT-LCP/wfdb-python)
- [Analog Devices AD8232 datasheet](https://www.analog.com/en/products/ad8232.html) and the [SparkFun AD8232 hookup guide](https://learn.sparkfun.com/tutorials/ad8232-heart-rate-monitor-hookup-guide)
- ATmega328P datasheet (Microchip): Timer/Counter1, ADC, external interrupts, USART, TWI
- [U8g2](https://github.com/olikraus/u8g2), [Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/), [ArduinoJson](https://arduinojson.org/), [Flask](https://flask.palletsprojects.com/) and [Streamlit](https://docs.streamlit.io/) documentation
