# WAHHECG status report

Date: 27 November 2026
Scope: the `WAHHECG` folder built from `ECG_Monitor_Implementation_Plan.md` ("the plan"). Spec files in this folder: [requirements](requirements.md), [design](design.md), [tasks](tasks.md).

## 1. Summary

**Software: complete and verified on this PC. Hardware: fully documented, not yet built or run.**

- All 16 spec tasks are done. Every requirement in `requirements.md` is met, as far as can be checked without the physical device.
- All 10 Arduino sketches compile. The 60 automated server tests pass.
- A software copy of the device ran against the live server and got the expected result in every scenario.
- The trained CNN is part of every result the server sends back to the device.
- An independent validation check against the original request passed. It compared the pin map, the UART protocol, the HTTP API and the README claims with the code.
- Nothing has run on real boards yet. Section 6 lists what that leaves unproven.

## 2. What was delivered

```
WAHHECG/
├─ README.md                 project overview: objective, how it works, results, ECGo comparison,
│                            design decisions, quick start, team, references
├─ SOFTWARE/                 41 files (including README.md and .gitignore)
│  ├─ firmware/              uno_ecg, esp32_bridge (+ secrets.example.h), 8 bring-up sketches
│  ├─ server/                Flask API, classifier, NumPy CNN + trained model, Streamlit viewer,
│  │                         simulator and test tools, 60 pytest tests
│  └─ ml/                    dataset builder, CNN training, beat comparison, results reports
└─ HARDWARE/                 67 files
   ├─ README.md              build guide: single source of truth for the hardware
   ├─ images/                20 component images, 7 wiring images, block diagram,
   │                         final circuit diagram, OLED screen mock-ups (each as PNG + SVG)
   └─ tools/                 image generator (one pin table shared by all drawings)
```

The folder holds 109 files: 27 Python files (3,599 lines), 10 Arduino sketches (1,061 lines), 5 Markdown documents (932 lines), 31 PNG and 30 SVG images, and the model file (75 KB).

## 3. Requirement status

| # | Requirement | Status | Evidence |
|---|---|---|---|
| R1 | Folder structure | Done | `WAHHECG/SOFTWARE`, `WAHHECG/HARDWARE` |
| R2 | Uno firmware (plan B1) | Done; compiled, not run on hardware | 16,206 B flash (50 %), 1,543 B RAM (75 %, limit 1,600) |
| R3 | UART protocol (plan B2) | Done | Same frame and reply lines in both sketches; Python copy tested (round trip, bad checksum and bad headers give NAK) |
| R4 | ESP32 bridge (plan B3) | Done; compiled, not run on hardware | esp32 core 4.0.0: 1,097,953 B flash (83 %), 52,480 B RAM (16 %) |
| R5 | Server API and storage (plan B4.2, B4.4) | Done, tested | Valid upload stored; wrong, missing and non-ASCII keys give 401; invalid bodies give 400; no free ID gives 503 |
| R6 | Rule classifier (plan B4.3) | Done, tested | All plan B4.3 synthetic cases pass |
| R7 | CNN (plan 12.1) | Done: trained, exported, integrated | Results in section 4.4; NumPy output matches PyTorch to about 1e-6; falls back to the rules if the model is missing |
| R8 | Viewer and test tools | Done, run | Simulator, viewer, `send_test_record.py`, `evaluate_physionet.py`, Proteus file generator |
| R9 | Documentation | Done | 3 READMEs; all 43 links resolve; every image is referenced; validation passed |

## 4. Verification evidence

### 4.1 Firmware compile results

Toolchain: arduino-cli 1.5.1, Arduino AVR Boards 1.8.8, esp32 by Espressif 4.0.0, U8g2 2.36.19, ArduinoJson 7.4.3. Every sketch compiled with exit code 0.

| Sketch | Board | Flash | Global RAM |
|---|---|---|---|
| `uno_ecg` | Uno | 16,206 B (50 %) | 1,543 B (75 %) |
| `esp32_bridge` | ESP32 Dev Module | 1,097,953 B (83 %) | 52,480 B (16 %) |
| `h3_i2c_scanner` | Uno | 3,960 B (12 %) | 404 B (19 %) |
| `h3_oled_hello` | Uno | 9,950 B (30 %) | 692 B (33 %) |
| `h4_ad8232_plotter` | Uno | 2,476 B (7 %) | 200 B (9 %) |
| `h5_inputs_outputs` | Uno | 3,272 B (10 %) | 203 B (9 %) |
| `h6_uart_ping_uno` | Uno | 11,322 B (35 %) | 914 B (44 %) |
| `h6_uart_ping_esp32` | ESP32 Dev Module | 288,757 B (22 %) | 23,240 B (7 %) |
| `b34_link_test_uno` | Uno | 12,798 B (39 %) | 1,702 B (83 %) |
| `t81_sample_rate` | Uno | 2,420 B (7 %) | 210 B (10 %) |

### 4.2 Automated tests

`pytest` in `SOFTWARE/server`: **60 passed** (Python 3.14.2, pytest 9.2). They cover:
- **Classifier:** the plan B4.3 cases.
- **CNN decision paths:** tested with a stub model.
- **API:** the plan B4.4 cases.
- **Protocol:** frame, checksum and reply lines.
- **Device vs. server:** Uno BPM within 3 of the server BPM (plan 8.4).
- **Shipped model:** loads, matches PyTorch, and gives the expected end-to-end labels.

### 4.3 End-to-end runs against the live server

`simulate_device.py` sends each recording through Python copies of the Uno and ESP32 logic, then through the real API.

| Input | Result line to the Uno |
|---|---|
| Synthetic 72 BPM | `RES,1871,0,72,NORMAL` |
| 120 BPM / 42 BPM | `TACHYCARDIA` / `BRADYCARDIA` |
| Uneven beat spacing | `RES,1004,1,76,IRREGULAR` |
| One premature ventricular beat | `RES,8228,1,72,ECTOPIC_BEATS` (CNN: beat 3 = V, 0.99) |
| Electrodes swapped (inverted) | `RES,7467,0,72,NORMAL` |
| One corrupted byte | ESP32 answers `NAK` |
| MIT-BIH 100 at 60 s / 233 at 120 s | `NORMAL` 74 BPM / `ECTOPIC_BEATS` 109 BPM |
| Wrong API key | HTTP 401 -> `ERR,2` -> OFFLINE |

Two more checks:
- **`send_test_record.py 221 --afib`:** returned `ECTOPIC_BEATS`, which is correct: that excerpt contains two ventricular beats.
- **Viewer** (Streamlit test harness): a stored ID showed `NORMAL: 72 BPM` and the per-beat CNN table. An unknown ID showed "No record with that ID."

### 4.4 CNN results

Training used 22 MIT-BIH patients (DS1); the test used 22 other patients the model never saw (DS2). The threshold was chosen by cross-validation on DS1, and DS2 was evaluated once. Source: `SOFTWARE/ml/results/training_report.md`.

| Class | Precision | Recall | F1 |
|---|---|---|---|
| N (normal) | 0.951 | 0.966 | 0.958 |
| V (ventricular ectopic) | 0.763 | 0.789 | 0.776 |
| S (supraventricular ectopic) | 0.127 | 0.043 | 0.065 |
| F (fusion) | 0.008 | 0.023 | 0.012 |

The `ECTOPIC_BEATS` decision was also scored per 3-second window, on 12,788 windows:
- found 73.4 % of the windows that contain a ventricular beat;
- flagged 0.7 % of the windows without one;
- was right 95.1 % of the times it fired.

### 4.5 MIT-BIH excerpt evaluation (plan 8.3)

| Group | Expected | Rules only | Rules + CNN |
|---|---|---|---|
| Normal sinus rhythm (100) | NORMAL | 19/20 | 19/20 |
| Atrial fibrillation (201, 203, 219, 221) | IRREGULAR | 15/20 | 12/20 IRREGULAR + 3 ECTOPIC_BEATS (excerpts that contain ventricular beats) |
| Premature ventricular beats (119, 200, 233) | ECTOPIC/IRREGULAR/POOR | 10 POOR_SIGNAL, 9 IRREGULAR | **16 ECTOPIC_BEATS** of 21 |
| Sinus bradycardia with pauses (232) | BRADYCARDIA/POOR | 5/20 | 5/20 |

Full list: `SOFTWARE/ml/results/physionet_eval.md`. The misses come from the 3-second window. In 5 AF excerpts the beats happened to be evenly spaced. Record 232 is slow because of long pauses, and a 3-second window falls either between pauses or inside one.

### 4.6 Images and documents

- All 30 hardware images were rendered to PNG and inspected, including the OLED screen mock-ups, which reuse the firmware's text positions and drawing rules.
- Every connection in the circuit diagram was traced against the plan's pin map A2.
- All relative links in the READMEs resolve (the 70 in the top-level README, including section anchors, were checked after its rewrite), and every image is referenced in `HARDWARE/README.md`.

## 5. Changes from the plan, and why

| Change | Reason |
|---|---|
| Uno serial port and I2C driven at register level, instead of the Arduino `Serial` and `Wire` libraries | Global RAM was 1,769 B (86 %), over the plan's 1,600 B limit; now 1,543 B |
| R-peak detector: slope test, T-wave rule, opposite-polarity beats; orientation by a vote of all beats | On MIT-BIH, tall T waves doubled the BPM. False detections fell from 5,112 to 861 on 14 records, and 19 % more ventricular beats were found. |
| CNN trained on MIT-BIH split by patient, not on the Kaggle dataset | Needs no account, and allows the patient-wise test that ECGo lacked |
| CNN classes N, S, V, F; `ECTOPIC_BEATS` when P(V) + P(F) >= 0.93 | Q has about 15 usable beats; S and F are unreliable on unseen patients (F1 0.065 and 0.012) |
| `ECTOPIC_BEATS` checked before `IRREGULAR` | A premature ventricular beat with a pause is also irregular; the CNN label is more specific. Both are code 1, so the LEDs and buzzer behave the same. |
| Firmware extras | 100 ms lead-off debounce; one zoom step per joystick push; on-screen reason for every OFFLINE result; Wi-Fi status not timed out during uploads; ESP32 drops bytes received during an upload, so a resent frame can't create a duplicate record |
| Server extras | `GET /api/health`; 64 KB request limit; database path fixed next to `app.py`; viewer shows the CNN's class for each beat |
| Extra tools | `simulate_device.py`, `evaluate_physionet.py`, `make_proteus_ecg.py`, `compare_beats.py`, bring-up sketches for each build step |

## 6. Known limitations and open risks

1. **No hardware run yet.** The riskiest parts are the Uno's register-level serial and I2C drivers, which make the RAM fit. The first real test is to upload `uno_ecg` after step H3 and check that the splash screen appears.
2. **CNN on real device data is unknown.** It was trained on clinical Holter recordings (lead MLII) converted to the device format, while the device uses chest placement. Check the first recordings with `ml/compare_beats.py`.
3. **No artifact class.** A motion spike shaped like a ventricular beat could be reported as `ECTOPIC_BEATS`.
4. **3-second recordings** can't reliably show atrial fibrillation or pause-type bradycardia. The README reports this as a finding (plan decision D8).
5. **Weak network security.** Plain HTTP with one shared API key is fine on a private hotspot for a lab demo, but not for real patient data.
6. **Little ESP32 flash headroom.** The bridge uses 83 % of flash on core 4.0.0, so large additions such as TLS or OTA may need a bigger partition scheme.

## 7. What the team needs to do next (required)

1. Copy `firmware/esp32_bridge/secrets.example.h` to `secrets.h`. Fill in a **2.4 GHz** hotspot name and password, the laptop's IPv4 address from `ipconfig`, and the API key.
2. Generate the API key (command in `SOFTWARE/README.md` section 4). Set `$env:ECG_API_KEY` in the Flask terminal.
3. Build the hardware in order, steps H1-H8 in `HARDWARE/README.md`, with the matching bring-up sketch for each step.
4. Run the hardware tests (HARDWARE README section 8) and the human recordings (plan 8.4).
5. **Before zipping the folder for submission,** leave out `SOFTWARE/server/.venv` (990 MB) and `SOFTWARE/ml/data` (376 MB). Never include `ecg.db` (health data).

## 8. Changes made on this PC

- **Arduino:** U8g2 2.36.19 and ArduinoJson 7.4.3 installed in `Documents\Arduino\libraries`, and the esp32 board package 4.0.0 in `%LOCALAPPDATA%\Arduino15`. The project needs all three.
- **`SOFTWARE/server/.venv`:** the Python environment, including PyTorch for training. Git ignores it.
- **`SOFTWARE/ml/data`:** the MIT-BIH download and the built datasets. Git ignores it; it is needed only to retrain or to run the evaluation offline.
- **Temporary files:** build folders, test databases and render profiles were deleted.

## 9. Optional recommendations

In rough order of value:

1. **Smoke-test `uno_ecg` early on the real board.**
   - If the OLED stays blank under `uno_ecg` but works with `h3_oled_hello`, suspect the I2C driver.
   - If `b34_link_test_uno` works but `uno_ecg` gets no ACK, suspect the serial driver.
   - Either way, report back before building further.
2. **Tune with your own recordings.** Save 10-20 per person, look at them in the viewer and with `compare_beats.py`, then adjust `MIN_BEAT_CORR` and `IRREGULAR_RATIO` in `classifier.py`.
3. **Add an artifact class to the CNN.** Use the MIT-BIH Noise Stress Test Database (`nstdb`), so that motion spikes come back `POOR_SIGNAL` instead of `ECTOPIC_BEATS`.
4. **Record longer.** Stream samples to the ESP32 while recording, for example in 1-second frames. That removes the Uno's 4-second RAM limit and allows the 30 seconds that guidelines use for atrial fibrillation.
5. **Show the battery level.** A voltage divider from the battery to A3 can show the level on the OLED and warn below 7 V. Read it only in RESULT, when sampling is stopped, like the joystick.
6. **Configure Wi-Fi on site.** A captive-portal library such as WiFiManager would set the hotspot and server address without recompiling, so a changed hotspot IP doesn't need a re-upload.
7. **Add continuous integration.** Run `pytest` and `arduino-cli compile` on every push. When scripting arduino-cli, redirect stdin from `NUL` (or `/dev/null`) and run it in the foreground; on this PC it stalled otherwise.
8. **Harden security if it ever leaves the lab:** HTTPS, one key per device, rate limiting, and deleting `ecg.db` after the project.
9. **Viva point:** an ESP32-only version (no Uno) would do the whole job. The plan keeps the Uno because the course labs are on the ATmega328P.
