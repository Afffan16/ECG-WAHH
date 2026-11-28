"""One image per component (HARDWARE/images/components) plus the electrode placement image."""
import parts as P
from svgkit import Svg

USED = "#ff8f00"   # ring colour for pins this project uses


def _canvas(title, subtitle, w=640, h=440):
    s = Svg(w, h)
    s.title(title, subtitle)
    return s


def uno(out):
    s = _canvas("1. Arduino Uno R3 (ATmega328P)", "Main controller: sampling, state machine, OLED, joystick, UART", 660, 500)
    used = {k: USED for k in ("A0", "A1", "A2", "A4", "A5", "3V3", "5V", "GND1", "GND2", "GND_T",
                               "D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8")}
    pins = P.draw_uno(s, 120, 90, 1.0, highlight=used)
    s.circle(40, 466, 6.5, stroke=USED, sw=2.2)
    s.text(54, 466, "pin used in this project", size=12)
    s.text(84, 120, "USB-B", size=12, anchor="end", weight="600")
    s.text(84, 136, "programming", size=11, anchor="end", fill="#555")
    s.text(84, pins["DC"][1] - 8, "DC jack", size=12, anchor="end", weight="600")
    s.text(84, pins["DC"][1] + 8, "6 x AA, 9 V", size=11, anchor="end", fill="#555")
    s.text(330, 466, "Digital pins on top, power and analog pins at the bottom.", size=12, fill="#555")
    return s.save(out)


def ad8232(out):
    s = _canvas("2. AD8232 single-lead ECG module", "Amplifies (x1100) and filters (0.5-40 Hz) the heart signal", 640, 480)
    P.draw_ad8232(s, 230, 168, 1.55)
    s.note(24, 66, ["Header: GND, 3.3V, OUTPUT, LO-, LO+, SDN", "Power from the Uno 3.3V pin only (2.0-3.5 V part)",
                    "OUTPUT -> A0, LO+ -> D7, LO- -> D8, SDN unconnected"], size=12)
    s.text(150, 296, "3.5 mm jack:", size=12, anchor="end", weight="600")
    s.text(150, 312, "electrode cable", size=12, anchor="end", fill="#555")
    s.text(330, 424, "RA / LA / RL pads: same signals as the jack (not used)", size=11.5, anchor="middle", fill="#555")
    s.text(330, 446, "Output idles near 1.5 V; HIGH on LO+ or LO- = an electrode is off", size=11.5, anchor="middle", fill="#555")
    return s.save(out)


def ecg_cable(out):
    s = _canvas("3. 3-lead ECG cable (3.5 mm jack to snap clips)", "Connects the electrodes to the AD8232", 640, 400)
    y = 210
    s.rect(40, y - 9, 42, 18, fill="#c0c0c0", stroke="#777", rx=3)
    for i, c in enumerate(("#e0e0e0", "#9e9e9e", "#e0e0e0")):
        s.rect(40 + i * 12, y - 8, 4, 16, fill="#333")
    s.polygon([(40, y - 9), (24, y - 4), (24, y + 4), (40, y + 9)], fill="#c0c0c0", stroke="#777")
    s.rect(82, y - 13, 56, 26, fill="#2b2b2b", rx=6)
    s.path(f"M 138 {y} C 200 {y}, 220 {y}, 260 {y}", stroke="#555", sw=9)
    leads = (("RA", "#e53935", 110), ("LA", "#fdd835", 210), ("RL", "#43a047", 310))
    for name, color, ly in leads:
        s.path(f"M 260 {y} C 320 {y}, 340 {ly}, 470 {ly}", stroke="#555", sw=5)
        s.rect(470, ly - 16, 44, 32, fill=color, stroke="#00000055", rx=14)
        s.circle(530, ly, 14, fill="#d0d0d0", stroke="#888", sw=2)
        s.circle(530, ly, 6, fill="#888")
        s.text(492, ly, name, size=13, fill="#111", anchor="middle", weight="700")
    s.text(60, 240, "3.5 mm plug", size=12, anchor="middle", weight="600")
    s.text(60, 256, "-> AD8232 jack", size=11, anchor="middle", fill="#555")
    s.note(150, 340, ["Use the letters printed on the clips (RA, LA, RL or R, L, F).",
                      "Cable colours differ between sellers, so don't rely on them."], size=12)
    return s.save(out)


def electrodes(out):
    s = _canvas("4. Disposable Ag/AgCl gel electrodes", "Skin contact. Single use: one set per person per session", 640, 400)
    cx, cy = 180, 210
    s.circle(cx, cy, 92, fill="#f4f1ea", stroke="#c9c2b2", sw=2)
    s.circle(cx, cy, 44, fill="#cfd8dc", stroke="#a7b3b9", sw=1.5)
    s.circle(cx, cy, 16, fill="#bdbdbd", stroke="#777", sw=2)
    s.circle(cx, cy, 7, fill="#888")
    s.text(cx, 320, "top: foam pad, metal snap", size=12, anchor="middle")
    x0, y0 = 360, 200
    s.rect(x0, y0, 220, 16, fill="#f4f1ea", stroke="#c9c2b2", rx=3)
    s.rect(x0 + 70, y0 + 16, 80, 8, fill="#90a4ae", rx=2)
    s.rect(x0 + 100, y0 - 22, 20, 22, fill="#bdbdbd", stroke="#777", rx=4)
    s.ellipse(x0 + 110, y0 - 24, 13, 5, fill="#9e9e9e", stroke="#777")
    s.text(x0 + 110, y0 - 44, "snap stud (clip goes here)", size=11.5, anchor="middle")
    s.text(x0 + 110, y0 + 42, "Ag/AgCl sensor + gel (skin side)", size=11.5, anchor="middle")
    s.text(x0 + 110, 320, "side view", size=12, anchor="middle")
    s.note(120, 345, ["Wipe the skin with alcohol, let it dry, peel the backing, press on firmly."], size=12)
    return s.save(out)


def esp32(out):
    s = _canvas("5. ESP32 DevKit V1 (ESP32-WROOM-32, 30-pin)", "Wi-Fi bridge: UART2 frame in, HTTP POST out", 640, 470)
    hl = {k: USED for k in ("VIN", "L_GND", "3V3", "RX2", "TX2")}
    pins = P.draw_esp32(s, 245, 80, 1.0, highlight=hl)
    s.text(232, pins["VIN"][1], "VIN <- Uno 5V (+470 uF)", size=12, anchor="end", weight="600")
    s.text(232, pins["L_GND"][1], "GND -> common ground", size=12, anchor="end", weight="600")
    s.text(408, pins["RX2"][1], "RX2 = GPIO16 <- LV1", size=12, weight="600")
    s.text(408, pins["TX2"][1], "TX2 = GPIO17 -> LV2", size=12, weight="600")
    s.text(408, pins["3V3"][1], "3V3 -> level shifter LV", size=12, weight="600")
    s.text(320, 438, "micro-USB: programming and debug log only", size=12, anchor="middle", fill="#555")
    s.text(320, 456, "Pin labels vary (D16 / RX2 / 16): use the GPIO numbers", size=11.5, anchor="middle", fill="#555")
    return s.save(out)


def oled(out):
    s = _canvas("6. 0.96\" OLED 128 x 64, SSD1306, I2C (4-pin)", "Live waveform, BPM, status and result", 640, 420)
    P.draw_oled(s, 380, 100, 1.5)
    s.note(24, 110, ["I2C address 0x3C (sometimes 0x3D)", "VCC 5V, GND, SCL -> A5, SDA -> A4",
                     "Check the order printed on YOUR", "module: some swap VCC and GND"], size=12)
    s.text(320, 340, "Buy the 4-pin I2C version, not the 7-pin SPI one", size=12, anchor="middle", fill="#555")
    return s.save(out)


def joystick(out):
    s = _canvas("7. Analog joystick module (KY-023)", "Scroll (X), zoom (Y) and reset (press) in the RESULT screen", 640, 420)
    pins = P.draw_joystick(s, 200, 110, 1.6)
    cx, cy = pins["_centre"]
    s.arrow(cx - 70, cy, cx + 70, cy, color="#ff8f00", sw=3, both=True)
    s.arrow(cx, cy - 70, cx, cy + 70, color="#ff8f00", sw=3, both=True)
    s.text(cx + 78, cy - 10, "X", size=14, fill="#ff8f00", weight="700")
    s.text(cx + 10, cy - 78, "Y", size=14, fill="#ff8f00", weight="700")
    s.note(24, 336, ["VRx -> A1, VRy -> A2: 0-1023, about 512 at rest (calibrated at start-up)",
                     "SW -> D3: reads LOW when the stick is pressed. +5V and GND from the rails."], size=12)
    return s.save(out)


def push_button(out):
    s = _canvas("8. Tactile push button (6 x 6 mm)", "Starts a recording: D2 (INT0) to GND", 640, 400)
    legs = P.draw_button(s, 110, 130, 2.2)
    for key in ("1", "4"):
        s.circle(*legs[key], 9, stroke=USED, sw=3)
    s.text(172, 300, "Use two diagonally opposite legs:", size=12, anchor="middle", weight="600")
    s.text(172, 318, "they connect only while pressed", size=12, anchor="middle")
    P.pushbutton_symbol(s, 380, 200, 520, k=1.3, label="record button")
    s.line(330, 200, 380, 200, stroke="#333", sw=2)
    s.text(326, 200, "D2", size=13, anchor="end", weight="700")
    P.gnd_symbol(s, 560, 200, 1.0)
    s.line(520, 200, 560, 200, stroke="#333", sw=2)
    s.line(350, 200, 350, 260, stroke="#333", sw=2)
    s.line(545, 200, 545, 260, stroke="#333", sw=2)
    for xx in (350, 545):
        s.circle(xx, 200, 3.5, fill="#333")
    P.hcap_symbol(s, 350, 260, 545, k=1.0, label="100 nF across the button")
    s.text(450, 330, "INPUT_PULLUP: reads LOW when pressed", size=12, anchor="middle", fill="#555")
    return s.save(out)


def ceramic_cap(out):
    s = _canvas("9. 100 nF ceramic capacitor (marked 104)", "Hardware debounce across the record button", 640, 380)
    P.draw_ceramic_cap(s, 130, 100, 3.0)
    P.cap_symbol(s, 420, 130, 230, k=1.6, label="100 nF")
    s.note(300, 270, ["104 = 10 x 10^4 pF = 100 nF", "No polarity: either way round",
                      "Connect between D2 and GND,", "across the two button legs used"], size=12)
    return s.save(out)


def buzzer(out):
    s = _canvas("10. Active buzzer module, 5 V (3-pin)", "Alarm: 3 beeps for an abnormal result", 640, 400)
    P.draw_buzzer(s, 120, 100, 1.7)
    s.note(330, 110, ["VCC -> +5V rail", "I/O (SIG) -> D6", "GND -> GND rail", "",
                      "Active = beeps on a DC level; the module's", "transistor drives it, not the Uno pin.",
                      "If yours beeps when D6 is LOW, set", "BUZZER_ACTIVE_LOW = true in uno_ecg.ino"], size=12)
    return s.save(out)


def leds(out):
    s = _canvas("11. 5 mm LEDs: 1 green, 1 red", "Green = normal result, red = abnormal result", 640, 420)
    P.draw_led(s, 130, 120, "#43a047", 1.6, label="green")
    P.draw_led(s, 250, 120, "#e53935", 1.6, label="red")
    s.text(150, 330, "long leg = anode (+)", size=12, anchor="middle", weight="600")
    s.text(290, 312, "short leg, flat rim side", size=12, anchor="middle", weight="600")
    s.text(290, 328, "= cathode (-)", size=12, anchor="middle", weight="600")
    P.led_symbol(s, 420, 200, 560, k=1.4, fill="#43a047", label="anode -> cathode")
    s.note(380, 280, ["D4 -> 220 ohm -> green anode", "D5 -> 220 ohm -> red anode", "cathodes -> GND"], size=12)
    return s.save(out)


def resistor(out):
    s = _canvas("12. 220 ohm resistors (x2)", "LED current limit: (5 V - 2 V) / 220 ohm = about 13 mA", 640, 360)
    P.draw_resistor(s, 70, 150, 2.6)
    for i, (c, t) in enumerate((("#d32f2f", "red = 2"), ("#d32f2f", "red = 2"), ("#6d4c41", "brown = x10"),
                                ("#c9a227", "gold = +-5 %"))):
        s.rect(70 + i * 150, 230, 18, 18, fill=c)
        s.text(94 + i * 150, 239, t, size=12)
    P.resistor_symbol(s, 200, 300, 440, k=1.3, label="220 ohm")
    return s.save(out)


def level_shifter(out):
    s = _canvas("13. 4-channel logic level shifter (BSS138)", "Uno 5 V <-> ESP32 3.3 V on the UART lines", 640, 430)
    P.draw_level_shifter(s, 250, 100, 1.9)
    s.text(232, 120, "HV side (5 V)", size=13, anchor="end", weight="700", fill="#d32f2f")
    s.text(460, 120, "LV side (3.3 V)", size=13, weight="700", fill="#f57c00")
    s.note(24, 345, ["HV -> Uno 5V, LV -> ESP32 3V3, both GND -> common ground",
                     "HV1 <- Uno D1 (TX), LV1 -> ESP32 GPIO16 (RX2)",
                     "HV2 -> Uno D0 (RX), LV2 <- ESP32 GPIO17 (TX2). Channels 3, 4 unused."], size=12)
    return s.save(out)


def electrolytic(out):
    s = _canvas("14. 470 uF electrolytic capacitor, 10 V or higher", "Buffers the ESP32's Wi-Fi current peaks", 640, 380)
    P.draw_electrolytic(s, 140, 90, 2.0)
    s.text(150, 345, "long leg (+)", size=12, anchor="middle", weight="600")
    s.text(260, 320, "stripe side (-)", size=12, anchor="middle", weight="600")
    P.cap_symbol(s, 430, 110, 220, k=1.6, label="470 uF", polarized=True)
    s.note(360, 260, ["Polarised: + to ESP32 VIN, - to GND,", "placed close to the ESP32.",
                      "Reversed, it can overheat and burst."], size=12)
    return s.save(out)


def battery_holder(out):
    s = _canvas("15. 6 x AA battery holder with DC plug", "Battery-only power, about 9 V", 660, 400)
    P.draw_battery_holder(s, 40, 120, 1.25)
    cx, cy = 572, 282
    s.circle(cx, cy, 10, stroke="#333", sw=2)
    s.circle(cx, cy, 3.5, fill="#333")
    s.line(cx - 40, cy, cx - 10, cy, stroke="#333", sw=2)
    s.line(cx + 10, cy, cx + 40, cy, stroke="#333", sw=2)
    s.text(cx - 50, cy, "-", size=16, anchor="end", weight="700")
    s.text(cx + 50, cy, "+", size=16, weight="700")
    s.text(cx, cy + 26, "centre positive", size=11.5, anchor="middle")
    s.note(40, 330, ["Plug 5.5 x 2.1 mm, centre positive. Measure about 9 V at the plug first.",
                     "Replace the cells when the pack reads below about 7 V."], size=12)
    return s.save(out)


def aa_batteries(out):
    s = _canvas("16. AA alkaline batteries (6 + 6 spare)", "1.5 V each; 6 in series = 9 V, about 2,000 mAh", 640, 360)
    for i in range(6):
        P.draw_aa(s, 60 + (i % 3) * 175, 110 + (i // 3) * 70, k=1.3)
    s.note(60, 270, ["Use alkaline: six NiMH cells give only 7.2 V, close to the Uno's 7 V minimum.",
                     "About 10 hours at 150 mA."], size=12)
    return s.save(out)


def power_switch(out):
    s = _canvas("17. SPST rocker or slide switch", "Main power switch (skip if the battery holder has one)", 640, 360)
    P.draw_rocker(s, 110, 110, 1.9)
    P.switch_symbol(s, 360, 180, 540, k=1.4, label="SPST")
    s.note(330, 240, ["In series with the battery + (red) wire,", "between the holder and the DC plug."], size=12)
    return s.save(out)


def breadboard(out):
    s = _canvas("18. Full-size breadboard + jumper wires", "Prototyping. Use the + and - rails to share 5 V and GND", 700, 460)
    x0, y0, cols = 40, 90, 40
    pitch = 15
    w = cols * pitch + 30
    s.rect(x0, y0, w, 250, fill="#f3f3ef", stroke="#c8c8c0", rx=6)
    for r, (yy, color, sign) in enumerate(((y0 + 14, "#d32f2f", "+"), (y0 + 236, "#1565c0", "-"))):
        s.line(x0 + 15, yy, x0 + w - 15, yy, stroke=color, sw=2)
        s.text(x0 + 8, yy, sign, size=12, fill=color, anchor="middle", weight="700")
    for yy in (y0 + 26, y0 + 224):
        for c in range(cols):
            if c % 6 != 5:
                s.rect(x0 + 18 + c * pitch, yy - 2.5, 5, 5, fill="#555")
    for half, ys in enumerate((y0 + 48, y0 + 142)):
        for r in range(5):
            for c in range(cols):
                s.rect(x0 + 18 + c * pitch, ys + r * pitch - 2.5, 5, 5, fill="#555")
            s.text(x0 + 8, ys + r * pitch, "abcdefghij"[half * 5 + r], size=8, fill="#888", anchor="middle")
    s.rect(x0 + 10, y0 + 118, w - 20, 10, fill="#e2e2dc")
    s.text(x0 + w / 2, y0 + 123, "centre gap", size=8, fill="#888", anchor="middle")
    s.wire([(x0 + 20.5, y0 + 26), (x0 + 20.5, y0 + 48)], "#d32f2f")
    s.wire([(x0 + 65.5, y0 + 108), (x0 + 65.5, y0 + 142)], "#1e66d0")
    s.text(x0 + w / 2, y0 + 268, "Each numbered column of 5 holes (a-e or f-j) is connected; each rail is connected along its length",
           size=11, anchor="middle", fill="#555")
    yj = 430
    s.line(60, yj, 260, yj, stroke="#43a047", sw=4)
    for xx in (52, 268):
        s.rect(xx - 8, yj - 2, 16, 4, fill="#bdbdbd")
    s.text(160, yj - 16, "male-male", size=12, anchor="middle", weight="600")
    s.line(380, yj, 580, yj, stroke="#8e24aa", sw=4)
    s.rect(364, yj - 2, 16, 4, fill="#bdbdbd")
    s.rect(580, yj - 6, 26, 12, fill="#212121", rx=2)
    s.text(480, yj - 16, "male-female (to module pins)", size=12, anchor="middle", weight="600")
    return s.save(out)


def perfboard(out):
    s = _canvas("19. Perfboard or Uno prototyping shield", "Final soldered build: loose breadboard contacts add noise", 640, 400)
    x0, y0 = 50, 90
    s.rect(x0, y0, 260, 200, fill="#c9a227", stroke="#8a6d1f", rx=4)
    for r in range(12):
        for c in range(16):
            s.circle(x0 + 16 + c * 15.3, y0 + 15 + r * 15.4, 4.5, fill="#e0b84a", stroke="#9c7a20", sw=0.8)
            s.circle(x0 + 16 + c * 15.3, y0 + 15 + r * 15.4, 1.6, fill="#5a4310")
    s.text(x0 + 130, y0 + 220, "perfboard (copper pads)", size=12, anchor="middle")
    x1 = 360
    s.rect(x1, y0, 240, 190, fill="#1565c0", stroke="#0d3a7a", rx=8)
    for i in range(10):
        s.rect(x1 + 60 + i * 15.5, y0 + 6, 10, 10, fill="#1b1b1b")
    for i in range(8):
        s.rect(x1 + 30 + i * 15.5 + 125, y0 + 6, 10, 10, fill="#1b1b1b")
    for r in range(7):
        for c in range(12):
            s.circle(x1 + 30 + c * 15.5, y0 + 50 + r * 15, 3.2, fill="#d4af37")
    s.text(x1 + 120, y0 + 220, "Uno proto shield (stacks on the Uno)", size=12, anchor="middle")
    s.note(50, 330, ["Solder the AD8232, shifter, button and LEDs here after the breadboard tests pass (step H8)."], size=12)
    return s.save(out)


def enclosure(out):
    s = _canvas("20. Plastic enclosure (front panel layout)", "Optional. Plastic, not metal. Suggested cut-outs", 740, 440)
    x0, y0, w, h = 60, 90, 420, 290
    s.rect(x0, y0, w, h, fill="#eceff1", stroke="#90a4ae", sw=2.5, rx=18)
    s.rect(x0 + 30, y0 + 30, 170, 92, fill="#0b0b0b", stroke="#455a64", sw=2, rx=4)
    s.text(x0 + 115, y0 + 76, "OLED window", size=12, fill="#7fd8ff", anchor="middle")
    s.circle(x0 + 320, y0 + 80, 44, fill="#cfd8dc", stroke="#607d8b", sw=2)
    s.circle(x0 + 320, y0 + 80, 24, fill="#263238")
    s.text(x0 + 320, y0 + 140, "joystick", size=12, anchor="middle")
    s.circle(x0 + 80, y0 + 200, 28, fill="#b0bec5", stroke="#607d8b", sw=2)
    s.circle(x0 + 80, y0 + 200, 16, fill="#c62828")
    s.text(x0 + 80, y0 + 245, "REC button", size=12, anchor="middle")
    for i, (c, t) in enumerate((("#43a047", "normal"), ("#e53935", "abnormal"))):
        s.circle(x0 + 180 + i * 60, y0 + 200, 9, fill=c, stroke="#333")
        s.text(x0 + 180 + i * 60, y0 + 226, t, size=11, anchor="middle")
    s.rect(x0 + 320, y0 + 186, 50, 28, fill="#263238", rx=4)
    s.text(x0 + 345, y0 + 230, "power", size=12, anchor="middle")
    s.rect(x0 + w - 2, y0 + 120, 10, 30, fill="#90a4ae")
    s.note(x0 + w + 22, y0 + 40, ["Side cut-outs:", "- 3.5 mm electrode jack", "- Uno USB (programming)",
                                  "- ESP32 USB (debug)", "", "Add strain relief to", "wires and the cable.",
                                  "Keep the ESP32 antenna", "away from the AD8232."], size=11.5)
    return s.save(out)


def electrode_placement(out):
    s = Svg(800, 560)
    s.title("Electrode placement (chest, least motion noise)", "Seen from the front, facing the person: their right side is on YOUR left")
    cx = 360
    s.circle(cx, 120, 42, fill="#f2d4b7", stroke="#b98a64", sw=2)
    body = (f"M {cx - 30} 158 L {cx + 30} 158 L {cx + 40} 180 C {cx + 120} 182, {cx + 160} 200, {cx + 170} 250 "
            f"L {cx + 190} 470 L {cx + 150} 475 L {cx + 130} 300 L {cx + 125} 520 L {cx - 125} 520 L {cx - 130} 300 "
            f"L {cx - 150} 475 L {cx - 190} 470 L {cx - 170} 250 C {cx - 160} 200, {cx - 120} 182, {cx - 40} 180 Z")
    s.path(body, fill="#f6dcc3", stroke="#b98a64", sw=2)
    s.path(f"M {cx - 110} 205 Q {cx - 55} 222 {cx - 8} 206", stroke="#c9a07c", sw=2)
    s.path(f"M {cx + 110} 205 Q {cx + 55} 222 {cx + 8} 206", stroke="#c9a07c", sw=2)
    s.text(cx - 60, 190, "collarbone", size=10.5, fill="#8d6e63", anchor="middle")
    s.path(f"M {cx - 95} 400 Q {cx} 420 {cx + 95} 400", stroke="#d7b294", sw=1.5, dash="5 4")
    s.text(cx, 432, "lower ribs", size=10.5, fill="#8d6e63", anchor="middle")
    spots = (("RA", "#e53935", cx - 70, 240, "right side of the chest,", "just below the collarbone", "left"),
             ("LA", "#fdd835", cx + 70, 240, "left side of the chest,", "just below the collarbone", "right"),
             ("RL", "#43a047", cx - 75, 455, "right lower abdomen,", "below the ribs (reference)", "left"))
    for name, color, x, y, l1, l2, side in spots:
        s.circle(x, y, 17, fill="#f4f1ea", stroke="#9e9e9e", sw=2)
        s.circle(x, y, 9, fill=color, stroke="#333", sw=1.5)
        tx = 30 if side == "left" else 580
        s.line(x - 17 if side == "left" else x + 17, y, 165 if side == "left" else tx - 8, y,
               stroke="#777", sw=1.2, dash="4 3")
        s.text(tx, y - 18, f"{name} electrode", size=14, weight="700", fill="#333")
        s.text(tx, y + 2, l1, size=11.5)
        s.text(tx, y + 18, l2, size=11.5)
    s.circle(cx + 105, 390, 15, stroke="#fbc02d", sw=2.5, dash="4 3")
    s.line(cx + 120, 390, 572, 390, stroke="#c9a227", sw=1.2, dash="4 3")
    s.text(580, 382, "LA alternative if the R peaks", size=11.5, fill="#8a6d00")
    s.text(580, 398, "are small: left lower ribcage", size=11.5, fill="#8a6d00")
    s.note(40, 495, ["Clean skin with alcohol, fresh electrodes, sit still, don't talk, keep away from chargers.",
                     "Waveform upside down? Swap the RA and LA clips. Not for anyone with a pacemaker."], size=11.5)
    return s.save(out)


ALL = (("01_arduino_uno", uno), ("02_ad8232_module", ad8232), ("03_ecg_cable", ecg_cable),
       ("04_electrodes", electrodes), ("05_esp32_devkit", esp32), ("06_oled_ssd1306", oled),
       ("07_joystick_ky023", joystick), ("08_push_button", push_button), ("09_capacitor_100nf", ceramic_cap),
       ("10_buzzer_module", buzzer), ("11_leds", leds), ("12_resistor_220", resistor),
       ("13_level_shifter", level_shifter), ("14_capacitor_470uf", electrolytic),
       ("15_battery_holder_6aa", battery_holder), ("16_aa_batteries", aa_batteries),
       ("17_power_switch", power_switch), ("18_breadboard_jumpers", breadboard),
       ("19_perfboard_shield", perfboard), ("20_enclosure", enclosure))
