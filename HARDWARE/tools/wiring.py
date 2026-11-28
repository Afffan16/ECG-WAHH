"""Wiring images (HARDWARE/images/wiring), the block diagram and the full circuit diagram.

Every connection drawn here matches the pin map in HARDWARE/README.md (plan section A2).
In the pictorial images, a +5V symbol means "the breadboard + rail" and a ground symbol
means "the breadboard - rail"; 01_power shows how the Uno feeds both rails.
"""
import parts as P
from svgkit import WIRE, Svg

LO_PLUS, LO_MINUS = "#a1887f", "#546e7a"
HL = "#ff8f00"


def conn_table(s, x, y, rows, title="Connections", width=330):
    """rows: (colour, from, to). Drawn as a small table with colour swatches."""
    s.text(x, y, title, size=15, weight="700")
    for i, (color, a, b) in enumerate(rows):
        yy = y + 28 + i * 25
        s.rect(x - 6, yy - 12, width, 24, fill="#f7f9fb" if i % 2 else "#ffffff", stroke="#e1e6ec", sw=0.8)
        if color:
            s.line(x + 2, yy, x + 30, yy, stroke=color, sw=5)
        s.text(x + 40, yy, a, size=12.5)
        s.text(x + 40 + width * 0.46, yy, "\u2192 " + b, size=12.5)


def legend_power(s, x, y):
    P.vcc_symbol(s, x + 10, y + 22, "+5V", k=0.9)
    s.text(x + 30, y + 12, "= breadboard + rail (from Uno 5V)", size=12, fill="#444")
    P.gnd_symbol(s, x + 10, y + 36, k=0.9)
    s.text(x + 30, y + 46, "= breadboard - rail (Uno GND)", size=12, fill="#444")


def uno_feed(s, uno):
    """Uno 5V and GND pins feeding the rails, drawn as short wires to the symbols."""
    x5, y5 = uno["5V"]
    xg, yg = uno["GND1"]
    s.wire([(x5, y5), (x5, y5 + 46)], WIRE["5V"])
    P.vcc_symbol(s, x5, y5 + 46, "+5V", k=0.9, up=False)
    s.wire([(xg, yg), (xg, yg + 30), (xg + 30, yg + 30), (xg + 30, yg + 40)], WIRE["GND"])
    P.gnd_symbol(s, xg + 30, yg + 40, k=0.9)


# --------------------------------------------------------------------------- 01 power
def power(out):
    s = Svg(1200, 700)
    s.title("Wiring 1: power (battery only)", "6 x AA -> switch -> Uno DC jack. The Uno makes 5 V and 3.3 V for everything else.")
    red, orange, black = WIRE["5V"], WIRE["3V3"], WIRE["GND"]
    s.box(40, 100, 190, 84, "6 x AA alkaline", ["about 9 V, 2,000 mAh", "holder with DC plug"], fill="#eeeeee")
    s.box(290, 112, 130, 60, "ON/OFF switch", ["in the + wire"], fill="#eeeeee")
    s.box(480, 90, 270, 130, "Arduino Uno", ["DC jack (centre +)", "on-board 5 V regulator", "5V pin -> + rail",
                                              "3.3V pin -> AD8232 only"], fill="#d9f0f1", stroke="#00878f")
    s.box(860, 100, 220, 84, "AD8232 module", ["3.3V pin (draws ~0.2 mA)", "2.0-3.5 V part: never 5 V"],
          fill="#fbe3e3", stroke="#c62828")
    s.arrow(230, 142, 290, 142, color=red, sw=3)
    s.text(260, 130, "9 V", size=12, anchor="middle", fill=red, weight="700")
    s.arrow(420, 142, 480, 142, color=red, sw=3)
    s.arrow(750, 142, 860, 142, color=orange, sw=3)
    s.text(805, 128, "3.3 V", size=12, anchor="middle", fill=orange, weight="700")

    # AD8232 ground: its own wire to a Uno GND pin
    s.line(900, 184, 900, 246, stroke=black, sw=3)
    s.line(900, 246, 745, 246, stroke=black, sw=3)
    s.circle(745, 246, 4.5, fill=black)
    s.text(905, 230, "AD8232 GND: own wire to a Uno GND pin", size=11, fill="#333")

    # +5V rail
    s.rect(380, 268, 790, 26, fill="#fdecea", stroke=red, sw=1.2, rx=4)
    s.text(390, 281, "+ rail (5 V)", size=12, fill=red, weight="700")
    s.line(560, 220, 560, 268, stroke=red, sw=3)
    s.circle(560, 281, 4, fill=red)
    s.text(566, 252, "Uno 5V", size=11, fill=red)
    loads = (("ESP32 VIN", ["470 uF from VIN", "to GND, close by", "its 3V3 -> shifter LV"], 420),
             ("Level shifter HV", ["5 V side reference", "LV <- ESP32 3V3"], 590),
             ("OLED VCC", ["about 15 mA"], 790),
             ("Joystick +5V", ["pots + switch"], 920),
             ("Buzzer VCC", ["module, 5 V"], 1050))
    for name, rows, x in loads:
        w = 140 if x < 790 else (120 if x < 1050 else 110)
        s.line(x + w / 2, 294, x + w / 2, 360, stroke=red, sw=3)
        s.circle(x + w / 2, 281, 4, fill=red)
        s.box(x, 360, w, 86, name, rows, fill="#ffffff", size=11, title_size=12)
    s.arrow(560, 420, 590, 420, color=orange, sw=3)

    # GND rail
    s.rect(30, 560, 1140, 26, fill="#eceff1", stroke=black, sw=1.2, rx=4)
    s.text(175, 573, "- rail (GND): ONE common ground", size=12, fill=black, weight="700")
    s.text(30, 604, "The LEDs and the record button also return to this rail.", size=11.5, fill="#555")
    s.line(135, 184, 135, 560, stroke=black, sw=3)
    s.text(127, 380, "battery -", size=11.5, fill="#333", anchor="end")
    s.line(745, 220, 745, 268, stroke=black, sw=3, dash="6 4")
    s.line(745, 294, 745, 560, stroke=black, sw=3, dash="6 4")
    s.text(751, 520, "Uno GND", size=11.5, fill="#333")
    centres = [x + (140 if x < 790 else (120 if x < 1050 else 110)) / 2 for _, _, x in loads]
    for x in [135, 745] + centres:
        s.circle(x, 573, 4, fill=black)
    for x in centres:
        s.line(x, 446, x, 560, stroke=black, sw=2)
    s.note(40, 625, ["Average about 150 mA (Uno 50, ESP32 50-120 with 300 mA Wi-Fi peaks, OLED 15, LEDs + buzzer 40):",
                     "more than 10 hours on 6 x AA. Measure the pack before each demo; below about 7 V, replace the cells."],
           size=12, width=760)
    s.note(820, 625, ["SAFETY: battery power only. Never USB to a laptop", "on its charger while electrodes are on a person."],
           size=12, width=360, fill="#fdecea", stroke="#e57373")
    return s.save(out)


# --------------------------------------------------------------------------- 02 AD8232
def ad8232(out):
    s = Svg(1140, 820)
    s.title("Wiring 2: AD8232 ECG module -> Uno", "Analog ECG on A0, lead-off flags on D7/D8, power from 3.3V only")
    used = {"A0": HL, "3V3": HL, "GND2": HL, "D7": HL, "D8": HL}
    uno = P.draw_uno(s, 60, 220, 1.0, highlight=used)
    ad = P.draw_ad8232(s, 560, 600, 1.2)
    s.jumper(ad["OUTPUT"], uno["A0"], WIRE["ECG"], bend=(110, 50))
    s.jumper(ad["3.3V"], uno["3V3"], WIRE["3V3"], bend=(150, 80))
    s.jumper(ad["GND"], uno["GND2"], WIRE["GND"], bend=(90, 60))
    x, y = ad["LO-"]
    s.wire([(x, y), (x, 172), (uno["D8"][0], 172), uno["D8"]], LO_MINUS)
    x, y = ad["LO+"]
    s.wire([(x, y), (x, 188), (uno["D7"][0], 188), uno["D7"]], LO_PLUS)
    sx, sy = ad["SDN"]
    s.line(sx, sy, sx + 30, sy - 30, stroke="#999", sw=1.2, dash="3 3")
    s.tag(sx + 32, sy - 34, "SDN: not connected", color="#777", size=10.5)
    jx, jy = ad["JACK"]
    s.path(f"M {jx} {jy} C {jx - 40} {jy}, {jx - 40} {jy + 40}, {jx - 70} {jy + 40}", stroke="#555", sw=7)
    for i, (name, color) in enumerate((("RA", "#e53935"), ("LA", "#fdd835"), ("RL", "#43a047"))):
        ty = jy - 10 + i * 30
        s.path(f"M {jx - 70} {jy + 40} C {jx - 100} {jy + 40}, {jx - 100} {ty}, {jx - 140} {ty}", stroke="#555", sw=4)
        s.rect(jx - 178, ty - 11, 40, 22, fill=color, stroke="#00000055", rx=10)
        s.text(jx - 158, ty, name, size=11, anchor="middle", weight="700")
    s.text(jx - 180, jy + 86, "ECG cable to the electrodes", size=11.5, anchor="start", fill="#555")
    s.text(jx - 180, jy + 102, "(see 07_electrode_placement)", size=11.5, anchor="start", fill="#555")
    conn_table(s, 790, 250, [
        (WIRE["ECG"], "AD8232 OUTPUT", "Uno A0"),
        (WIRE["3V3"], "AD8232 3.3V", "Uno 3.3V"),
        (WIRE["GND"], "AD8232 GND", "Uno GND"),
        (LO_PLUS, "AD8232 LO+", "Uno D7"),
        (LO_MINUS, "AD8232 LO-", "Uno D8"),
        (None, "AD8232 SDN", "not connected")])
    s.note(790, 430, ["Keep the OUTPUT wire short and run the", "AD8232 ground straight to a Uno GND pin,",
                      "not via the ESP32 side (less noise).", "3.3V only: 5 V would damage the AD8232."], size=12, width=330)
    return s.save(out)


# --------------------------------------------------------------------------- 03 OLED
def oled(out):
    s = Svg(1140, 800)
    s.title("Wiring 3: OLED display (I2C) -> Uno", "SDA on A4, SCL on A5, power from the 5 V rail")
    uno = P.draw_uno(s, 60, 220, 1.0, highlight={"A4": HL, "A5": HL, "5V": HL, "GND1": HL})
    uno_feed(s, uno)
    o = P.draw_oled(s, 600, 610, 1.1)
    s.jumper(o["SCL"], uno["A5"], WIRE["SCL"], bend=(110, 60))
    s.jumper(o["SDA"], uno["A4"], WIRE["SDA"], bend=(140, 80))
    x, y = o["VCC"]
    s.wire([(x, y), (x, y - 26), (x - 40, y - 26)], WIRE["5V"])
    P.vcc_symbol(s, x - 40, y - 26, "+5V", k=0.9)
    x, y = o["GND"]
    s.wire([(x, y), (x, y - 12), (x - 70, y - 12), (x - 70, y - 4)], WIRE["GND"])
    P.gnd_symbol(s, x - 70, y - 4, k=0.9)
    conn_table(s, 790, 250, [
        (WIRE["SDA"], "OLED SDA", "Uno A4 (SDA)"),
        (WIRE["SCL"], "OLED SCL", "Uno A5 (SCL)"),
        (WIRE["5V"], "OLED VCC", "+5V rail"),
        (WIRE["GND"], "OLED GND", "GND rail")])
    s.note(790, 390, ["Check the pin order printed on your", "module: some have VCC and GND swapped.",
                      "Test with h3_i2c_scanner: expect 0x3C."], size=12, width=330)
    legend_power(s, 790, 480)
    return s.save(out)


# --------------------------------------------------------------------------- 04 button + joystick
def controls(out):
    s = Svg(1140, 890)
    s.title("Wiring 4: record button and joystick -> Uno", "Button on D2 (INT0) with 100 nF; joystick on A1, A2 and D3")
    uno = P.draw_uno(s, 60, 280, 1.0, highlight={"D2": HL, "D3": HL, "A1": HL, "A2": HL, "GND_T": HL})
    # button above the Uno: diagonal legs 1 and 4
    b = P.draw_button(s, 330, 110, 1.0)
    s.text(358, 96, "record button", size=12, anchor="middle", weight="600")
    l1, l4 = b["1"], b["4"]
    gx = 280
    s.wire([l1, (gx, l1[1]), (gx, 250), (uno["GND_T"][0], 250), uno["GND_T"]], WIRE["GND"])
    s.wire([l4, (uno["D2"][0], l4[1]), uno["D2"]], WIRE["BTN"])
    cy = 205
    s.circle(gx, cy, 3.5, fill="#333")
    s.circle(uno["D2"][0], cy, 3.5, fill="#333")
    P.hcap_symbol(s, gx, cy, uno["D2"][0], k=0.9, label=None)
    s.text((gx + uno["D2"][0]) / 2, cy + 22, "100 nF", size=11.5, anchor="middle", weight="600")
    # joystick below the Uno, header on top
    j = P.draw_joystick(s, 330, 690, 1.0, header_top=True)
    s.jumper(j["VRx"], uno["A1"], WIRE["JOY"], bend=(40, 40))
    s.jumper(j["VRy"], uno["A2"], "#26a69a", bend=(40, 40))
    x, y = j["SW"]
    s.wire([(x, y), (x, y - 12), (530, y - 12), (530, 236), (uno["D3"][0], 236), uno["D3"]], WIRE["SW"])
    x, y = j["+5V"]
    s.wire([(x, y), (x, y - 44), (x - 70, y - 44)], WIRE["5V"])
    P.vcc_symbol(s, x - 70, y - 44, "+5V", k=0.9)
    x, y = j["GND"]
    s.wire([(x, y), (x, y - 20), (x - 50, y - 20), (x - 50, y - 12)], WIRE["GND"])
    P.gnd_symbol(s, x - 50, y - 12, k=0.9)
    conn_table(s, 790, 300, [
        (WIRE["BTN"], "Button leg 4", "Uno D2"),
        (WIRE["GND"], "Button leg 1 (diagonal)", "Uno GND"),
        (None, "100 nF capacitor", "across the button"),
        (WIRE["JOY"], "Joystick VRx", "Uno A1"),
        ("#26a69a", "Joystick VRy", "Uno A2"),
        (WIRE["SW"], "Joystick SW", "Uno D3"),
        (WIRE["5V"], "Joystick +5V", "+5V rail"),
        (WIRE["GND"], "Joystick GND", "GND rail")])
    legend_power(s, 790, 530)
    s.note(790, 610, ["D2 and D3 use INPUT_PULLUP: no resistors.", "The joystick is read only in RESULT,",
                      "when ECG sampling has stopped."], size=12, width=330)
    return s.save(out)


# --------------------------------------------------------------------------- 05 LEDs + buzzer
def outputs(out):
    s = Svg(1140, 720)
    s.title("Wiring 5: LEDs and buzzer -> Uno", "Green LED on D4, red LED on D5 (220 ohm each), buzzer module on D6")
    uno = P.draw_uno(s, 60, 320, 1.0, highlight={"D4": HL, "D5": HL, "D6": HL})
    d4, d5, d6 = uno["D4"], uno["D5"], uno["D6"]
    # green chain (D4) and red chain (D5): wire -> resistor -> LED -> GND
    for pin, lane, color, wire_color, name in ((d4, 300, "#43a047", WIRE["GREEN"], "green"),
                                               (d5, 225, "#e53935", WIRE["RED"], "red")):
        s.wire([pin, (pin[0], lane), (560, lane)], wire_color)
        P.draw_resistor(s, 560, lane, 1.0)
        s.text(610, lane - 18, "220 ohm", size=11, anchor="middle", fill="#555")
        P.led_symbol(s, 660, lane, 760, k=1.0, fill=color)
        s.text(710, lane + 22, f"{name} LED", size=11, anchor="middle", fill="#333", weight="600")
        s.text(672, lane - 12, "A", size=9.5, anchor="middle", fill="#555")
        s.text(752, lane - 12, "K", size=9.5, anchor="middle", fill="#555")
        s.line(760, lane, 800, lane, stroke="#333", sw=2)
        P.gnd_symbol(s, 800, lane, k=0.9)
    # buzzer module above, signal from D6
    bz = P.draw_buzzer(s, 600, 40, 1.0)
    io, vcc, gnd = bz["I/O"], bz["VCC"], bz["GND"]
    s.wire([d6, (d6[0], 182), (io[0], 182), io], WIRE["BUZ"])
    s.wire([vcc, (vcc[0], 164), (560, 164), (560, 140)], WIRE["5V"])
    P.vcc_symbol(s, 560, 140, "+5V", k=0.9)
    s.wire([gnd, (gnd[0], 164), (720, 164), (720, 172)], WIRE["GND"])
    P.gnd_symbol(s, 720, 172, k=0.9)
    conn_table(s, 790, 360, [
        (WIRE["GREEN"], "Uno D4", "220 ohm, green LED +"),
        (WIRE["RED"], "Uno D5", "220 ohm, red LED +"),
        (WIRE["GND"], "LED cathodes (-)", "GND rail"),
        (WIRE["BUZ"], "Uno D6", "buzzer I/O (SIG)"),
        (WIRE["5V"], "Buzzer VCC", "+5V rail"),
        (WIRE["GND"], "Buzzer GND", "GND rail")], width=340)
    legend_power(s, 790, 530)
    s.note(790, 600, ["LED long leg (A, +) towards the resistor,", "short leg (K, flat side) to GND."], size=12, width=340)
    return s.save(out)


# --------------------------------------------------------------------------- 06 ESP32 + level shifter
def esp32(out):
    s = Svg(1180, 820)
    s.title("Wiring 6: ESP32 and level shifter -> Uno", "UART: Uno D1/D0 <-> shifter HV1/HV2 | LV1/LV2 <-> ESP32 GPIO16/GPIO17")
    uno = P.draw_uno(s, 60, 400, 1.0, highlight={"D0": HL, "D1": HL})
    ls = P.draw_level_shifter(s, 560, 120, 1.4)
    esp = P.draw_esp32(s, 900, 150, 1.0, highlight={"RX2": HL, "TX2": HL, "3V3": HL, "VIN": HL, "L_GND": HL})
    d1, d0 = uno["D1"], uno["D0"]
    s.wire([d1, (d1[0], ls["HV1"][1]), ls["HV1"]], WIRE["TX"])
    s.wire([d0, (d0[0], ls["HV2"][1]), ls["HV2"]], WIRE["RX"])
    x, y = ls["HV"]
    s.wire([(x, y), (x - 30, y), (x - 30, y + 64)], WIRE["5V"])
    P.vcc_symbol(s, x - 30, y + 64, "+5V", k=0.9, up=False)
    x, y = ls["GND_HV"]
    s.wire([(x, y), (x - 14, y), (x - 14, y + 70)], WIRE["GND"])
    P.gnd_symbol(s, x - 14, y + 70, k=0.9)
    rx2, tx2, v33 = esp["RX2"], esp["TX2"], esp["3V3"]
    lane = 1100
    s.wire([ls["LV1"], (760, ls["LV1"][1]), (760, 96), (lane + 40, 96), (lane + 40, rx2[1]), rx2], WIRE["TX"])
    s.wire([ls["LV2"], (776, ls["LV2"][1]), (776, 110), (lane + 24, 110), (lane + 24, tx2[1]), tx2], WIRE["RX"])
    s.wire([ls["LV"], (792, ls["LV"][1]), (792, 124), (lane + 8, 124), (lane + 8, v33[1]), v33], WIRE["3V3"])
    x, y = ls["GND_LV"]
    s.wire([(x, y), (x + 26, y), (x + 26, y + 70)], WIRE["GND"])
    P.gnd_symbol(s, x + 26, y + 70, k=0.9)
    vin, eg = esp["VIN"], esp["L_GND"]
    gx, vx, bottom = 820, 870, vin[1] + 76
    s.wire([eg, (gx, eg[1]), (gx, bottom)], WIRE["GND"])
    P.gnd_symbol(s, gx, bottom, k=0.9)
    s.wire([vin, (vx, vin[1]), (vx, bottom)], WIRE["5V"])
    P.vcc_symbol(s, vx, bottom, "+5V", k=0.9, up=False)
    cy = vin[1] + 38
    s.circle(gx, cy, 3.5, fill="#333")
    s.circle(vx, cy, 3.5, fill="#333")
    P.hcap_symbol(s, gx, cy, vx, k=0.9, polarized=True, plus_right=True)
    s.text(gx - 8, cy, "470 uF", size=11.5, anchor="end", weight="600")
    s.text(gx - 8, cy + 16, "+ to VIN", size=10.5, anchor="end", fill="#555")
    s.text(1000, 520, "USB: programming / debug log only", size=11, anchor="middle", fill="#555")
    conn_table(s, 560, 610, [
        (WIRE["TX"], "Uno D1 (TX)", "HV1 | LV1 -> ESP32 GPIO16 (RX2)"),
        (WIRE["RX"], "Uno D0 (RX)", "HV2 | LV2 <- ESP32 GPIO17 (TX2)"),
        (WIRE["5V"], "Shifter HV, ESP32 VIN", "+5V rail"),
        (WIRE["3V3"], "Shifter LV", "ESP32 3V3"),
        (WIRE["GND"], "Shifter GND x2, ESP32 GND", "GND rail")], width=420)
    s.note(60, 760, ["UNPLUG THE D0 WIRE WHILE UPLOADING TO THE UNO. Don't power the ESP32 from USB and VIN together",
                     "unless your board has a diode between them. Mount the ESP32 at the far end, away from the AD8232."],
           size=12, width=1060, fill="#fdecea", stroke="#e57373")
    return s.save(out)


# --------------------------------------------------------------------------- block diagram
def block_diagram(out):
    s = Svg(1500, 720)
    s.title("WAHHECG system overview", "One 3-second recording: electrodes -> Uno -> ESP32 -> laptop -> result back on the device")
    s.box(30, 130, 150, 90, "Electrodes", ["RA, LA, RL", "chest placement"], fill="#f6dcc3", stroke="#b98a64")
    s.box(230, 130, 170, 90, "AD8232", ["x1100 gain", "0.5-40 Hz filters"], fill="#fbe3e3", stroke="#c62828")
    s.box(460, 100, 300, 160, "Arduino Uno (5 V)", ["Timer1 ISR: A0 at 250 Hz", "5-point moving average (50 Hz)",
                                                      "FSM IDLE/REC/UPLOAD/RESULT", "R peaks, BPM, irregularity"],
          fill="#d9f0f1", stroke="#00878f")
    s.box(820, 140, 130, 80, "Level shifter", ["5 V <-> 3.3 V"], fill="#fbe3e3", stroke="#c62828")
    s.box(1010, 120, 200, 120, "ESP32 (3.3 V)", ["UART2 frame parser", "Wi-Fi + HTTP client", "ACK / RES / ERR"],
          fill="#e3e8ee", stroke="#1e2a32")
    s.rect(1040, 330, 440, 330, fill="#f5f7fa", stroke="#8a96a3", sw=1.4, rx=10)
    s.text(1180, 352, "Laptop on the same 2.4 GHz hotspot", size=14, weight="700")
    s.box(1060, 375, 190, 80, "Flask API :5000", ["POST /api/records", "API key, validation"], fill="#ffffff")
    s.box(1270, 375, 190, 80, "classifier.py", ["signal-quality rules", "+ 1D CNN (NumPy)"], fill="#ffffff")
    s.box(1060, 480, 190, 70, "SQLite ecg.db", ["random 4-digit ID"], fill="#ffffff")
    s.box(1270, 480, 190, 70, "Streamlit :8501", ["viewer by sample ID"], fill="#ffffff")
    s.box(1270, 580, 190, 64, "Phone / browser", ["enter the sample ID"], fill="#ffffff")
    s.text(1150, 610, "training (offline): ml/", size=11.5, anchor="middle", fill="#555")
    s.text(1150, 626, "MIT-BIH -> ecg_cnn.npz", size=11.5, anchor="middle", fill="#555")
    s.arrow(180, 175, 230, 175, sw=2.5)
    s.arrow(400, 175, 460, 175, sw=2.5)
    s.text(430, 160, "0-3.3 V", size=11, anchor="middle", fill="#555")
    s.arrow(760, 165, 820, 165, sw=2.5)
    s.arrow(820, 195, 760, 195, sw=2.5)
    s.arrow(950, 165, 1010, 165, sw=2.5)
    s.arrow(1010, 195, 950, 195, sw=2.5)
    s.text(885, 120, "UART 38400 8N1", size=11.5, anchor="middle", fill="#333", weight="600")
    s.text(885, 245, "759-byte frame ->", size=11, anchor="middle", fill="#555")
    s.text(885, 261, "<- ACK, RES, ERR, WIFI", size=11, anchor="middle", fill="#555")
    s.line(1100, 240, 1100, 372, stroke="#1e66d0", sw=2.5, dash="7 5")
    s.arrow(1100, 360, 1100, 375, color="#1e66d0", sw=2.5)
    s.line(1130, 375, 1130, 252, stroke="#1e66d0", sw=2.5, dash="7 5")
    s.arrow(1130, 262, 1130, 242, color="#1e66d0", sw=2.5)
    s.text(1145, 282, "Wi-Fi HTTP POST: JSON with 750 samples (down)", size=11.5, fill="#1e66d0", weight="600")
    s.text(1145, 300, "201 reply {id, label, code, bpm} (up)", size=11.5, fill="#1e66d0", weight="600")
    s.arrow(1250, 415, 1270, 415, sw=2)
    s.arrow(1155, 455, 1155, 480, sw=2)
    s.arrow(1250, 515, 1270, 515, sw=2)
    s.arrow(1365, 550, 1365, 580, sw=2)
    peripherals = (("OLED 128x64", "I2C A4/A5"), ("Joystick", "A1, A2, D3"), ("Record button", "D2 (INT0)"),
                   ("LEDs + buzzer", "D4, D5, D6"))
    for i, (name, pins) in enumerate(peripherals):
        x = 380 + i * 120
        s.box(x, 340, 110, 64, name, [pins], fill="#ffffff", size=11, title_size=12)
        s.line(x + 55, 340, 500 + i * 73, 260, stroke="#333", sw=1.8)
    s.box(60, 300, 230, 84, "6 x AA battery pack", ["about 9 V -> Uno DC jack", "battery only (safety)"],
          fill="#eeeeee")
    s.arrow(290, 320, 460, 245, color=WIRE["5V"], sw=2.5)
    s.text(60, 470, "Device result (OLED): ID, BPM, label; green LED = normal; red LED + 3 beeps = abnormal;",
           size=12.5, fill="#333")
    s.text(60, 490, "no LED + \"Re-record\" = poor signal. Without Wi-Fi the Uno shows its own result, marked OFFLINE.",
           size=12.5, fill="#333")
    s.text(60, 530, "Labels: NORMAL (0) | BRADYCARDIA, TACHYCARDIA, IRREGULAR, ECTOPIC_BEATS (1) | POOR_SIGNAL (2)",
           size=12.5, fill="#333", weight="600")
    s.note(60, 570, ["Student project. Not a medical device."], size=12.5, fill="#fdecea", stroke="#e57373")
    return s.save(out)


# --------------------------------------------------------------------------- circuit diagram
def circuit_diagram(out):
    s = Svg(1700, 1050)
    s.title("WAHHECG final circuit diagram", "Arduino Uno + AD8232 + OLED + joystick + button + LEDs + buzzer + level shifter + ESP32, battery powered")
    s.raw('<g transform="translate(0,-150)">')
    teal = "#00878f"

    def pin_left(x, y, label, stub=22, color="#333"):
        s.line(x - stub, y, x, y, stroke=color, sw=2)
        s.text(x + 6, y, label, size=12, fill="#ffffff", weight="600")
        return (x - stub, y)

    def pin_right(x, y, label, stub=22, color="#333"):
        s.line(x, y, x + stub, y, stroke=color, sw=2)
        s.text(x - 6, y, label, size=12, fill="#ffffff", anchor="end", weight="600")
        return (x + stub, y)

    def pin_bottom(x, y, label, stub=22):
        s.line(x, y, x, y + stub, stroke="#333", sw=2)
        s.text(x, y - 8, label, size=11.5, fill="#ffffff", anchor="start", rotate=-90, weight="600")
        return (x, y + stub)

    def net(pts, color, label=None, at=None):
        s.wire(pts, color, sw=2.6, dots=False, radius=6)
        if label and at:
            s.tag(at[0], at[1], label, color=color, size=10.5)

    def dot(x, y, color="#333"):
        s.circle(x, y, 4, fill=color)

    # ---- Arduino Uno block
    ux, uy, uw, uh = 640, 250, 250, 640
    s.rect(ux, uy, uw, uh, fill=teal, stroke="#005c63", sw=2, rx=10)
    s.text(ux + uw / 2, uy + 26, "Arduino Uno R3", size=17, anchor="middle", fill="#ffffff", weight="700")
    s.text(ux + uw / 2, uy + 46, "ATmega328P, 5 V", size=12, anchor="middle", fill="#d9f0f1")
    U = {}
    for name, y in (("DC", 340), ("3V3", 430), ("A0", 490), ("D7", 550), ("D8", 610), ("5V", 720), ("GND", 790)):
        label = {"DC": "DC jack (VIN)", "3V3": "3.3V", "5V": "5V", "GND": "GND"}.get(name, name)
        U[name] = pin_left(ux, y, label)
    for name, y in (("D1", 310), ("D0", 360), ("D2", 520), ("D4", 640), ("D5", 720), ("D6", 800)):
        label = {"D1": "D1 / TX", "D0": "D0 / RX", "D2": "D2 / INT0"}.get(name, name)
        U[name] = pin_right(ux + uw, y, label)
    for name, x in (("A5", 680), ("A4", 720), ("A1", 770), ("A2", 805), ("D3", 840)):
        label = {"A5": "A5 / SCL", "A4": "A4 / SDA"}.get(name, name)
        U[name] = pin_bottom(x, uy + uh, label)

    # ---- power: battery, switch, DC jack
    bx = 150
    P.battery_symbol(s, bx, 300, 410, k=1.0, label="6 x AA (about 9 V)")
    net([(bx, 300), (bx, 280), (230, 280)], WIRE["BAT"])
    P.switch_symbol(s, 230, 280, 330, k=1.0, label="ON/OFF")
    net([(330, 280), (560, 280), (560, U["DC"][1]), U["DC"]], WIRE["BAT"])
    s.text(450, 266, "centre + of the DC plug", size=11, anchor="middle", fill="#555")
    net([(bx, 410), (bx, 430)], WIRE["GND"])
    P.gnd_symbol(s, bx, 430)

    # ---- AD8232 block (left)
    ax, ay, aw, ah = 330, 400, 190, 250
    s.rect(ax, ay, aw, ah, fill="#c62828", stroke="#7f1414", sw=2, rx=8)
    s.text(ax + aw / 2, ay + 22, "AD8232 module", size=15, anchor="middle", fill="#fff", weight="700")
    A = {}
    for name, y in (("3.3V", 430), ("OUTPUT", 490), ("LO+", 550), ("LO-", 610)):
        A[name] = pin_right(ax + aw, y, name)
    net([A["3.3V"], U["3V3"]], WIRE["3V3"])
    net([A["OUTPUT"], U["A0"]], WIRE["ECG"])
    net([A["LO+"], U["D7"]], LO_PLUS)
    net([A["LO-"], U["D8"]], LO_MINUS)
    s.line(ax + 50, ay + ah, ax + 50, ay + ah + 26, stroke="#333", sw=2)
    s.text(ax + 50, ay + ah - 10, "GND", size=11.5, fill="#fff", anchor="middle", weight="600")
    P.gnd_symbol(s, ax + 50, ay + ah + 26)
    s.line(ax + 140, ay + ah, ax + 140, ay + ah + 22, stroke="#999", sw=2, dash="3 3")
    s.text(ax + 140, ay + ah - 10, "SDN", size=11.5, fill="#fff", anchor="middle", weight="600")
    s.text(ax + 140, ay + ah + 36, "not connected", size=10.5, anchor="middle", fill="#777")
    s.line(ax - 22, 525, ax, 525, stroke="#333", sw=2)
    s.text(ax + 8, 525, "3.5 mm jack", size=11.5, fill="#fff", weight="600")
    s.path(f"M {ax - 22} 525 C {ax - 60} 525, {ax - 60} 525, {ax - 80} 525", stroke="#555", sw=6)
    for i, (name, color) in enumerate((("RA", "#e53935"), ("LA", "#fdd835"), ("RL", "#43a047"))):
        ty = 485 + i * 40
        s.path(f"M {ax - 80} 525 C {ax - 110} 525, {ax - 110} {ty}, {ax - 140} {ty}", stroke="#555", sw=3.5)
        s.circle(ax - 156, ty, 14, fill="#f4f1ea", stroke="#9e9e9e", sw=2)
        s.circle(ax - 156, ty, 7, fill=color, stroke="#333", sw=1)
        s.text(ax - 178, ty, name, size=12, anchor="end", weight="700")
    s.text(ax - 160, 620, "electrodes", size=11.5, anchor="middle", fill="#555")

    # ---- Uno 5V and GND to the rails
    net([U["5V"], (575, 720), (575, 690)], WIRE["5V"])
    P.vcc_symbol(s, 575, 690, "+5V rail", k=1.0)
    net([U["GND"], (575, 790), (575, 806)], WIRE["GND"])
    P.gnd_symbol(s, 575, 806)

    # ---- OLED (below the Uno, left)
    ox, oy, ow, oh = 600, 960, 150, 120
    s.rect(ox, oy, ow, oh, fill="#1556b8", stroke="#0d3a7a", sw=2, rx=8)
    s.text(ox + ow / 2, oy + oh - 30, "OLED SSD1306", size=13, anchor="middle", fill="#fff", weight="700")
    s.text(ox + ow / 2, oy + oh - 13, "I2C 0x3C", size=10.5, anchor="middle", fill="#d0e0ff")
    for name, x in (("SCL", 680), ("SDA", 720)):
        s.text(x, oy + 14, name, size=11, anchor="middle", fill="#fff", weight="600")
    net([U["A5"], (680, oy)], WIRE["SCL"])
    net([U["A4"], (720, oy)], WIRE["SDA"])
    for name, y in (("VCC", oy + 30), ("GND", oy + 62)):
        s.line(ox - 22, y, ox, y, stroke="#333", sw=2)
        s.text(ox + 6, y, name, size=11, fill="#fff", weight="600")
    net([(ox - 22, oy + 30), (ox - 40, oy + 30), (ox - 40, oy + 10)], WIRE["5V"])
    P.vcc_symbol(s, ox - 40, oy + 10, "+5V", k=0.9)
    net([(ox - 22, oy + 62), (ox - 40, oy + 62), (ox - 40, oy + 76)], WIRE["GND"])
    P.gnd_symbol(s, ox - 40, oy + 76, k=0.9)

    # ---- joystick (below the Uno, right)
    jx, jy, jw, jh = 755, 960, 135, 110
    s.rect(jx, jy, jw, jh, fill=P.PCB_DARK, stroke="#000", sw=2, rx=8)
    s.text(jx + jw / 2, jy + jh - 20, "Joystick KY-023", size=12.5, anchor="middle", fill="#fff", weight="700")
    for name, x in (("VRx", 770), ("VRy", 805), ("SW", 840)):
        s.text(x, jy + 14, name, size=10.5, anchor="middle", fill="#fff", weight="600")
    net([U["A1"], (770, jy)], WIRE["JOY"])
    net([U["A2"], (805, jy)], "#26a69a")
    net([U["D3"], (840, jy)], WIRE["SW"])
    for name, y in (("+5V", jy + 30), ("GND", jy + 62)):
        s.line(jx + jw, y, jx + jw + 22, y, stroke="#333", sw=2)
        s.text(jx + jw - 6, y, name, size=11, fill="#fff", anchor="end", weight="600")
    net([(jx + jw + 22, jy + 30), (jx + jw + 40, jy + 30), (jx + jw + 40, jy + 10)], WIRE["5V"])
    P.vcc_symbol(s, jx + jw + 40, jy + 10, "+5V", k=0.9)
    net([(jx + jw + 22, jy + 62), (jx + jw + 40, jy + 62), (jx + jw + 40, jy + 76)], WIRE["GND"])
    P.gnd_symbol(s, jx + jw + 40, jy + 76, k=0.9)

    # ---- record button with 100 nF (right)
    by = U["D2"][1]
    net([U["D2"], (1000, by)], WIRE["BTN"])
    P.pushbutton_symbol(s, 1000, by, 1080, k=1.0, label=None)
    s.text(1040, by - 32, "record button", size=11.5, anchor="middle", weight="600")
    net([(1080, by), (1140, by), (1140, by + 8)], WIRE["GND"])
    P.gnd_symbol(s, 1140, by + 8)
    dot(985, by, WIRE["BTN"])
    dot(1110, by, WIRE["GND"])
    net([(985, by), (985, by + 46)], WIRE["BTN"])
    net([(1110, by), (1110, by + 46)], WIRE["GND"])
    P.hcap_symbol(s, 985, by + 46, 1110, k=1.0, label="100 nF")

    # ---- LEDs
    for pin, color, wcol, name in ((U["D4"], "#43a047", WIRE["GREEN"], "green LED"),
                                   (U["D5"], "#e53935", WIRE["RED"], "red LED")):
        y = pin[1]
        net([pin, (940, y)], wcol)
        P.resistor_symbol(s, 940, y, 1040, k=1.0, label="220 ohm")
        P.led_symbol(s, 1040, y, 1130, k=1.0, fill=color, label=name)
        net([(1130, y), (1160, y), (1160, y + 8)], WIRE["GND"])
        P.gnd_symbol(s, 1160, y + 8)

    # ---- buzzer module
    zx, zy = 1000, 765
    s.rect(zx, zy, 150, 70, fill="#1556b8", stroke="#0d3a7a", sw=2, rx=8)
    s.text(zx + 75, zy + 48, "active buzzer", size=12.5, anchor="middle", fill="#fff", weight="700")
    s.text(zx + 8, U["D6"][1], "I/O", size=11, fill="#fff", weight="600")
    net([U["D6"], (zx, U["D6"][1])], WIRE["BUZ"])
    s.line(zx + 150, zy + 18, zx + 172, zy + 18, stroke="#333", sw=2)
    s.text(zx + 144, zy + 18, "VCC", size=11, fill="#fff", anchor="end", weight="600")
    s.line(zx + 150, zy + 52, zx + 172, zy + 52, stroke="#333", sw=2)
    s.text(zx + 144, zy + 52, "GND", size=11, fill="#fff", anchor="end", weight="600")
    net([(zx + 172, zy + 18), (zx + 190, zy + 18), (zx + 190, zy)], WIRE["5V"])
    P.vcc_symbol(s, zx + 190, zy, "+5V", k=0.9)
    net([(zx + 172, zy + 52), (zx + 190, zy + 52), (zx + 190, zy + 70)], WIRE["GND"])
    P.gnd_symbol(s, zx + 190, zy + 70, k=0.9)

    # ---- level shifter
    lx, ly, lw, lh = 1000, 250, 150, 218
    s.rect(lx, ly, lw, lh, fill="#c62828", stroke="#7f1414", sw=2, rx=8)
    s.text(lx + lw / 2, ly + lh - 30, "level shifter", size=12.5, anchor="middle", fill="#fff", weight="700")
    s.text(lx + lw / 2, ly + lh - 14, "BSS138", size=10.5, anchor="middle", fill="#ffd6d6")
    L = {}
    for name, y in (("HV", 280), ("HV1", 310), ("HV2", 360), ("GNDH", 410)):
        L[name] = (lx - 22, y)
        s.line(lx - 22, y, lx, y, stroke="#333", sw=2)
        s.text(lx + 6, y, "GND" if name == "GNDH" else name, size=11, fill="#fff", weight="600")
    for name, y in (("LV", 280), ("LV1", 310), ("LV2", 360), ("GNDL", 410)):
        L[name] = (lx + lw + 22, y)
        s.line(lx + lw, y, lx + lw + 22, y, stroke="#333", sw=2)
        s.text(lx + lw - 6, y, "GND" if name == "GNDL" else name, size=11, fill="#fff", anchor="end", weight="600")
    net([U["D1"], L["HV1"]], WIRE["TX"])
    net([L["HV2"], U["D0"]], WIRE["RX"])
    net([L["HV"], (960, 280), (960, 262)], WIRE["5V"])
    P.vcc_symbol(s, 960, 262, "+5V", k=0.9)
    net([L["GNDH"], (960, 410), (960, 424)], WIRE["GND"])
    P.gnd_symbol(s, 960, 424, k=0.9)

    # ---- ESP32
    ex, ey, ew, eh = 1330, 240, 200, 330
    s.rect(ex, ey, ew, eh, fill=P.PCB_DARK, stroke="#000", sw=2, rx=10)
    s.text(ex + ew / 2, ey + eh - 52, "ESP32 DevKit V1", size=14, anchor="middle", fill="#fff", weight="700")
    s.text(ex + ew / 2, ey + eh - 34, "ESP32-WROOM-32, 3.3 V", size=10.5, anchor="middle", fill="#cfd8dc")
    s.text(ex + ew / 2, ey + eh - 16, "USB: programming / debug only", size=10.5, anchor="middle", fill="#cfd8dc")
    E = {}
    for name, y in (("3V3", 280), ("GPIO16", 310), ("GPIO17", 360), ("GND", 440), ("VIN", 500)):
        E[name] = (ex - 22, y)
        s.line(ex - 22, y, ex, y, stroke="#333", sw=2)
        label = {"GPIO16": "GPIO16 (RX2)", "GPIO17": "GPIO17 (TX2)"}.get(name, name)
        s.text(ex + 6, y, label, size=11, fill="#fff", weight="600")
    net([E["3V3"], L["LV"]], WIRE["3V3"])
    net([L["LV1"], E["GPIO16"]], WIRE["TX"])
    net([E["GPIO17"], L["LV2"]], WIRE["RX"])
    net([L["GNDL"], (1200, 410), (1200, 424)], WIRE["GND"])
    P.gnd_symbol(s, 1200, 424, k=0.9)
    net([E["GND"], (1290, 440), (1290, 456)], WIRE["GND"])
    P.gnd_symbol(s, 1290, 456, k=0.9)
    net([E["VIN"], (1220, 500), (1220, 482)], WIRE["5V"])
    P.vcc_symbol(s, 1220, 482, "+5V", k=0.9)
    dot(1260, 500, WIRE["5V"])
    net([(1260, 500), (1260, 520)], WIRE["5V"])
    P.cap_symbol(s, 1260, 520, 570, k=1.0, label="470 uF", polarized=True)
    P.gnd_symbol(s, 1260, 570, k=0.9)

    # ---- notes and legend
    s.note(40, 700, ["+5V symbols: all connect to the Uno 5V pin", "(breadboard + rail).",
                     "Ground symbols: ONE common ground", "(Uno GND, breadboard - rail, battery -).",
                     "The AD8232 uses the Uno 3.3V pin ONLY.", "Unplug D0 while uploading to the Uno."], size=12.5, width=330)
    s.note(40, 880, ["SAFETY: battery power only. No USB to a", "laptop on its charger while electrodes",
                     "are on a person. Not a medical device."], size=12.5, width=330, fill="#fdecea", stroke="#e57373")
    s.legend(1000, 900, [(WIRE["5V"], "+5 V / battery +"), (WIRE["3V3"], "3.3 V"), (WIRE["GND"], "ground"),
                         (WIRE["ECG"], "ECG signal (A0)"), (LO_PLUS, "LO+ (D7)"), (LO_MINUS, "LO- (D8)"),
                         (WIRE["SDA"], "I2C SDA"), (WIRE["SCL"], "I2C SCL")], size=12)
    s.legend(1250, 900, [(WIRE["TX"], "Uno TX -> ESP32 RX2"), (WIRE["RX"], "ESP32 TX2 -> Uno RX"),
                         (WIRE["JOY"], "joystick X"), ("#26a69a", "joystick Y"), (WIRE["SW"], "joystick SW"),
                         (WIRE["BTN"], "record button"), (WIRE["GREEN"], "green LED"), (WIRE["RED"], "red LED"),
                         (WIRE["BUZ"], "buzzer")], size=12, title=" ")
    s.raw("</g>")
    return s.save(out)


ALL = (("01_power", power), ("02_ad8232_to_uno", ad8232), ("03_oled_to_uno", oled),
       ("04_button_joystick_to_uno", controls), ("05_leds_buzzer_to_uno", outputs),
       ("06_esp32_level_shifter", esp32))
