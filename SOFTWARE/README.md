# WAHHECG software

Everything that runs the portable Wi-Fi ECG monitor: the Arduino Uno firmware, the ESP32 Wi-Fi bridge, the Python server with its rule-based classifier and 1D CNN, the web viewer, the CNN training pipeline, and the test tools. The hardware build is in [`../HARDWARE/README.md`](../HARDWARE/README.md).

> **Not a medical device.** This is a student project. Its results must not be used to diagnose or treat anyone. Battery power only, and no USB connection to a laptop on its charger while electrodes are on a person.

## Contents

1. [How one recording travels through the system](#1-how-one-recording-travels-through-the-system)
2. [What each file does](#2-what-each-file-does)
3. [Firmware: Uno and ESP32](#3-firmware-uno-and-esp32)
4. [Server: set up and run](#4-server-set-up-and-run)
   - [Deployed server on AWS EC2](#deployed-server-on-aws-ec2) (where the project runs now)
   - [Next steps](#next-steps)
5. [Using the device](#5-using-the-device)
6. [Interfaces: UART frame, reply lines, HTTP API, labels](#6-interfaces)
7. [Classifier and CNN](#7-classifier-and-cnn)
8. [Testing](#8-testing)
9. [Demo script](#9-demo-script)
10. [Troubleshooting](#10-troubleshooting)
11. [Safety and privacy](#11-safety-and-privacy)

---

## 1. How one recording travels through the system

![System overview](../HARDWARE/images/block_diagram.png)

1. **Record.** The user presses the record button. Its INT0 interrupt sets a flag and the Uno's state machine goes from IDLE to RECORDING.
2. **Sample.** The Timer1 interrupt reads A0 exactly every 4 ms (250 Hz), averages 5 readings (zero gain at 50 Hz mains hum) and stores 750 8-bit samples (3 s).
3. **Analyse on the Uno.** The Uno finds the R peaks and computes BPM and R-R irregularity, so it has its own result if the server can't be reached.
4. **UART frame.** The Uno sends one 759-byte binary frame to the ESP32 at 38400 baud (about 0.2 s). The ESP32 checks the XOR checksum and answers `ACK` (or `NAK`, and the Uno resends, up to 3 times).
5. **HTTP.** The ESP32 posts the samples as one JSON document to the Flask API (`POST /api/records`, with an API key). The API runs on an AWS EC2 instance with a fixed Elastic IP, so the ESP32 only needs a hotspot with internet access ([deployment](#deployed-server-on-aws-ec2)). For local testing it can also run on a laptop.
6. **Classify.** The server checks signal quality, band-pass filters the signal, finds the R peaks, runs the **1D CNN on every beat**, applies the rhythm rules, stores the record in SQLite under a random 4-digit sample ID and replies `{id, label, code, bpm, ...}`.
7. **Result on the device.** The ESP32 sends `RES,<id>,<code>,<bpm>,<label>` to the Uno. The OLED shows the ID, BPM and label; the green LED means normal, the red LED and 3 beeps mean abnormal, no LED and "Re-record" mean poor signal. The joystick scrolls and zooms the recording.
8. **View later.** Anyone with the sample ID opens the web viewer at `http://<server>:5000/` on a laptop or phone and sees the waveform on ECG paper, the result, the R-R intervals and the CNN's class for each beat.

Without Wi-Fi or server, step 7 uses the Uno's own result from step 3 and the screen says `OFFLINE` with the reason.

## 2. What each file does

```
SOFTWARE/
├─ README.md                      this file
├─ .gitignore                     keeps secrets.h, ecg.db, .venv/ and ml/data/ out of git
├─ firmware/
│  ├─ uno_ecg/uno_ecg.ino         Arduino Uno firmware (the device)
│  ├─ esp32_bridge/
│  │  ├─ esp32_bridge.ino         ESP32 firmware: UART frame <-> Wi-Fi HTTP
│  │  └─ secrets.example.h        template; copy to secrets.h (git-ignored) and fill in
│  └─ bringup/                    one small sketch per hardware build step
├─ server/
│  ├─ requirements.txt            Python packages for the server, tools and tests
│  ├─ app.py                      Flask API and web viewer: POST /api/records, GET /api/records/<id>, GET /api/health, GET /
│  ├─ static/                     the web viewer (index.html, app.js, app.css, theme.js, favicon.svg), no build step
│  ├─ classifier.py               decision rules + CNN -> label and code
│  ├─ ecg_signal.py               signal processing shared by the classifier and the CNN training
│  ├─ cnn_model.py                the CNN in plain NumPy (no deep-learning library needed)
│  ├─ models/ecg_cnn.npz          trained CNN weights + metadata (75 KB)
│  ├─ viewer.py                   older Streamlit viewer (optional; the web viewer in static/ replaces it)
│  ├─ device_format.py            converts ECG in mV to the device format (AD8232 + Uno ADC model)
│  ├─ physionet.py                reads MIT-BIH records (local copy or PhysioNet)
│  ├─ synthetic_ecg.py            synthetic ECG signals for tests, the simulator and Proteus
│  ├─ device_model.py             Python copy of the Uno and ESP32 logic (frame, parser, R peaks)
│  ├─ simulate_device.py          runs a recording through the copied device logic and the real server
│  ├─ send_test_record.py         posts a 3 s MIT-BIH excerpt to the server (plan 8.3)
│  ├─ evaluate_physionet.py       expected vs. actual labels on MIT-BIH excerpts (plan 8.3)
│  ├─ make_proteus_ecg.py         ECG waveform file for the Proteus FILE generator (plan A5)
│  └─ tests/                      pytest suite (66 tests)
└─ ml/
   ├─ requirements.txt            extra packages for training (torch CPU, matplotlib)
   ├─ build_dataset.py            MIT-BIH -> device-format beats, patient-wise DS1/DS2 split
   ├─ train_cnn.py                trains the CNN, cross-validates, tests on DS2, exports to server/models
   ├─ compare_beats.py            plots device beats next to training beats (plan 12.1 step 4)
   ├─ results/                    training_report.md, metrics.json, physionet_eval.md, beat_comparison.png
   └─ data/                       (created, git-ignored) MIT-BIH download and built datasets
```

### Firmware

| File | Runs on | What it does |
|---|---|---|
| `firmware/uno_ecg/uno_ecg.ino` | Arduino Uno | Timer1 CTC interrupt at 250 Hz with register-level ADC on A0 and a 5-point moving average; finite state machine IDLE -> RECORDING -> UPLOADING -> RESULT; R-peak detection, BPM and irregularity; U8g2 page-mode OLED (live view, progress bar, result, zoomable review with R-peak ticks); joystick calibration and review; LEDs and non-blocking buzzer; binary frame to the ESP32 with retries and OFFLINE fallback. The USART and the I2C bus are driven at register level, which keeps global RAM at 1,543 bytes (75 %). |
| `firmware/esp32_bridge/esp32_bridge.ino` | ESP32 | Frame parser on UART2 (GPIO16 RX2, GPIO17 TX2) with a 500 ms stall reset; `ACK`/`NAK`; JSON POST with `HTTPClient` and ArduinoJson; `RES`/`ERR` line back to the Uno; `WIFI,0/1` every 5 s and on change; works without Wi-Fi (answers `ERR,1`). Debug log on its own USB serial at 115200 baud. |
| `firmware/esp32_bridge/secrets.example.h` | | Template for `secrets.h`: Wi-Fi name and password, server URL, API key, device ID. |

### Bring-up sketches (`firmware/bringup/`)

Each one tests one build step from [HARDWARE/README.md](../HARDWARE/README.md#6-build-steps-h1-to-h8).

| Sketch | Board | Step | Pass condition |
|---|---|---|---|
| `h3_i2c_scanner` | Uno | H3 | Serial Monitor (115200) shows the OLED at 0x3C or 0x3D |
| `h3_oled_hello` | Uno | H3 | OLED shows text, a frame and a counter |
| `h4_ad8232_plotter` | Uno | H4 | Serial Plotter (115200) shows a heartbeat; LO+/LO- jump when an electrode is removed |
| `h5_inputs_outputs` | Uno | H5 | LEDs and buzzer at start-up; one line per button press; joystick 0-1023, about 512 at rest |
| `h6_uart_ping_uno` + `h6_uart_ping_esp32` | Uno + ESP32 | H6 | The Uno's OLED counts PONG replies from the ESP32 |
| `b34_link_test_uno` | Uno | B3.4 | With `esp32_bridge` and the server running: `ACK`, then `RES,<id>,2,0,POOR_SIGNAL` (a sine wave has no beats) |
| `t81_sample_rate` | Uno | 8.1 | About 2,500 Timer1 interrupts per 10 s; 125 Hz on D9 |

### Server and tools (`server/`)

| File | What it does |
|---|---|
| `app.py` | Flask API. Checks the `X-API-Key` header with a constant-time comparison, validates the body (fs 250, 250-1000 integer samples 0-255, integer device BPM and irregularity, at most 64 KB), classifies, stores the record in SQLite under a random collision-checked ID 1000-9999 and returns 201. 400 for an invalid body, 401 for a wrong key, 503 when no ID is free. `GET /api/health` reports whether the CNN loaded. |
| `classifier.py` | The decision order in [section 7](#7-classifier-and-cnn). Thresholds are constants at the top (`BRADY_BPM`, `TACHY_BPM`, `IRREGULAR_RATIO`, `MIN_BEAT_CORR`, ...). `classify(samples, use_cnn=False)` gives the plain rules of plan B4.3. |
| `ecg_signal.py` | Band-pass filter, orientation, R-peak detection, beat windows and beat features. The training-set builder calls the same functions, so the CNN is trained on exactly what the server feeds it. |
| `cnn_model.py` | The CNN's forward pass in NumPy and the loader for `models/ecg_cnn.npz`. If the file is missing or invalid, the server logs a warning and uses the rules only. |
| `static/` | The web viewer, served by Flask at `/` on port 5000. Plain HTML, CSS and JavaScript with no libraries or CDN, so it also works on a hotspot without internet. Looks up a sample ID (also as a link, `/?id=4821`), shows the result, the stats, the waveform on ECG paper (filtered or raw, in mV, with R peaks coloured by CNN class; drag to scroll, Ctrl + wheel or pinch to zoom, overview strip, keyboard arrows and +/-), the beat table (click a beat to zoom to it), R-R intervals, CSV/JSON download and print. Light and dark theme. |
| `viewer.py` | Older Streamlit page, kept as an optional fallback. Not needed for the web viewer. |
| `device_format.py` | The analog chain in software: 250 Hz, AD8232 0.5-40 Hz filter, 56 counts per mV around 84, Uno moving average, clipping at 168 (3.3 V). |
| `physionet.py` | Reads lead MLII and the annotations of MIT-BIH records (from `ml/data/mitdb` once downloaded, otherwise streamed from PhysioNet), finds rhythm episodes, cuts device-format excerpts. |
| `synthetic_ecg.py` | P-QRS-T beats as sums of Gaussians; options for rate, R-R list, inversion, baseline wander, noise and premature ventricular beats. |
| `device_model.py` | Python copies of `findRPeaks()`/`analyseRecording()`, `sendFrame()`, the ESP32 `pollFrame()` state machine, the JSON body, the reply line and the Uno's `parseResult()`. Used by the simulator and the tests. |
| `simulate_device.py` | Runs a synthetic or MIT-BIH recording through the copied Uno and ESP32 logic and the real server, printing every step. Tests the server, the API key and the protocol without hardware. |
| `send_test_record.py` | Plan 8.3: posts a 3-second MIT-BIH excerpt. `--afib` starts inside an atrial fibrillation episode; `--rhythms` lists a record's rhythm annotations. |
| `evaluate_physionet.py` | Plan 8.3: about 20 excerpts per rhythm group, rules only and rules + CNN, as a Markdown table. |
| `make_proteus_ecg.py` | Plan A5: a `time voltage` file at 1 kHz shaped like the AD8232 output, for the Proteus FILE generator. |
| `tests/` | `conftest.py` (puts `server/` on the import path), `test_classifier.py` (plan B4.3 cases, CNN decision paths with a stub model), `test_api.py` (plan B4.4 cases and the full frame -> API -> reply chain), `test_device_model.py` (frame, checksum, parser, reply lines, Uno BPM vs. server BPM), `test_cnn.py` (model loading, NumPy vs. PyTorch, end-to-end labels with the shipped model). |

### CNN training (`ml/`)

| File | What it does |
|---|---|
| `build_dataset.py` | Extracts MIT-BIH (from `ml/data/mitdb.zip` if present, otherwise downloads about 100 MB), converts every record to the device format, cuts 3-second windows, runs the server's own `ecg_signal` code on each window and labels every detected beat with the nearest MIT-BIH annotation (AAMI classes N, S, V, F). DS1 windows get random gain, offset, polarity, noise and baseline wander. Writes `ml/data/beats_ds1.npz` (training) and `beats_ds2.npz` (test). |
| `train_cnn.py` | 4-fold patient-wise cross-validation on DS1 to choose the ectopic threshold, final training on DS1, one evaluation on DS2, export to `server/models/ecg_cnn.npz` with a check that NumPy and PyTorch agree, and the reports in `ml/results/`. |
| `compare_beats.py` | Plots the beats of a stored recording (`--id 4821`) or a synthetic one (`--synthetic`) next to the training beats. Use it on your first real recordings. |

## 3. Firmware: Uno and ESP32

Tested with Arduino IDE 2.x (arduino-cli 1.5.1), Arduino AVR Boards 1.8.8, esp32 by Espressif Systems 4.0.0, U8g2 2.36.19 and ArduinoJson 7.4.3. Both main sketches and all bring-up sketches compile without errors.

### Install once

1. Install the Arduino IDE 2.x.
2. **Library Manager:** install **U8g2** (by olikraus) and **ArduinoJson** (by Benoit Blanchon, version 7).
3. **Boards Manager:** install **esp32 by Espressif Systems**. If it isn't listed, add `https://espressif.github.io/arduino-esp32/package_esp32_index.json` under File -> Preferences -> Additional boards manager URLs.
4. If Windows doesn't detect a board, install the CH340 (clone Uno) or CP210x (ESP32) USB driver.

### Uno: `uno_ecg`

1. Open `firmware/uno_ecg/uno_ecg.ino`. Board: **Arduino Uno**.
2. **Unplug the wire on D0** (it comes from the ESP32 and blocks the upload), upload, plug it back in.
3. The compiler should report about 16,200 bytes of flash (50 %) and **1,543 bytes of global RAM (75 %)**. Keep RAM under about 1,600 bytes if you change the sketch.

Settings at the top of the sketch:

| Setting | Default | When to change it |
|---|---|---|
| `OLED_I2C_ADDR` | `0x3C` | Your scanner found 0x3D |
| `BUZZER_ACTIVE_LOW` | `false` | Your buzzer module sounds when its input is LOW |
| `JOY_INVERT_X`, `JOY_INVERT_Y` | `false` | Scroll or zoom goes the wrong way |
| `SAMPLE_RATE_TEST_PIN` | `0` | Set to 1 to toggle D9 in the sampling ISR (oscilloscope check, plan 8.1) |
| `RECORD_SECONDS` | `3` | 4 is the most the RAM allows (about 1,790 bytes of RAM); the server accepts 250-1000 samples |
| `IRREGULAR_PCT`, `BRADY_BPM`, `TACHY_BPM` | 20, 50, 100 | The OFFLINE rules; keep them equal to the server's |

### ESP32: `esp32_bridge`

1. Copy `firmware/esp32_bridge/secrets.example.h` to `secrets.h` in the same folder and fill it in:
   - `WIFI_SSID`, `WIFI_PASS`: a **2.4 GHz** hotspot (the ESP32 has no 5 GHz radio).
   - `SERVER_URL`: `http://<laptop IPv4>:5000/api/records` (see [the network checklist](#network-checklist)).
   - `API_KEY`: the same value as `ECG_API_KEY` on the server.
2. Open `esp32_bridge.ino`. Board: **ESP32 Dev Module**. Upload. If it stalls at `Connecting...`, hold the **BOOT** button until writing starts.
3. Open the Serial Monitor at **115200** baud: every 5 s it prints `WiFi up, IP ...`, and every upload prints `POST -> 201 ...`.

Without `secrets.h` the sketch stops compiling with a message telling you to create it. `secrets.h` is git-ignored: never commit it.

## 4. Server: set up and run

Tested on Windows with Python 3.14 (3.11 or newer is fine), Flask 3.1, NumPy 2.5, SciPy 1.18, pandas 3.1, Streamlit 1.67, wfdb 5.5 and pytest 9.2.

### Install once (PowerShell)

```powershell
cd WAHHECG\SOFTWARE\server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Create the API key once; put the same value in the ESP32's secrets.h
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"
```

Calling `.venv\Scripts\python.exe` directly means you don't have to activate the environment or change PowerShell's execution policy.

### Run (two terminals, both in `SOFTWARE\server`)

Terminal 1, the API:

```powershell
$env:ECG_API_KEY = "<the key you generated>"
.\.venv\Scripts\python.exe -m flask --app app run --host 0.0.0.0 --port 5000
```

The log shows `CNN loaded: ecg_cnn (...)`, then one line per record (`record 4821 from ecg-01: NORMAL, 72.0 BPM (device 72 BPM)`). Records go to `server/ecg.db` (set `ECG_DB` to use another file).

The same process serves the web viewer: open `http://127.0.0.1:5000/` on the laptop, or `http://<laptop or server IP>:5000/` on a phone. No second terminal is needed.

`GET /api/records/<id>` returns one stored recording as JSON (samples, R-peak indices, the filtered trace in mV, the classifier details) and needs no API key, the same rule as the old viewer: anyone who knows a sample ID can open it.

### Network checklist (server on a laptop)

This applies only when the server runs on a laptop for local testing. With the EC2 server, see [Deployed server on AWS EC2](#deployed-server-on-aws-ec2).

1. Turn on a phone hotspot set to **2.4 GHz** (iPhone: **Maximize Compatibility**) and connect the laptop to it. University Wi-Fi usually blocks devices from reaching each other.
2. Run `ipconfig` and note the laptop's **IPv4 Address** under the Wi-Fi adapter. Put it in `SERVER_URL` in `secrets.h` and re-upload the ESP32 sketch. Hotspot IPs can change: check before every demo.
3. Flask must run with `--host 0.0.0.0`; the default 127.0.0.1 only accepts connections from the laptop itself.
4. When Windows Firewall asks about Python, allow **Private networks**. If the hotspot shows as a Public network, change it under Settings -> Network & internet -> Wi-Fi -> (hotspot) -> Network profile type -> Private.
5. From a phone on the hotspot, open `http://<laptop IP>:5000/api/health`. `{"cnn":true,"status":"ok"}` means the network path and the server both work.
6. Quick test from the laptop, without any hardware (a flat line, so the label is `POOR_SIGNAL`):

```powershell
$body = @{ device_id = "pc-test"; fs = 250; samples = @(84) * 750 } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/records -ContentType "application/json" -Headers @{ "X-API-Key" = $env:ECG_API_KEY } -Body $body
```

### Test the whole chain without hardware

With the API running and `$env:ECG_API_KEY` set in the same terminal:

```powershell
.\.venv\Scripts\python.exe simulate_device.py                 # normal 72 BPM
.\.venv\Scripts\python.exe simulate_device.py --pvc           # one premature ventricular beat
.\.venv\Scripts\python.exe simulate_device.py --record 233 --start 120
```

Output from this machine:

```
1. Uno records 750 samples at 250 Hz (synthetic, beat 3 is a premature ventricular beat)
2. Uno analysis: 4 R peaks, 72 BPM, irregularity 68 %
3. Uno sends a 759-byte frame (0.20 s at 38400 baud)
4. ESP32 checks the frame and answers ACK
5. ESP32 POST http://127.0.0.1:5000/api/records -> HTTP 201
6. ESP32 -> Uno: RES,8228,1,72,ECTOPIC_BEATS
7. Uno shows ID 8228, 72 BPM, ECTOPIC_BEATS (red LED + 3 beeps)
   CNN beats: 0.31s N 0.94, 1.14s N 0.94, 1.68s V 0.99, 2.80s N 0.96
```

Other options: `--bpm 120`, `--bpm 42`, `--irregular`, `--invert`, `--noise 0.05`, `--corrupt` (bad checksum, the ESP32 answers NAK), `--key wrong` (401, the Uno would show OFFLINE).

### Deployed server on AWS EC2

The server runs on an AWS EC2 instance, so no laptop has to stay on. One Flask process serves the API and the web viewer on port 5000. The names below are the ones used during setup; if yours differ, use your own.

| Item | Value |
|---|---|
| Instance | `wahhecg-server`, Ubuntu Server 24.04 LTS, `t3.micro` (1 GB RAM + 2 GB swap), 10 GiB gp3 disk |
| Address | An **Elastic IP**, called `<EIP>` below. It stays the same across stop and start, so the ESP32 is flashed once. The real address is in `secrets.h`, which is git-ignored, and in the EC2 console. |
| Security group | `wahhecg-sg`: inbound TCP 22 (SSH, for EC2 Instance Connect) and TCP 5000 (API and viewer) |
| Code | `/home/ubuntu/ECG-WAHH`, a clone of this GitHub repo |
| Python environment | `/home/ubuntu/ECG-WAHH/SOFTWARE/server/.venv` |
| API key | `/etc/wahhecg.env` (`ECG_API_KEY=...`, readable only by root). The same value is `API_KEY` in `secrets.h`. |
| Service | `wahhecg-api` (systemd). It starts on boot and restarts if it crashes. |
| Recordings | `/home/ubuntu/ECG-WAHH/SOFTWARE/server/ecg.db` on the instance's disk |

URLs:

| What | URL |
|---|---|
| ESP32 upload (`SERVER_URL` in `secrets.h`) | `http://<EIP>:5000/api/records` |
| Web viewer | `http://<EIP>:5000/` (a recording directly: `http://<EIP>:5000/?id=4821`) |
| Health check | `http://<EIP>:5000/api/health`, which should return `{"cnn":true,"status":"ok"}` |

The port comes straight after the IP: `http://<EIP>:5000/...`. With a slash before the colon (`http://<EIP>/:5000/...`) the request goes to port 80 and fails with "Unable to connect".

#### Everyday operations

All commands run on the instance: EC2 console -> Instances -> `wahhecg-server` -> **Connect** -> **EC2 Instance Connect** -> **Connect**.

| Task | How |
|---|---|
| Start the server | EC2 console: **Instance state -> Start**, then wait about a minute. The Elastic IP and the service come back on their own. |
| Stop the server (saves compute cost) | **Instance state -> Stop**. **Never Terminate**: that deletes the disk and every recording. While it is stopped the device shows `OFFLINE` results and nothing is stored. |
| Is it running? | `systemctl status wahhecg-api --no-pager` and `curl http://127.0.0.1:5000/api/health` |
| Live log (one line per record) | `journalctl -u wahhecg-api -f` (Ctrl+C to leave) |
| Deploy new code | Push from the laptop, then on the instance: `cd ~/ECG-WAHH && git pull && sudo systemctl restart wahhecg-api` |
| New Python packages | After a `requirements.txt` change: `cd ~/ECG-WAHH/SOFTWARE/server && .venv/bin/pip install -r requirements.txt && sudo systemctl restart wahhecg-api` |
| Show the API key | `sudo cat /etc/wahhecg.env` |
| Change the API key | `KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))"); echo "ECG_API_KEY=$KEY" \| sudo tee /etc/wahhecg.env; sudo systemctl restart wahhecg-api; echo $KEY`, then put it in `secrets.h` and re-upload `esp32_bridge.ino` |
| Back up the recordings | From the laptop, with the key pair downloaded at launch: `scp -i wahhecg.pem ubuntu@<EIP>:~/ECG-WAHH/SOFTWARE/server/ecg.db .\server\ecg.db`. Keep the copy out of git. |

What needs an ESP32 re-flash: a new API key, a new Wi-Fi name or password, or a new address (only if the Elastic IP is released). Server code changes, restarts and stop/start don't.

#### Using the laptop tools against EC2

`simulate_device.py` and `send_test_record.py` post to `ECG_URL`, which defaults to the local server. Point them at EC2 from `SOFTWARE\server` on the laptop:

```powershell
$env:ECG_URL = "http://<EIP>:5000/api/records"
$env:ECG_API_KEY = "<the key from /etc/wahhecg.env>"
.\.venv\Scripts\python.exe simulate_device.py --pvc
.\.venv\Scripts\python.exe send_test_record.py 221 --afib
```

Quick test without Python:

```powershell
$body = @{ device_id = "pc-test"; fs = 250; samples = @(84) * 750 } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri http://<EIP>:5000/api/records -ContentType "application/json" -Headers @{ "X-API-Key" = $env:ECG_API_KEY } -Body $body
```

`compare_beats.py` reads a database file, so back up `ecg.db` first (table above), then run `server\.venv\Scripts\python.exe ml\compare_beats.py --id 4821` from `SOFTWARE`.

#### Cost and shutting down

| Item | Price | Charged |
|---|---|---|
| t3.micro | about $0.01 per hour | only while running |
| Elastic IP | about $0.005 per hour (about $3.60 a month) | the whole time it is allocated, even while the instance is stopped |
| 10 GiB gp3 disk | about $0.80 a month | until the instance is terminated |

Set a budget alert under **Billing -> Budgets** so a forgotten instance doesn't use up the credits. After the project: back up or delete `ecg.db`, **Terminate** the instance, then **Release** the Elastic IP (Network & Security -> Elastic IPs -> Actions -> Release). Releasing is what stops the IP charge, and the address can't be recovered afterwards.

### Next steps

The server and the viewer are deployed. What's left, in order:

1. **Flash both boards with the final firmware.** `uno_ecg.ino` goes on the Uno (D0 wire unplugged during the upload). `esp32_bridge.ino` goes on the ESP32, with `secrets.h` holding the hotspot, `SERVER_URL "http://<EIP>:5000/api/records"` and the API key. Each board keeps its own sketch. The `firmware/bringup/` sketches are only for finding wiring faults, and after using one you upload the final sketch again.
2. **Check the link on the bench.** The ESP32 Serial Monitor (115200 baud) should print `WiFi up` every 5 s. On the Uno, IDLE should show `W:OK`. Optionally run `b34_link_test_uno` first: it should show `ACK` and then `RES,<id>,2,0,POOR_SIGNAL`.
3. **First end-to-end recording.** Record on a team member (laptop off its charger). The ESP32 log shows `POST -> 201`, the OLED shows an ID, and `http://<EIP>:5000/?id=<ID>` opens the same recording. Then run the hardware tests in [HARDWARE/README.md section 8](../HARDWARE/README.md#8-hardware-tests), including the no-Wi-Fi and server-down cases (stop the instance for the second one).
4. **Human recordings (plan 8.4).** Five recordings per team member at rest, compared with a 30-second pulse count, plus one deliberately bad recording each. See [Human recordings](#human-recordings-plan-84-needs-the-hardware).
5. **Check the real beats against the training data.** Back up `ecg.db` and run `compare_beats.py --id <ID>` on a few real recordings. If healthy recordings come out `IRREGULAR` or `POOR_SIGNAL`, tune `IRREGULAR_RATIO` or `MIN_BEAT_CORR` in `classifier.py`, push, and deploy with `git pull` + restart.
6. **Before the demo.** Start the instance a few minutes early and open `/api/health`. Check that the hotspot is 2.4 GHz with internet access. Measure the battery pack (above 7 V). Follow the [demo script](#9-demo-script).
7. **After the project.** Back up or delete the recordings, terminate the instance and release the Elastic IP.

## 5. Using the device

The device has no display: the OLED and the joystick are no longer used, and they can stay unplugged. The two LEDs and the buzzer show the state, and every recording appears on the web dashboard.

| State | LEDs and buzzer | What to do |
|---|---|---|
| Start-up | Both LEDs and one beep for 0.5 s | Wait |
| **IDLE**, ready | Green blink every 2 s (Wi-Fi up) or red blink every 2 s (Wi-Fi down) | Sit still, then press the record button |
| **IDLE**, electrode off | Red blinks once per second. Pressing the button gives 2 beeps and doesn't record. | Re-attach the electrodes |
| **RECORDING** | 1 beep, then green steady for 3 s. An electrode coming off aborts with 2 beeps. | Stay still and quiet |
| **UPLOADING** | Green and red alternate quickly | Wait (normally under 3 s) |
| **RESULT** | Normal: green steady, 1 beep. Abnormal (`IRREGULAR`, `BRADYCARDIA`, `TACHYCARDIA`, `ECTOPIC_BEATS`): red steady, 3 beeps. Poor signal: both blink, 2 beeps. | Look at the dashboard. The result clears after 15 s (`RESULT_HOLD_MS`) or on a button press. |

**Offline:** when the server can't be reached, the result colour **blinks once per second** instead of staying steady, and it comes from the Uno's own rules (irregularity above 20 %, BPM outside 50-100, poor signal if fewer than 2 beats). Offline recordings aren't stored.

Then open the dashboard at `http://<server>:5000/`. The newest recording opens by itself, and the list refreshes every 10 s. Records labelled **Simulated** come from the demo feeder below, not from the device. The **Device only** filter hides them.

### Demo feeder (simulated recordings)

`server/demo_feeder.py` posts a simulated recording every 5-7 minutes, but only when no real recording has arrived in that time. The recordings are synthetic ECGs (mostly normal, some slow, fast, irregular or with a premature ventricular beat) and go through the normal classifier. They are stored with `device_id = "simulated"` and the dashboard marks them **Simulated**, so they can't be mistaken for measurements. On EC2 it runs as the `wahhecg-demo` service:

```bash
sudo tee /etc/systemd/system/wahhecg-demo.service > /dev/null <<'EOF'
[Unit]
Description=WAHHECG demo feeder (simulated recordings)
After=wahhecg-api.service
[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/ECG-WAHH/SOFTWARE/server
EnvironmentFile=/etc/wahhecg.env
ExecStart=/home/ubuntu/ECG-WAHH/SOFTWARE/server/.venv/bin/python demo_feeder.py
Restart=always
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now wahhecg-demo
```

Log: `journalctl -u wahhecg-demo -f`. Stop it: `sudo systemctl disable --now wahhecg-demo`. One record now: `.venv/bin/python demo_feeder.py --once` (with `ECG_API_KEY` set). Other intervals: `--min 2 --max 3`.

## 6. Interfaces

### UART frame, Uno -> ESP32 (binary, 38400 baud 8N1)

| Offset | Bytes | Field | Value |
|---|---|---|---|
| 0 | 2 | sync | `0xAA 0x55` |
| 2 | 1 | type | `'E'` (0x45) |
| 3 | 2 | sample count N | big-endian, 750 |
| 5 | 1 | sample rate | 250 |
| 6 | 1 | Uno BPM | 0-255 (0 = no beats) |
| 7 | 1 | Uno irregularity | 0-255 % |
| 8 | N | samples | 8-bit, oldest first |
| 8+N | 1 | checksum | XOR of every byte from type to the last sample |

### Reply lines, ESP32 -> Uno (ASCII, ending in `\n`)

| Line | Meaning | Uno action |
|---|---|---|
| `ACK` | frame received, checksum correct | wait up to 20 s for `RES` or `ERR` |
| `NAK` | bad header or checksum | resend (at most 3 attempts) |
| `RES,<id>,<code>,<bpm>,<label>` | server result, e.g. `RES,4821,0,72,NORMAL` | show it |
| `ERR,<n>` | 1 no Wi-Fi, 2 HTTP error or timeout, 3 unreadable reply | OFFLINE result |
| `WIFI,<0/1>` | every 5 s and on change | Wi-Fi indicator in IDLE |

### HTTP API

`POST /api/records`, headers `Content-Type: application/json` and `X-API-Key: <key>`, body (the `samples` list holds all 750 values):

```
{"device_id": "ecg-01", "fs": 250, "bpm_device": 72, "irr_device": 4, "samples": [84, 85, 83, ...]}
```

201 reply:

```json
{"id": 4821, "label": "NORMAL", "code": 0, "abnormal": false, "bpm": 72.0,
 "details": {"rr_s": [0.832, 0.836, 0.832], "irregularity": 0.005,
             "cnn": {"model": "ecg_cnn (2026-11-27)", "threshold": 0.93, "ectopic_beats": 0,
                     "beats": [{"t": 0.308, "class": "N", "p": 0.995, "p_ectopic": 0.001}]}}}
```

Errors: 400 invalid body, 401 wrong or missing key, 503 no free sample ID. `GET /api/health` returns `{"status": "ok", "cnn": true}`.

### Labels and codes

| Label | Code | Device shows |
|---|---|---|
| `NORMAL` | 0 | green LED |
| `BRADYCARDIA` (below 50 BPM), `TACHYCARDIA` (above 100 BPM), `IRREGULAR` (R-R spread above 20 % of the mean), `ECTOPIC_BEATS` (CNN) | 1 | red LED + 3 beeps |
| `POOR_SIGNAL` | 2 | "Re-record", no LED |

Results are worded as "irregular rhythm" or "abnormal rate", not as named diagnoses: 3 seconds hold only 2-4 beats, and guidelines use at least 30 seconds of single-lead ECG to diagnose atrial fibrillation.

## 7. Classifier and CNN

### Decision order (`classifier.py`)

1. Flat (standard deviation below 2 counts) or more than 5 % of samples at the AD8232 limits -> `POOR_SIGNAL`.
2. Band-pass 0.5-40 Hz, flip the signal if most beats point down, find the R peaks. Fewer than 2 -> `POOR_SIGNAL`.
3. The CNN classifies every beat as N, S, V or F. A beat is **ectopic** when P(V) + P(F) is at least 0.93.
4. Beats differ in shape (correlation with the average beat below 0.7): if the CNN marks the odd beats as ectopic and the remaining beats look alike -> `ECTOPIC_BEATS`, otherwise `POOR_SIGNAL` (noise).
5. Any ectopic beat -> `ECTOPIC_BEATS`.
6. R-R spread above 20 % of the mean -> `IRREGULAR`.
7. Below 50 BPM -> `BRADYCARDIA`, above 100 BPM -> `TACHYCARDIA`, otherwise `NORMAL`.

Without the model file the server runs steps 1, 2, 4 (without the CNN rescue), 6 and 7: the rules of plan B4.3. The CNN is what removes the plan's known limit, where a premature ventricular beat could only give `POOR_SIGNAL` or `IRREGULAR`.

Two changes to the plan's peak detector were needed on real ECGs and are documented in `ecg_signal.py`: a slope test that rejects tall T waves (on MIT-BIH records 111, 113, 117 and 232 they doubled the BPM), and detection of ventricular beats that point the other way. Orientation is decided by a vote of all beats instead of the single largest deflection.

### The network

Input per beat: 192 samples (256 ms before to 512 ms after the R peak) in two channels (the beat divided by the recording's median R height, and the beat minus the recording's median beat) plus 6 features (previous and next R-R relative to the mean, two flags, mean R-R, correlation with the median beat).

```
conv1 2->16 (k7) ReLU maxpool2 -> conv2 16->32 (k5) ReLU maxpool2 -> conv3 32->64 (k5) ReLU
-> global mean + global max (128) + 6 features -> dense 134->32 ReLU -> dense 32->4 -> softmax (N, S, V, F)
```

17,588 weights, 75 KB. The server runs it in NumPy: no GPU, no PyTorch at runtime.

### Training data and split

- MIT-BIH Arrhythmia Database, lead MLII, converted to the device format (250 Hz, AD8232 filter, Uno moving average, 8-bit counts), cut into 3-second windows and passed through the server's own `ecg_signal` code. Training and inference therefore see the same filtering, peak detection and scaling, which is the lesson from ECGo in plan section 2.1.
- Patient-wise split of de Chazal et al. (2004): 22 DS1 records for training, 22 DS2 records for testing, paced records 102, 104, 107 and 217 left out. The threshold was chosen by 4-fold cross-validation over the DS1 patients; DS2 was used once, for the final numbers.

### Results on DS2 (22 patients the model never saw)

From [`ml/results/training_report.md`](ml/results/training_report.md):

| Class | Precision | Recall | F1 | Beats |
|---|---|---|---|---|
| N (normal) | 0.951 | 0.966 | 0.958 | 42,255 |
| S (supraventricular ectopic) | 0.127 | 0.043 | 0.065 | 1,781 |
| V (ventricular ectopic) | 0.763 | 0.789 | 0.776 | 2,683 |
| F (fusion) | 0.008 | 0.023 | 0.012 | 213 |

Per 3-second window, the `ECTOPIC_BEATS` decision found **73.4 %** of the windows that contain a V or F beat, flagged **0.7 %** of the windows without one, and was right **95.1 %** of the times it fired.

V beats are detected well enough to be useful; S and F beats are not, which matches published inter-patient results (S beats look like normal beats, and 3 s give too few neighbours to judge prematurity). That is why only P(V) + P(F) drives `ECTOPIC_BEATS`; premature S beats usually trigger `IRREGULAR`. These numbers come from clinical Holter recordings: expect lower accuracy on real AD8232 recordings (chest placement instead of lead MLII, more noise), and check your first recordings with `compare_beats.py`.

### Retrain the CNN (optional, about 15 minutes on a laptop CPU)

```powershell
cd WAHHECG\SOFTWARE
server\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt   # torch (CPU) + matplotlib, about 200 MB
server\.venv\Scripts\python.exe ml\build_dataset.py                     # downloads MIT-BIH (about 100 MB) the first time
server\.venv\Scripts\python.exe ml\train_cnn.py                         # writes server\models\ecg_cnn.npz and ml\results\
server\.venv\Scripts\python.exe ml\compare_beats.py --id 4821           # your recording vs. the training beats
```

Restart Flask after retraining so it loads the new model.

## 8. Testing

### Automated tests

```powershell
cd WAHHECG\SOFTWARE\server
.\.venv\Scripts\python.exe -m pytest tests -q
```

Result on this machine: **66 passed**. The suite covers the plan B4.3 classifier cases (normal 72 BPM upright, inverted, with baseline wander and with clipped R peaks; 120 and 42 BPM; uneven spacing; flat line, 1 s stuck at 3.3 V, random noise), the CNN decision paths, the plan B4.4 API cases (valid upload stored; missing, wrong and non-ASCII keys; out-of-range values, floats, booleans, non-JSON, wrong sample rate; no free IDs), the frame and checksum, the reply lines, Uno BPM within 3 of the server BPM (plan 8.4), and the shipped model end to end.

### MIT-BIH excerpts (plan 8.3)

```powershell
.\.venv\Scripts\python.exe evaluate_physionet.py --out ..\ml\results\physionet_eval.md
.\.venv\Scripts\python.exe send_test_record.py 221 --afib      # one excerpt through the running server
```

Result on this machine (full per-excerpt list in [`ml/results/physionet_eval.md`](ml/results/physionet_eval.md)):

| Group | Records | Expected (plan 8.3) | Excerpts | Rules only | Rules + CNN |
|---|---|---|---|---|---|
| Normal sinus rhythm | 100 | NORMAL | 20 | 19 NORMAL, 1 IRREGULAR | 19 NORMAL, 1 IRREGULAR |
| Atrial fibrillation | 201, 203, 219, 221 | IRREGULAR | 20 | 15 IRREGULAR, 5 NORMAL | 12 IRREGULAR, 5 NORMAL, 3 ECTOPIC_BEATS |
| Premature ventricular beats | 119, 200, 233 | ECTOPIC_BEATS, IRREGULAR or POOR_SIGNAL | 21 | 10 POOR_SIGNAL, 9 IRREGULAR, 2 BRADYCARDIA | **16 ECTOPIC_BEATS**, 3 POOR_SIGNAL, 1 IRREGULAR, 1 BRADYCARDIA |
| Sinus bradycardia with pauses | 232 | BRADYCARDIA or POOR_SIGNAL | 20 | 10 NORMAL, 5 IRREGULAR, 4 POOR_SIGNAL, 1 BRADYCARDIA | same |

Findings to report:

- The CNN turns most premature-ventricular-beat excerpts from "re-record" or "irregular" into the specific `ECTOPIC_BEATS`. The 3 AF excerpts it labels `ECTOPIC_BEATS` do contain annotated ventricular beats.
- 5 of 20 AF excerpts come out `NORMAL`: in 3 seconds the R-R intervals of atrial fibrillation can happen to be nearly even. This is the 3-second limit (decision D8), not a bug.
- Record 232 rarely gives `BRADYCARDIA`: its slow rate comes from pauses of several seconds, and a 3-second window either falls between pauses (normal local rate) or inside one (fewer than 2 beats). A longer recording would be needed.
- Records 119, 201 and 203 are CNN training records (DS1), so their CNN column is optimistic; 100, 200, 219, 221, 232 and 233 are test records.

### Human recordings (plan 8.4, needs the hardware)

Each team member records 5 times sitting still while someone counts the wrist pulse for 30 s and doubles it. Pass: device BPM within 5 of the pulse count, server label `NORMAL` at rest, device BPM within 3 of the server BPM. One deliberately bad recording per person (talking, moving an arm) should give `POOR_SIGNAL`, not an abnormal result. If healthy team members get `IRREGULAR` (breathing-related heart rate variation), raise `IRREGULAR_RATIO` slightly.

### Proteus

`make_proteus_ecg.py` writes the FILE generator input for simulating the Uno side; see [HARDWARE/README.md section 9](../HARDWARE/README.md#9-simulating-the-uno-side-in-proteus).

## 9. Demo script

1. Show the hardware and the battery-only power; explain why there is no mains connection.
2. Attach electrodes to a team member. Show the live waveform and `LEAD OK`; pull one electrode off to show `LEAD OFF`.
3. Record. Point out the states as the screen changes: IDLE, RECORDING, UPLOADING, RESULT.
4. Show the result: ID, BPM, label, green LED. Scroll and zoom with the joystick.
5. Open the web viewer on a phone and enter the ID; show the R peaks coloured by CNN class, tap the ventricular beat in the table to zoom to it.
6. Run `send_test_record.py 221 --afib` (atrial fibrillation) and `simulate_device.py --record 233 --start 120` (ventricular beats) to show abnormal results.
7. Turn off the hotspot and record again to show the OFFLINE fallback.

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Sketch upload to the Uno fails | The ESP32 drives D0 | Unplug the D0 wire during upload |
| `secrets.h not found` when compiling the bridge | Template not copied | Copy `secrets.example.h` to `secrets.h` and fill it in |
| ESP32 never connects | 5 GHz hotspot or wrong password | Set the hotspot to 2.4 GHz; check `secrets.h` |
| `ERR,2` / `Server error/timeout` while Flask runs | Wrong IP, Flask on 127.0.0.1, or the firewall | Re-check `ipconfig`; use `--host 0.0.0.0`; allow Python on private networks; open `/api/health` from a phone |
| Server log shows 401 | Different keys | Use the same value for `ECG_API_KEY` and `API_KEY` in `secrets.h` |
| Flask exits with `ECG_API_KEY is not set` | Key not set in this terminal | `$env:ECG_API_KEY = "..."` in the same PowerShell window |
| Log says `CNN not used` | `models/ecg_cnn.npz` missing or from another version | Restore it from git or retrain; the server still works with the rules |
| Every recording is `POOR_SIGNAL` | Noise, loose electrodes, or `MIN_BEAT_CORR` too strict | Look at the trace in the viewer; re-seat electrodes; tune with saved recordings |
| Healthy people get `IRREGULAR` | Normal breathing-related variation | Raise `IRREGULAR_RATIO` slightly, based on your 8.4 recordings |
| Viewer says "No recording with ID ..." | Typo, or the record went to another server (laptop vs. EC2) | Check the ID on the OLED; check `SERVER_URL` in `secrets.h` |
| EC2: "Unable to connect to the remote server" | Slash before the port (`http://<EIP>/:5000/...`), instance stopped, or port 5000 not open | Use `http://<EIP>:5000/...`; start the instance; add inbound TCP 5000 from `0.0.0.0/0` to `wahhecg-sg` |
| EC2: `/api/health` doesn't load but the instance is running | The service stopped or failed to start | On the instance: `curl http://127.0.0.1:5000/api/health`, `journalctl -u wahhecg-api -n 50`, `sudo systemctl restart wahhecg-api` |
| EC2: the ESP32 worked before a stop/start but not after | The instance has no Elastic IP, so its public IP changed | Associate the Elastic IP (EC2 -> Elastic IPs), or put the new IP in `secrets.h` and re-flash |
| EC2: server log shows 401 after changing the key | `/etc/wahhecg.env` and `secrets.h` differ | `sudo cat /etc/wahhecg.env`, copy the value into `secrets.h`, re-upload `esp32_bridge.ino` |
| EC2: instance slow or the service gets killed | Out of memory on 1 GB | Check swap with `free -h`; re-create the 2 GB swap file if it is missing |

## 11. Safety and privacy

- Battery power only. USB counts as a mains connection when the laptop is charging: with electrodes on a person, only connect to a laptop running on battery with its charger unplugged.
- Not a medical device: say so in the demo. A worrying result means seeing a doctor, not trusting the device.
- Electrodes are single use. Don't place them on broken or irritated skin; stop if the skin reacts. Don't test on anyone with a pacemaker or other implanted heart device.
- Privacy: records are stored under a random ID with no names, but ECG data is health data. Keep `ecg.db` out of git (it is in `.gitignore`), don't upload it anywhere, and delete it after the project. The API key stops other devices on the hotspot from adding records. Plain HTTP is acceptable for a lab demo, not for real patient data.
- The EC2 server is on the public internet. Anyone who knows or guesses one of the 9,000 sample IDs can open that recording in the viewer, and the API key travels unencrypted over HTTP. Record only team members who agree to it, don't store names, and delete `ecg.db` (or terminate the instance) after the project. Use this API key for nothing else, and change it if it has been shared.
- Keep keys out of code and notebooks: the API key lives in `/etc/wahhecg.env` on the EC2 instance (or an environment variable on a laptop) and in the git-ignored `secrets.h` on the ESP32. Don't write the Elastic IP or the key into files that are committed to git.
