# Design: WAHHECG portable Wi-Fi ECG monitor

The plan (`ECG_Monitor_Implementation_Plan.md`) fixes the hardware, the UART frame, the HTTP API, the rule thresholds and the RAM budget. This design records how the files are split and the decisions the plan leaves open, mainly the CNN. It describes the system as built.

## Folder layout

```
WAHHECG/
├─ README.md                     short pointer to the two parts
├─ SOFTWARE/
│  ├─ README.md, .gitignore
│  ├─ firmware/uno_ecg/          Uno: Timer1 sampling, FSM, OLED, joystick, UART
│  ├─ firmware/esp32_bridge/     ESP32: UART2 frame parser, Wi-Fi, HTTP POST; secrets.example.h
│  ├─ firmware/bringup/          one sketch per hardware check (H3-H6, B3.4, 8.1)
│  ├─ server/                    Flask API, classifier, NumPy CNN, viewer, tools, tests
│  └─ ml/                        dataset builder, training, beat comparison, results
└─ HARDWARE/
   ├─ README.md                  single source of truth for the build
   ├─ images/components/         one SVG + PNG per component (20)
   ├─ images/wiring/             power, 5 subsystem wiring images, electrode placement
   ├─ images/circuit_diagram.*   final full circuit
   ├─ images/block_diagram.*     system overview
   └─ tools/                     image generator (pin positions shared by all drawings)
```

## Firmware

- `uno_ecg.ino` follows plan B1. Changes: lead-off must last 100 ms before it counts; zoom is edge-triggered; RES lines are parsed with `strtoul`; the OFFLINE screen names the reason. The Arduino `Serial` object and the Wire library were replaced by register-level USART (RX interrupt into a 48-byte ring) and TWI drivers (a U8g2 byte callback): this took global RAM from 1,769 bytes (86 %) to 1,543 bytes (75 %), under the plan's 1,600-byte limit.
- `esp32_bridge.ino` follows plan B3.3. `secrets.h` is checked with `__has_include`; labels in `RES` lines are limited to 15 characters of `A-Z`, `0-9`, `_`; bytes received during an upload are dropped so a resent frame can't create a duplicate record.

## Shared signal processing (`ecg_signal.py`)

`prepare()` is used by the classifier, the CNN and the training-set builder:

1. `x - mean`, Butterworth band-pass 0.5-40 Hz (order 2, `filtfilt`).
2. Orientation by a vote of the beats' largest deflections (the plan's single-maximum rule as the tie-break).
3. R peaks: `find_peaks` above half the 99th percentile, 250 ms apart; then a QRS slope test and the Pan-Tompkins T-wave rule (tall T waves doubled the BPM on MIT-BIH records 111, 113, 117 and 232); then complexes of opposite polarity that are as tall and nearly as steep (ventricular beats).
4. Beats: 64 samples before to 128 after each R peak, divided by the median absolute R height; channel 2 is the beat minus the recording's median beat.
5. Features per beat: previous and next R-R relative to the mean, two presence flags, mean R-R, correlation with the median beat.

Training uses 3-second device-format windows cut from MIT-BIH and passed through the same code.

## CNN

- Classes N, S, V, F (Q dropped: about 15 non-paced Q beats in MIT-BIH).
- Device-format conversion of MIT-BIH: MLII lead, 360 -> 250 Hz, causal 0.5-40 Hz band-pass, 5-point moving average, 56 counts per mV around 84, clip 0-168. DS1 windows get random gain, offset, polarity, noise and baseline wander.
- Labels: nearest MIT-BIH beat annotation within 150 ms; unmatched detections and Q beats skipped.
- Network: Conv1d 2->16 (k7) -> pool -> 16->32 (k5) -> pool -> 32->64 (k5) -> global mean + max + 6 features -> Dense 32 -> Dense 4. 17,588 weights, trained with square-root inverse-frequency class weights, Adam, cosine schedule, 12 epochs.
- Ectopic decision: P(V) + P(F) >= threshold. The threshold (0.93) is the smallest value with at most 2 % false alarms on 4-fold patient-wise cross-validation over DS1. S and F alone are not used: on unseen patients their F1 is below 0.1.
- Test on DS2 once: V F1 0.776; window level 73.4 % sensitivity, 0.7 % false alarms, 95.1 % PPV.
- Export: weights and metadata in `server/models/ecg_cnn.npz`; the export checks NumPy against PyTorch (max difference about 1e-6).

## Classifier decision order

1. Flat or clipped -> `POOR_SIGNAL`. 2. Fewer than 2 peaks -> `POOR_SIGNAL`. 3. CNN per beat. 4. Beat shapes differ: ectopic beats explain it and the rest look alike -> `ECTOPIC_BEATS`, else `POOR_SIGNAL`. 5. Any ectopic beat -> `ECTOPIC_BEATS`. 6. Irregularity > 0.20 -> `IRREGULAR`. 7. BRADYCARDIA / TACHYCARDIA / NORMAL.

`ECTOPIC_BEATS` comes before `IRREGULAR` because a premature ventricular beat with a pause is also irregular, and the CNN label is more specific. Any CNN error falls back to the rules.

## Hardware images

`HARDWARE/tools/make_images.py` draws every image from code (`parts.py` holds one drawing per module and returns its pin coordinates), so the wiring images and the circuit diagram use the same pin positions. PNGs are rendered with headless Edge using a private temporary profile.

## Verification done

- All sketches compiled with arduino-cli (AVR core 1.8.8, esp32 core 4.0.0, U8g2 2.36.19, ArduinoJson 7.4.3).
- 60 pytest tests pass (classifier, API, protocol, CNN, end-to-end labels with the shipped model).
- `simulate_device.py` scenarios and the Streamlit viewer were run against a live server.
- `evaluate_physionet.py` results are in `SOFTWARE/ml/results/physionet_eval.md`.
- Every image was rendered to PNG and inspected.
