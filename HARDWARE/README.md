# WAHHECG hardware: build guide

Portable Wi-Fi ECG monitor with arrhythmia detection. Embedded Systems Design Lab, Bahria University Karachi.

This file is the single source of truth for the hardware: what to buy, how every wire goes, and the order to build and test it in. Every image it refers to is in [`images/`](images/). The software, including the bring-up sketches used in the build steps, is in [`../SOFTWARE`](../SOFTWARE/README.md).

> **Safety first.** Battery power only. Never connect the Uno or the ESP32 by USB to a laptop that is on its charger while electrodes are on a person: USB connects the circuit to the laptop, and a charging laptop is connected to mains. Electrodes are single use. Don't test on anyone with a pacemaker or other implanted heart device. **This is a student project, not a medical device.**

![System overview](images/block_diagram.png)

## Contents

1. [Components](#1-components)
2. [Tools](#2-tools)
3. [Power](#3-power)
4. [Pin map and wiring](#4-pin-map-and-wiring)
5. [Electrode placement](#5-electrode-placement)
6. [Build steps H1 to H8](#6-build-steps-h1-to-h8)
7. [Final circuit diagram and wire list](#7-final-circuit-diagram-and-wire-list)
8. [Hardware tests](#8-hardware-tests)
9. [Simulating the Uno side in Proteus](#9-simulating-the-uno-side-in-proteus)
10. [Troubleshooting](#10-troubleshooting)
11. [Image index and how to regenerate the images](#11-image-index-and-how-to-regenerate-the-images)

---

## 1. Components

Click an image to open it full size. Pins this project uses are ringed in orange.

| # | Component | Qty | What it does here | Buying and handling notes |
|---|---|---|---|---|
| 1 | <a href="images/components/01_arduino_uno.png"><img src="images/components/01_arduino_uno.png" width="230" alt="Arduino Uno R3"></a><br>**Arduino Uno R3** (ATmega328P) + USB cable | 1 | Main controller: samples the ECG at 250 Hz, runs the state machine, drives the OLED, reads the joystick, talks to the ESP32 | Clones with a CH340 USB chip are fine (Windows may need the CH340 driver). |
| 2 | <a href="images/components/02_ad8232_module.png"><img src="images/components/02_ad8232_module.png" width="230" alt="AD8232 module"></a><br>**AD8232 single-lead ECG module** | 1 | Amplifies (x1100) and filters (0.5-40 Hz) the heart signal | The common red board with a 3.5 mm jack; pins GND, 3.3V, OUTPUT, LO-, LO+, SDN. **3.3 V part: never connect it to 5 V.** |
| 3 | <a href="images/components/03_ecg_cable.png"><img src="images/components/03_ecg_cable.png" width="230" alt="ECG cable"></a><br>**3-lead ECG cable** (3.5 mm plug to snap clips) | 1 | Connects the electrodes to the AD8232 | Usually sold with the module. Use the letters on the clips (RA/LA/RL or R/L/F), not the colours. |
| 4 | <a href="images/components/04_electrodes.png"><img src="images/components/04_electrodes.png" width="230" alt="Electrodes"></a><br>**Disposable Ag/AgCl gel electrodes** | 30-50 | Skin contact | Single use: one set per person per session. Buy extra. |
| 5 | <a href="images/components/05_esp32_devkit.png"><img src="images/components/05_esp32_devkit.png" width="230" alt="ESP32 DevKit V1"></a><br>**ESP32 DevKit V1** (ESP32-WROOM-32, 30 or 38 pin) | 1 | Wi-Fi bridge: receives the recording over UART2 and posts it to the laptop | Prefer it to an ESP8266: UART2 keeps the USB port free for debugging. Avoid S3/C3 variants (different pins). Pin labels vary (D16 / RX2 / 16): go by GPIO number. |
| 6 | <a href="images/components/06_oled_ssd1306.png"><img src="images/components/06_oled_ssd1306.png" width="230" alt="OLED"></a><br>**0.96" OLED 128x64, SSD1306, I2C (4-pin)** | 1 | Live waveform, BPM, status, result | The 4-pin I2C version (GND, VCC, SCL, SDA), not the 7-pin SPI one. Address 0x3C (sometimes 0x3D). Some modules swap VCC and GND: read your board. |
| 7 | <a href="images/components/07_joystick_ky023.png"><img src="images/components/07_joystick_ky023.png" width="230" alt="Joystick"></a><br>**Analog joystick module** (KY-023 type) | 1 | Scroll (X), zoom (Y) and reset (press) the recorded waveform | Pins GND, +5V, VRx, VRy, SW. |
| 8 | <a href="images/components/08_push_button.png"><img src="images/components/08_push_button.png" width="230" alt="Push button"></a><br>**Tactile push button** (6 x 6 mm) | 1 | Starts a recording (INT0 interrupt) | Use two **diagonally opposite** legs: they are connected only while the button is pressed. |
| 9 | <a href="images/components/09_capacitor_100nf.png"><img src="images/components/09_capacitor_100nf.png" width="230" alt="100 nF capacitor"></a><br>**100 nF ceramic capacitor** (marked 104) | 1 | Hardware debounce across the record button | No polarity. |
| 10 | <a href="images/components/10_buzzer_module.png"><img src="images/components/10_buzzer_module.png" width="230" alt="Buzzer module"></a><br>**Active buzzer module, 5 V** (3-pin, with transistor) | 1 | 3 beeps for an abnormal result | A bare buzzer can draw more than a Uno pin should supply; the module has its own transistor. If it beeps when its input is LOW, set `BUZZER_ACTIVE_LOW = true` in `uno_ecg.ino`. |
| 11 | <a href="images/components/11_leds.png"><img src="images/components/11_leds.png" width="230" alt="LEDs"></a><br>**5 mm LEDs**, 1 green + 1 red | 2 | Green = normal result, red = abnormal | Long leg = anode (+), short leg and flat rim = cathode (-). |
| 12 | <a href="images/components/12_resistor_220.png"><img src="images/components/12_resistor_220.png" width="230" alt="220 ohm resistor"></a><br>**220 ohm resistors** | 2 | LED current limit, about 13 mA each | Bands red-red-brown-gold. |
| 13 | <a href="images/components/13_level_shifter.png"><img src="images/components/13_level_shifter.png" width="230" alt="Level shifter"></a><br>**4-channel logic level shifter** (BSS138) | 1 | Uno 5 V <-> ESP32 3.3 V on the two UART lines | Fallback for Uno TX -> ESP32 RX only: a 1 kohm / 2 kohm divider. The ESP32 pins are not 5 V tolerant. |
| 14 | <a href="images/components/14_capacitor_470uf.png"><img src="images/components/14_capacitor_470uf.png" width="230" alt="470 uF capacitor"></a><br>**470 uF electrolytic capacitor**, 10 V or higher | 1 | Buffers the ESP32's Wi-Fi current peaks at its VIN pin | Polarised: + (long leg) to VIN, stripe (-) to GND. |
| 15 | <a href="images/components/15_battery_holder_6aa.png"><img src="images/components/15_battery_holder_6aa.png" width="230" alt="Battery holder"></a><br>**6 x AA battery holder with DC plug** (5.5 x 2.1 mm, centre positive) | 1 | Battery-only power, about 9 V | Get one with a built-in switch, or add item 17. |
| 16 | <a href="images/components/16_aa_batteries.png"><img src="images/components/16_aa_batteries.png" width="230" alt="AA batteries"></a><br>**AA alkaline batteries** | 6 (+6 spare) | Power, about 10 hours at 150 mA | Six NiMH cells give only 7.2 V, close to the Uno's 7 V minimum. Use alkaline. |
| 17 | <a href="images/components/17_power_switch.png"><img src="images/components/17_power_switch.png" width="230" alt="Power switch"></a><br>**SPST slide or rocker switch** | 1 | Main power switch | Not needed if the holder has a switch. |
| 18 | <a href="images/components/18_breadboard_jumpers.png"><img src="images/components/18_breadboard_jumpers.png" width="230" alt="Breadboard"></a><br>**Full-size breadboard + jumper wires** (M-M, M-F) | 1 set | Prototyping; the + and - rails share 5 V and GND | M-F jumpers go straight onto module header pins. |
| 19 | <a href="images/components/19_perfboard_shield.png"><img src="images/components/19_perfboard_shield.png" width="230" alt="Perfboard"></a><br>**Perfboard or Uno prototyping shield**, headers | 1 | Final soldered build | Optional but recommended: loose breadboard contacts add noise. |
| 20 | <a href="images/components/20_enclosure.png"><img src="images/components/20_enclosure.png" width="230" alt="Enclosure"></a><br>**Plastic enclosure** | 1 | Final packaging | Optional. Plastic, not metal. The image shows a suggested front panel. |

## 2. Tools

Multimeter (required), soldering iron and solder, wire stripper, and an oscilloscope if the lab has one (to check the 250 Hz sampling and the AD8232 output). A laptop with the Arduino IDE 2.x (see [SOFTWARE/README.md](../SOFTWARE/README.md#3-firmware-uno-and-esp32)).

## 3. Power

![Power wiring](images/wiring/01_power.png)

- **6 x AA (about 9 V) -> switch -> Uno DC jack.** The Uno's regulator makes 5 V. Its 5V pin feeds the breadboard **+ rail**, and a Uno GND pin feeds the **- rail**.
- **+ rail (5 V):** ESP32 VIN (with the 470 uF capacitor from VIN to GND, next to the ESP32), level shifter HV, OLED VCC, joystick +5V, buzzer VCC.
- **Uno 3.3V pin:** the AD8232 only (it draws about 0.2 mA). **ESP32 3V3 pin:** the level shifter LV only.
- **One common ground:** battery -, Uno GND, ESP32 GND, AD8232 GND, OLED, joystick, level shifter (both GND pins), LEDs, button and buzzer. Run the AD8232's ground on its own wire straight to a Uno GND pin, not through the ESP32 side of the board.
- Average current is about 150 mA (Uno 50 mA, ESP32 50-120 mA with 300 mA peaks during Wi-Fi transmission, OLED 15 mA, LEDs and buzzer 40 mA when on), so 6 x AA last more than 10 hours. The Uno regulator runs warm (about 0.6 W). If it gets too hot to touch, power the ESP32 from a separate 5 V buck module on the battery.
- Measure the pack before every demo. Below about 7 V (6 x 1.15 V) the Uno can no longer hold 5 V: replace the cells.

## 4. Pin map and wiring

The wiring images use the colours in the tables below. In the images, a **+5V** symbol means "connect to the breadboard + rail" and a **ground symbol** means "connect to the - rail".

### Arduino Uno

| Uno pin | Connects to | Direction | Notes |
|---|---|---|---|
| A0 | AD8232 OUTPUT | in (analog) | Sampled by the Timer1 interrupt at 250 Hz |
| A1 | Joystick VRx | in (analog) | Read only in the RESULT screen |
| A2 | Joystick VRy | in (analog) | Read only in the RESULT screen |
| A4 (SDA) | OLED SDA | I2C | 400 kHz |
| A5 (SCL) | OLED SCL | I2C | |
| D0 (RX) | Level shifter HV2 (<- LV2 <- ESP32 GPIO17 TX2) | in | **Unplug this wire while uploading a sketch to the Uno** |
| D1 (TX) | Level shifter HV1 (-> LV1 -> ESP32 GPIO16 RX2) | out | |
| D2 (INT0) | Record button to GND, 100 nF across the button | in, pull-up | Falling-edge interrupt |
| D3 | Joystick SW to GND | in, pull-up | Press = reset zoom and scroll |
| D4 | 220 ohm -> green LED anode; cathode -> GND | out | Normal result |
| D5 | 220 ohm -> red LED anode; cathode -> GND | out | Abnormal result |
| D6 | Buzzer module I/O (SIG) | out | Abnormal result |
| D7 | AD8232 LO+ | in | HIGH = an electrode is off |
| D8 | AD8232 LO- | in | HIGH = an electrode is off |
| 5V | Breadboard + rail | power | Feeds ESP32 VIN, OLED, joystick, buzzer, shifter HV |
| 3.3V | AD8232 3.3V | power | Only the AD8232 |
| GND | Breadboard - rail; one more GND pin for the AD8232 | ground | |

D9-D13 stay free (D9 is used only by the optional sample-rate test).

### AD8232

![AD8232 wiring](images/wiring/02_ad8232_to_uno.png)

| AD8232 pin | Connects to | Wire |
|---|---|---|
| GND | Uno GND, own wire straight to the Uno | black |
| 3.3V | Uno 3.3V | orange |
| OUTPUT | Uno A0 (keep this wire short) | yellow |
| LO- | Uno D8 | blue-grey |
| LO+ | Uno D7 | light brown |
| SDN | not connected (the board keeps the chip on) | |
| 3.5 mm jack | ECG cable to the electrodes | |

### OLED

![OLED wiring](images/wiring/03_oled_to_uno.png)

| OLED pin | Connects to | Wire |
|---|---|---|
| GND | - rail | black |
| VCC | + rail (5 V) | red |
| SCL | Uno A5 | green |
| SDA | Uno A4 | blue |

### Record button and joystick

![Button and joystick wiring](images/wiring/04_button_joystick_to_uno.png)

| From | Connects to | Wire |
|---|---|---|
| Button leg 4 | Uno D2 | pink |
| Button leg 1 (diagonally opposite) | Uno GND | black |
| 100 nF capacitor | across the two button legs used (D2 to GND) | |
| Joystick VRx | Uno A1 | teal |
| Joystick VRy | Uno A2 | light teal |
| Joystick SW | Uno D3 | light blue |
| Joystick +5V | + rail | red |
| Joystick GND | - rail | black |

### LEDs and buzzer

![LED and buzzer wiring](images/wiring/05_leds_buzzer_to_uno.png)

| From | Connects to | Wire |
|---|---|---|
| Uno D4 | 220 ohm -> green LED anode (long leg); cathode -> - rail | green |
| Uno D5 | 220 ohm -> red LED anode (long leg); cathode -> - rail | dark red |
| Uno D6 | Buzzer I/O (SIG) | purple |
| Buzzer VCC | + rail | red |
| Buzzer GND | - rail | black |

### ESP32 and level shifter

![ESP32 and level shifter wiring](images/wiring/06_esp32_level_shifter.png)

| Pin | Connects to | Wire |
|---|---|---|
| Uno D1 (TX) | Shifter HV1; shifter LV1 -> ESP32 GPIO16 (RX2) | purple |
| Uno D0 (RX) | Shifter HV2; shifter LV2 <- ESP32 GPIO17 (TX2) | brown |
| Shifter HV | + rail (5 V) | red |
| Shifter LV | ESP32 3V3 | orange |
| Shifter GND (both sides) | - rail | black |
| ESP32 VIN | + rail, with the 470 uF capacitor from VIN (+) to GND (-) next to the ESP32 | red |
| ESP32 GND | - rail (required for the UART to work) | black |
| ESP32 USB | laptop, for programming and the debug log only | |

Don't power the ESP32 from USB and VIN at the same time unless your board has a diode between them; if you're unsure, unplug the VIN wire while the ESP32 is on USB.

## 5. Electrode placement

![Electrode placement](images/wiring/07_electrode_placement.png)

| Electrode | Position (chest placement: least motion noise) |
|---|---|
| RA (right arm) | Right side of the chest, just below the collarbone |
| LA (left arm) | Left side of the chest, just below the collarbone. If the R peaks are small, move it to the left lower ribcage. |
| RL (right leg, reference) | Right side of the lower abdomen, below the ribs |

For a clean signal: wipe the skin with an alcohol swab and let it dry, use fresh electrodes, sit still, breathe normally, don't talk, keep hands off metal, and keep the electrode cable away from laptop chargers, mains cables and fluorescent lights. If the waveform is upside down, swap the RA and LA clips (the software handles either way, but upright is easier to read).

## 6. Build steps H1 to H8

Do the steps in order. Each step ends with a check; don't move on until it passes. The sketches are in [`../SOFTWARE/firmware/bringup/`](../SOFTWARE/firmware/bringup/); [SOFTWARE/README.md](../SOFTWARE/README.md#3-firmware-uno-and-esp32) explains how to install the Arduino IDE and upload them.

| Step | Action | Check | Image / sketch |
|---|---|---|---|
| **H1** | Solder header pins on the AD8232 and level shifter if they came loose. Inspect every board for solder bridges. | Visual inspection | components 2, 13 |
| **H2** | Wire battery holder -> switch -> Uno DC jack. Insert the batteries. | Multimeter: about 9 V at the plug, centre positive. Uno power LED on with no USB. 5V pin reads 4.9-5.1 V, 3.3V pin 3.2-3.4 V. | [01_power](images/wiring/01_power.png) |
| **H3** | Connect the OLED (VCC to the + rail, GND, SDA to A4, SCL to A5). | `h3_i2c_scanner` finds 0x3C (sometimes 0x3D). Then `h3_oled_hello` shows text and a counter. If yours is 0x3D, set `OLED_I2C_ADDR` in `uno_ecg.ino`. | [03_oled](images/wiring/03_oled_to_uno.png), `h3_i2c_scanner`, `h3_oled_hello` |
| **H4** | Connect the AD8232. Attach electrodes to a team member, **laptop on battery with the charger unplugged**. | `h4_ad8232_plotter` in the Serial Plotter (115200 baud) shows a heartbeat. `lo_plus` and `lo_minus` stay 0 with all electrodes on and jump up when one is removed. | [02_ad8232](images/wiring/02_ad8232_to_uno.png), [07_electrodes](images/wiring/07_electrode_placement.png), `h4_ad8232_plotter` |
| **H5** | Connect the push button + 100 nF, the joystick, the LEDs (220 ohm each) and the buzzer module. | `h5_inputs_outputs`: green LED, red LED and a beep at start-up; each button press prints exactly one line (try 20 fast presses); the joystick prints 0-1023 on both axes, about 512 at rest; SW prints PRESSED. | [04_controls](images/wiring/04_button_joystick_to_uno.png), [05_outputs](images/wiring/05_leds_buzzer_to_uno.png), `h5_inputs_outputs` |
| **H6** | Mount the ESP32 at the far end of the breadboard, away from the AD8232. Connect VIN, GND, the 470 uF capacitor and the level shifter. | Load `h6_uart_ping_esp32` on the ESP32 and `h6_uart_ping_uno` on the Uno (D0 unplugged during the upload). The ESP32's Serial Monitor shows `From Uno: PING` every second and the Uno's OLED counts PONGs. | [06_esp32](images/wiring/06_esp32_level_shifter.png), `h6_uart_ping_*` |
| **H7** | Tidy the layout: short wire from AD8232 OUTPUT to A0, AD8232 ground straight to the Uno, electrode cable away from the ESP32 antenna and the buzzer. | Load the real firmware (`uno_ecg`, `esp32_bridge`). The live trace with Wi-Fi active looks the same as with the ESP32 unpowered (no periodic spikes). | [circuit diagram](images/circuit_diagram.png) |
| **H8** | (Final build) Move the circuit to a perfboard or Uno proto shield, solder it and fit it in a plastic box with openings for the OLED, button, joystick, LEDs, switch and the 3.5 mm jack. Add strain relief to the wires. | Repeat the H2-H7 checks after soldering. | components 19, 20 |

Before H7 you can test the whole link with `b34_link_test_uno` (plan B3.4): it sends a sine-wave frame every 10 s. With the server running, the OLED shows `ACK` and then `RES,<id>,2,0,POOR_SIGNAL` (a sine wave has no heartbeats).

## 7. Final circuit diagram and wire list

![Final circuit diagram](images/circuit_diagram.png)

Vector version: [`images/circuit_diagram.svg`](images/circuit_diagram.svg). Every **+5V** symbol connects to the Uno 5V pin through the breadboard + rail; every ground symbol is the same common ground.

Complete wire list (the same connections as the diagram):

| # | From | To | Wire colour |
|---|---|---|---|
| 1 | Battery + | Switch -> Uno DC jack (centre pin) | red |
| 2 | Battery - | Uno DC jack (sleeve) = GND | black |
| 3 | Uno 5V | Breadboard + rail | red |
| 4 | Uno GND | Breadboard - rail | black |
| 5 | Uno 3.3V | AD8232 3.3V | orange |
| 6 | Uno GND (second pin) | AD8232 GND | black |
| 7 | AD8232 OUTPUT | Uno A0 | yellow |
| 8 | AD8232 LO+ | Uno D7 | light brown |
| 9 | AD8232 LO- | Uno D8 | blue-grey |
| 10 | OLED VCC / GND | + rail / - rail | red / black |
| 11 | OLED SDA / SCL | Uno A4 / A5 | blue / green |
| 12 | Joystick +5V / GND | + rail / - rail | red / black |
| 13 | Joystick VRx / VRy / SW | Uno A1 / A2 / D3 | teal / light teal / light blue |
| 14 | Record button (diagonal legs) | Uno D2 and GND, 100 nF across them | pink / black |
| 15 | Uno D4 | 220 ohm -> green LED -> - rail | green |
| 16 | Uno D5 | 220 ohm -> red LED -> - rail | dark red |
| 17 | Uno D6 | Buzzer I/O; buzzer VCC / GND to the rails | purple |
| 18 | Uno D1 (TX) | Shifter HV1; LV1 -> ESP32 GPIO16 (RX2) | purple |
| 19 | Uno D0 (RX) | Shifter HV2; LV2 <- ESP32 GPIO17 (TX2) | brown |
| 20 | Shifter HV / LV | + rail / ESP32 3V3 | red / orange |
| 21 | Shifter GND (both) | - rail | black |
| 22 | ESP32 VIN / GND | + rail / - rail, 470 uF from VIN to GND | red / black |

## 8. Hardware tests

These are the hardware checks from plan sections 8.1 and 8.2. Software-only tests are in [SOFTWARE/README.md](../SOFTWARE/README.md#8-testing).

| Test | Method | Pass condition |
|---|---|---|
| Sampling rate | `t81_sample_rate` counts Timer1 interrupts for 10 s and toggles D9 (or set `SAMPLE_RATE_TEST_PIN 1` in `uno_ecg.ino`) | 2,500 +-2 per 10 s; 125 Hz square wave on D9 |
| RAM | Compiler output of `uno_ecg` | Global variables under about 1,600 bytes (measured: 1,543) |
| 50 Hz filter | Touch the A0 wire (picks up mains hum) and watch the live view | Hum much smaller than in `h4_ad8232_plotter` (no filter) |
| Leads off | Remove one electrode in IDLE and during a recording | IDLE shows LEAD OFF; a recording aborts with "Lead off - aborted" |
| Button | Press 20 times quickly and slowly | Exactly one action per press |
| Joystick | Scroll and zoom over the whole recording in RESULT | No jumps past either end; pressing the stick resets the view |
| Checksum | Change one sample after the checksum in a test build, or run `simulate_device.py --corrupt` | ESP32 answers NAK; the Uno retries and after 3 failures shows OFFLINE |
| No Wi-Fi | Switch off the hotspot, then record | `ERR,1`, OFFLINE result with the Uno's own BPM, message "No Wi-Fi" |
| Server down | Stop Flask, then record | `ERR,2` within about 15 s, OFFLINE result |
| End to end | Record with the full system | Result within about 3 s; the ID opens the same recording in the viewer |

## 9. Simulating the Uno side in Proteus

Proteus can't simulate the ESP32's Wi-Fi or the AD8232, so simulate only the Uno part (plan A5):

1. In the Arduino IDE, open `uno_ecg` and use **Sketch -> Export Compiled Binary**. Load the `.hex` into the Arduino Uno / ATmega328P model (16 MHz).
2. Replace the AD8232 with a **FILE** generator on A0. Make its data file with `python make_proteus_ecg.py` in `SOFTWARE/server` (synthetic 72 BPM, or `--record 221 --start 120` for atrial fibrillation). Each line is `time voltage`, around 1.65 V like the AD8232 output; use `--sep ,` if your Proteus version wants commas.
3. Use two potentiometers for the joystick axes, a button on D2, LEDs on D4 and D5, and logic-low sources on D7 and D8 (electrodes on).
4. Connect the Uno TX pin to a **Virtual Terminal** at 38400 baud to see the frames.
5. Add the SSD1306 only if your Proteus version has a model for it; otherwise test the display on real hardware.

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Sketch upload to the Uno fails | The ESP32 is driving D0 | Unplug the D0 wire during upload |
| OLED stays blank | Wrong address, SDA/SCL swapped, VCC/GND swapped, or the SPI module | Run `h3_i2c_scanner`; check the wiring and the printed pin order; check for 4 pins |
| Flat line | Electrode off, AD8232 not powered, or OUTPUT not reaching A0 | Check LO+/LO-; measure 3.3 V at the AD8232 3.3V pin; check the A0 wire |
| Trace stuck at the top or bottom | AD8232 output saturating at 0 or 3.3 V | Re-seat the electrodes; wait a few seconds after attaching them |
| Thick, fuzzy trace | 50 Hz mains interference | Move away from chargers and fluorescent lights; keep the electrode cable away from mains cables |
| Spikes every few hundred ms | Wi-Fi activity coupling into the analog signal | Move the ESP32 away from the AD8232; keep grounds short; check the 470 uF capacitor |
| ESP32 resets during upload | Supply dips during Wi-Fi transmission | Check the 470 uF capacitor and the batteries; consider a separate 5 V buck module for the ESP32 |
| LEDs or buzzer never switch on | Wrong polarity (LED), or an active-low buzzer module | Long LED leg to the resistor; set `BUZZER_ACTIVE_LOW = true` |
| Scrolling or zoom goes the wrong way | Joystick mounted rotated | Set `JOY_INVERT_X` / `JOY_INVERT_Y` in `uno_ecg.ino` |

## 11. Image index and how to regenerate the images

| Folder | Contents |
|---|---|
| [`images/components/`](images/components/) | One image per component, numbered as in the table in section 1 (PNG for viewing, SVG source) |
| [`images/wiring/`](images/wiring/) | `01_power`, `02_ad8232_to_uno`, `03_oled_to_uno`, `04_button_joystick_to_uno`, `05_leds_buzzer_to_uno`, `06_esp32_level_shifter`, `07_electrode_placement` |
| [`images/circuit_diagram.png`](images/circuit_diagram.png) | The final circuit diagram (also `.svg`) |
| [`images/block_diagram.png`](images/block_diagram.png) | System overview (also `.svg`) |
| [`images/oled_screens.png`](images/oled_screens.png) | What the OLED shows in each state, drawn from the firmware's display code (also `.svg`) |
| [`tools/`](tools/) | `make_images.py` (entry point), `parts.py` (one drawing per module), `components.py`, `wiring.py`, `screens.py`, `svgkit.py` |

All images are drawn from code, so the pin positions in the wiring images and the circuit diagram come from one place. After changing a drawing, run from this folder (any Python 3.9+, no packages needed):

```powershell
python tools\make_images.py            # all SVGs, plus PNGs rendered with headless Microsoft Edge or Chrome
python tools\make_images.py --no-png   # SVG only
python tools\make_images.py --only circuit
```
