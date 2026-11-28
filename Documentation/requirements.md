# Requirements: WAHHECG portable Wi-Fi ECG monitor

## Introduction

WAHHECG is the deliverable folder for the Embedded Systems Design Lab project "Portable Wi-Fi ECG Monitor with Arrhythmia Detection". The authoritative technical source is `ECG_Monitor_Implementation_Plan.md` in the workspace root (called "the plan" below). This spec turns the plan into a complete software implementation and a hardware build guide. The 1D CNN, a stretch goal in plan section 12.1, is in scope because the user asked for the whole CNN system.

## Glossary

- **Uno**: Arduino Uno R3 running `uno_ecg` (sampling, FSM, OLED, joystick, LEDs, buzzer).
- **Bridge**: ESP32 DevKit V1 running `esp32_bridge` (UART frame to HTTP).
- **Server**: Python programs on the laptop (Flask API, classifier, Streamlit viewer).
- **Frame**: the binary Uno-to-ESP32 message defined in plan B2.1.
- **Recording**: 750 samples, 8-bit, 250 Hz (3 s).
- **AAMI classes**: N (normal), S (supraventricular ectopic), V (ventricular ectopic), F (fusion), Q (unknown).

## Requirement 1: Folder structure

**User story:** As a student, I want one folder with separate software and hardware parts, so that each team member knows where to work.

1. THE deliverable SHALL be a folder `WAHHECG` in the workspace root containing the subfolders `SOFTWARE` and `HARDWARE`.
2. `SOFTWARE` SHALL contain all firmware, server, CNN and tool code plus a `README.md`.
3. `HARDWARE` SHALL contain the component list, component images, wiring images, the final circuit diagram image and a `README.md`.

## Requirement 2: Uno firmware

**User story:** As the firmware owner, I want the Uno sketch from plan B1, so that the device records, analyses and displays an ECG.

1. THE Uno SHALL sample A0 at exactly 250 Hz using Timer1 in CTC mode and register-level ADC access, with a 5-point moving average and 8-bit storage.
2. THE Uno SHALL implement the FSM IDLE, RECORDING, UPLOADING, RESULT with the transitions in plan B1.2.
3. WHEN the record button (INT0, D2) is pressed with electrodes attached in IDLE, THE Uno SHALL record 3 s. WHEN LO+ or LO- is high, THE Uno SHALL refuse or abort the recording and show a message.
4. AFTER a recording, THE Uno SHALL detect R peaks, compute BPM and R-R irregularity (plan B1.6) and send the Frame.
5. THE Uno SHALL retry the Frame up to 3 times on NAK or a missing ACK (1 s), and SHALL fall back to an OFFLINE result after ERR, 3 failures or 20 s without a result.
6. IN RESULT, THE Uno SHALL show ID, BPM and label, drive the green LED (normal), red LED and 3 beeps (abnormal) or neither (poor signal), and let the joystick scroll, zoom and reset the review view.
7. THE OLED SHALL use U8g2 in page mode. Global RAM use SHALL stay below 1,600 bytes.

## Requirement 3: UART protocol

1. THE link SHALL run at 38400 baud 8N1, using the frame layout and reply lines of plan B2.1 and B2.2.
2. THE Bridge SHALL reply ACK only after the checksum matches, and NAK on a bad header or checksum.

## Requirement 4: ESP32 bridge

1. THE Bridge SHALL read Frames on UART2 (GPIO16 RX2, GPIO17 TX2), POST them as one JSON body with an API key, and send `RES,<id>,<code>,<bpm>,<label>` or `ERR,<n>` back.
2. THE Bridge SHALL send `WIFI,<0/1>` every 5 s and SHALL keep working without Wi-Fi.
3. Wi-Fi credentials, server URL and API key SHALL live in a git-ignored `secrets.h`; a `secrets.example.h` template SHALL be provided.

## Requirement 5: Server API and storage

1. `POST /api/records` SHALL require the `X-API-Key` header (constant-time comparison) and SHALL validate `fs == 250`, 250 to 1000 samples, integer samples 0 to 255.
2. THE Server SHALL classify the recording, store it in SQLite with a random collision-checked 4-digit ID and return `{id, label, code, abnormal, bpm, details}` with status 201.
3. Invalid requests SHALL get 400, a wrong key 401, and no free ID 503.

## Requirement 6: Rule-based classifier

1. THE classifier SHALL return POOR_SIGNAL (code 2) for flat or clipped signals, fewer than 2 beats, or beats that differ in shape.
2. OTHERWISE it SHALL return IRREGULAR, BRADYCARDIA, TACHYCARDIA (code 1) or NORMAL (code 0) using the thresholds of plan B4.2.

## Requirement 7: CNN beat classifier

**User story:** As the server owner, I want a trained 1D CNN in the end-to-end path, so that ectopic beats can be reported instead of "re-record".

1. A dataset builder SHALL create beats from MIT-BIH (wfdb, lead MLII) converted to the device format (250 Hz, 8-bit), using the same preprocessing function the server uses, and SHALL split by patient (de Chazal DS1 for training, DS2 for testing, paced records excluded).
2. A training script SHALL train a small CPU-only 1D CNN with class weights, report per-class precision, recall and F1 on DS2, and export the weights to a file the server loads.
3. THE server SHALL run the CNN with NumPy only (no deep-learning library at runtime) and SHALL return `ECTOPIC_BEATS` (code 1) when beats are confidently S, V or F.
4. IF the model file is missing or fails to load, THEN THE classifier SHALL fall back to the rules alone.
5. A trained model file SHALL be shipped so the system works without retraining.

## Requirement 8: Viewer and test tools

1. A Streamlit viewer SHALL show a stored recording by sample ID, read-only, with a "not a medical device" notice.
2. `send_test_record.py` SHALL post a 3 s MIT-BIH excerpt in device format (plan 8.3).
3. An evaluation script SHALL produce the expected-vs-actual label table of plan 8.3.
4. A device simulator SHALL run the Uno and ESP32 protocol logic in Python against the server, so the chain can be tested without hardware.
5. Bring-up sketches SHALL exist for the hardware checks H3 to H6 and the link test of plan B3.4.

## Requirement 9: Documentation

1. `SOFTWARE/README.md` SHALL explain every file and folder, the end-to-end data flow, and how to set up, flash, run and test each part on Windows.
2. `HARDWARE/README.md` SHALL be the single source of truth for the hardware: components with an image of each, power design, pin map, electrode placement, build steps H1 to H8 with checks, the final circuit diagram image, and troubleshooting. Every image SHALL be stored in `HARDWARE` and referenced by relative path where it is used.
3. Both READMEs SHALL include the safety rules of plan section 10 where relevant.
