"""Drawings of every module, used by make_images.py.

Each draw_* function draws one part with its top-left corner at (x, y) and returns a dict
of pin name -> (x, y) so wires can be drawn to the exact pin positions.
"""
from svgkit import header_pins

PCB_TEAL, PCB_RED, PCB_BLUE, PCB_DARK = "#00878f", "#c62828", "#1556b8", "#1e2a32"
SILK = "#ffffff"


# --------------------------------------------------------------------------- Arduino Uno R3
UNO_W, UNO_H = 2700, 2100            # board size in mil
UNO_TOP = [("SCL", 840), ("SDA", 940), ("AREF", 1040), ("GND", 1140), ("13", 1240), ("12", 1340),
           ("~11", 1440), ("~10", 1540), ("~9", 1640), ("8", 1740), ("7", 1900), ("~6", 2000),
           ("~5", 2100), ("4", 2200), ("~3", 2300), ("2", 2400), ("TX 1", 2500), ("RX 0", 2600)]
UNO_BOTTOM = [("NC", 1100), ("IOREF", 1200), ("RESET", 1300), ("3.3V", 1400), ("5V", 1500),
              ("GND", 1600), ("GND", 1700), ("VIN", 1800), ("A0", 2000), ("A1", 2100), ("A2", 2200),
              ("A3", 2300), ("A4", 2400), ("A5", 2500)]
# names used by the wiring code
UNO_TOP_KEYS = ["SCL", "SDA", "AREF", "GND_T", "D13", "D12", "D11", "D10", "D9", "D8", "D7", "D6",
                "D5", "D4", "D3", "D2", "D1", "D0"]
UNO_BOTTOM_KEYS = ["NC", "IOREF", "RESET", "3V3", "5V", "GND1", "GND2", "VIN", "A0", "A1", "A2", "A3", "A4", "A5"]


def draw_uno(s, x, y, k=1.0, highlight=None, label_size=None):
    """Arduino Uno R3, USB on the left, digital header on top. 432 x 336 px at k=1."""
    sc = 0.16 * k
    W, H = UNO_W * sc, UNO_H * sc
    P = lambda mx, my: (x + mx * sc, y + (UNO_H - my) * sc)  # noqa: E731
    highlight = highlight or {}
    ls = label_size or 8.0 * k

    s.rect(x, y, W, H, fill=PCB_TEAL, stroke="#005c63", sw=1.5 * k, rx=10 * k)
    for mx, my in ((550, 100), (600, 2000), (2600, 300), (2600, 1400)):
        hx, hy = P(mx, my)
        s.circle(hx, hy, 9 * k, fill="#ffffff", stroke="#b8c7c9", sw=2 * k)
    # USB-B and DC jack on the left edge
    ux, uy = P(-250, 1760)
    s.rect(ux, uy, 700 * sc, 480 * sc, fill="#c9ced3", stroke="#7d868f", sw=1.2 * k, rx=2 * k)
    s.rect(ux + 4 * k, uy + 14 * k, 30 * k, 480 * sc - 28 * k, fill="#9aa3ab")
    s.text(ux + 70 * k, uy + 240 * sc, "USB", size=9 * k, fill="#4a5258", anchor="middle", weight="600")
    jx, jy = P(-70, 520)
    s.rect(jx, jy, 560 * sc, 400 * sc, fill="#222", stroke="#000", sw=1 * k, rx=3 * k)
    s.circle(jx + 14 * k, jy + 200 * sc, 9 * k, fill="#555", stroke="#999", sw=1 * k)
    s.text(jx + 50 * k, jy + 200 * sc, "DC", size=9 * k, fill="#ddd", anchor="middle", weight="600")
    # reset button, LEDs, crystal, voltage regulator
    rx_, ry_ = P(380, 2010)
    s.rect(rx_, ry_, 26 * k, 26 * k, fill="#d9d9d9", stroke="#888", sw=1 * k, rx=2 * k)
    s.circle(rx_ + 13 * k, ry_ + 13 * k, 8 * k, fill="#c62828")
    for i, name in enumerate(("L", "TX", "RX")):
        lx, ly = P(860, 1620 - i * 110)
        s.rect(lx, ly, 16 * k, 8 * k, fill="#ffb300", stroke="#a87400", sw=0.6 * k)
        s.text(lx + 22 * k, ly + 4 * k, name, size=6.5 * k, fill=SILK)
    ox, oy = P(2280, 1660)
    s.rect(ox, oy, 16 * k, 8 * k, fill="#43a047", stroke="#2a6b2d", sw=0.6 * k)
    s.text(ox - 4 * k, oy + 4 * k, "ON", size=6.5 * k, fill=SILK, anchor="end")
    cx, cy = P(820, 1050)
    s.rect(cx, cy, 50 * k, 20 * k, fill="#d7dbdf", stroke="#8b949c", sw=1 * k, rx=9 * k)
    vx, vy = P(150, 850)
    s.rect(vx, vy, 34 * k, 40 * k, fill="#2b2b2b", rx=2 * k)
    # ATmega328P (DIP-28)
    ax, ay = P(1150, 820)
    aw, ah = 1400 * sc, 330 * sc
    for i in range(14):
        px = ax + (50 + i * 100) * sc
        s.rect(px - 3 * k, ay - 5 * k, 6 * k, 6 * k, fill="#c0c0c0")
        s.rect(px - 3 * k, ay + ah - 1 * k, 6 * k, 6 * k, fill="#c0c0c0")
    s.rect(ax, ay, aw, ah, fill="#1d1d1d", stroke="#000", sw=1 * k, rx=2 * k)
    s.circle(ax, ay + ah / 2, 7 * k, fill=PCB_TEAL)
    s.text(ax + aw / 2, ay + ah / 2, "ATMEGA328P", size=10 * k, fill="#cfcfcf", anchor="middle", weight="600")
    # ICSP
    header_pins(s, [P(2500 + c * 100, 1000 + r * 100) for r in range(3) for c in range(2)], pin=5.2 * k)
    # logo
    lx, ly = P(1650, 1330)
    s.text(lx, ly, "UNO", size=34 * k, fill=SILK, anchor="middle", weight="700")
    s.text(lx, ly + 28 * k, "ARDUINO", size=12 * k, fill=SILK, anchor="middle", weight="600")

    pins = {}
    top_pts = [P(mx, 2000) for _, mx in UNO_TOP]
    header_pins(s, top_pts[:10], pin=6 * k)
    header_pins(s, top_pts[10:], pin=6 * k)
    for (label, _), key, (px, py) in zip(UNO_TOP, UNO_TOP_KEYS, top_pts):
        pins[key] = (px, py)
        s.text(px, py + 9 * k, label, size=ls, fill=SILK, anchor="end", rotate=-90, valign="central")
    bot_pts = [P(mx, 100) for _, mx in UNO_BOTTOM]
    header_pins(s, bot_pts[:8], pin=6 * k)
    header_pins(s, bot_pts[8:], pin=6 * k)
    for (label, _), key, (px, py) in zip(UNO_BOTTOM, UNO_BOTTOM_KEYS, bot_pts):
        pins[key] = (px, py)
        s.text(px, py - 9 * k, label, size=ls, fill=SILK, anchor="start", rotate=-90, valign="central")
    s.text(P(1720, 1700)[0], P(1720, 1700)[1], "DIGITAL (PWM ~)", size=8 * k, fill=SILK, anchor="middle")
    s.text(P(1450, 420)[0], P(1450, 420)[1], "POWER", size=8 * k, fill=SILK, anchor="middle")
    s.text(P(2250, 420)[0], P(2250, 420)[1], "ANALOG IN", size=8 * k, fill=SILK, anchor="middle")
    for key, color in highlight.items():
        px, py = pins[key]
        s.circle(px, py, 6.5 * k, stroke=color, sw=2.2 * k)
    pins["DC"] = (jx, jy + 200 * sc)
    pins["USB"] = (ux, uy + 240 * sc)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- AD8232
AD_PINS = ["GND", "3.3V", "OUTPUT", "LO-", "LO+", "SDN"]


def draw_ad8232(s, x, y, k=1.0, highlight=None):
    """Red AD8232 module, 6-pin header on top, 3.5 mm jack on the left. 175 x 140 px."""
    W, H = 175 * k, 140 * k
    s.rect(x, y, W, H, fill=PCB_RED, stroke="#7f1414", sw=1.5 * k, rx=6 * k)
    for hx, hy in ((x + 10 * k, y + 10 * k), (x + W - 10 * k, y + 10 * k),
                   (x + 10 * k, y + H - 10 * k), (x + W - 10 * k, y + H - 10 * k)):
        s.circle(hx, hy, 4.5 * k, fill="#ffffff", stroke="#e3a1a1", sw=1.5 * k)
    pins = {}
    pts = [(x + 47 * k + i * 16 * k, y + 16 * k) for i in range(6)]
    header_pins(s, pts, pin=6 * k)
    for name, (px, py) in zip(AD_PINS, pts):
        pins[name] = (px, py)
        s.text(px, py + 10 * k, name, size=7.2 * k, fill=SILK, anchor="end", rotate=-90)
    # chip and passives
    s.rect(x + 82 * k, y + 72 * k, 26 * k, 26 * k, fill="#1b1b1b", rx=2 * k)
    s.text(x + 95 * k, y + 105 * k, "AD8232", size=7.5 * k, fill=SILK, anchor="middle", weight="600")
    for i in range(4):
        s.rect(x + 120 * k + i * 9 * k, y + 76 * k, 5 * k, 10 * k, fill="#b08d57")
        s.rect(x + 120 * k + i * 9 * k, y + 90 * k, 5 * k, 10 * k, fill="#6d4c41")
    s.circle(x + 150 * k, y + 60 * k, 4 * k, fill="#ff5252", stroke="#ffffff", sw=0.8 * k)
    s.text(x + 150 * k, y + 50 * k, "\u2665", size=9 * k, fill=SILK, anchor="middle")
    # 3.5 mm jack
    s.rect(x - 14 * k, y + 64 * k, 54 * k, 36 * k, fill="#202020", stroke="#000", sw=1 * k, rx=3 * k)
    s.rect(x - 22 * k, y + 70 * k, 10 * k, 24 * k, fill="#2c2c2c", rx=2 * k)
    s.circle(x - 22 * k, y + 82 * k, 5 * k, fill="#777", stroke="#aaa", sw=1 * k)
    pins["JACK"] = (x - 27 * k, y + 82 * k)
    # electrode pads
    for i, name in enumerate(("RA", "LA", "RL")):
        px = x + 70 * k + i * 30 * k
        s.circle(px, y + 124 * k, 6 * k, fill="#d4af37", stroke="#8a6d1f", sw=1 * k)
        s.circle(px, y + 124 * k, 2.4 * k, fill="#7a5c12")
        s.text(px, y + 112 * k, name, size=7 * k, fill=SILK, anchor="middle")
    s.text(x + 14 * k, y + 120 * k, "Heart Rate", size=6.5 * k, fill=SILK)
    s.text(x + 14 * k, y + 129 * k, "Monitor", size=6.5 * k, fill=SILK)
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- OLED
def draw_oled(s, x, y, k=1.0, screen=True, highlight=None):
    """0.96" SSD1306 I2C OLED, 4-pin header on top (GND VCC SCL SDA). 136 x 140 px."""
    W, H = 136 * k, 140 * k
    s.rect(x, y, W, H, fill=PCB_BLUE, stroke="#0d3a7a", sw=1.5 * k, rx=6 * k)
    for hx, hy in ((x + 9 * k, y + 9 * k), (x + W - 9 * k, y + 9 * k),
                   (x + 9 * k, y + H - 9 * k), (x + W - 9 * k, y + H - 9 * k)):
        s.circle(hx, hy, 4.5 * k, fill="#ffffff", stroke="#8fb3e6", sw=1.5 * k)
    pins = {}
    pts = [(x + 44 * k + i * 16 * k, y + 12 * k) for i in range(4)]
    header_pins(s, pts, pin=6 * k)
    for name, (px, py) in zip(("GND", "VCC", "SCL", "SDA"), pts):
        pins[name] = (px, py)
        s.text(px, py + 12 * k, name, size=7 * k, fill=SILK, anchor="middle")
    s.rect(x + 6 * k, y + 30 * k, W - 12 * k, 88 * k, fill="#0b0b0b", stroke="#3a3a3a", sw=1 * k, rx=3 * k)
    s.rect(x + 46 * k, y + 118 * k, 44 * k, 14 * k, fill="#c49a46", rx=2 * k)
    if screen:
        sx, sy, sw_, sh = x + 12 * k, y + 38 * k, W - 24 * k, 56 * k
        c = "#7fd8ff"
        s.text(sx + 1 * k, sy + 5 * k, "READY W:OK LEAD OK", size=6.3 * k, fill=c, family="Consolas, monospace")
        pts = []
        for i in range(56):
            t = i / 56
            beat = (i % 18)
            yv = 0.0
            if beat == 6:
                yv = -0.2
            elif beat == 7:
                yv = 1.0
            elif beat == 8:
                yv = -0.35
            elif beat in (12, 13):
                yv = 0.22
            pts.append((sx + t * sw_, sy + 36 * k - yv * 22 * k))
        s.polyline(pts, stroke=c, sw=1.2 * k)
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- Joystick KY-023
def draw_joystick(s, x, y, k=1.0, highlight=None, header_top=False):
    """KY-023 joystick, 5-pin header on the right edge (175 x 130 px), or turned so the
    header is on the top edge (130 x 175 px) with header_top=True."""
    if header_top:
        W, H = 130 * k, 175 * k
        s.rect(x, y, W, H, fill=PCB_DARK, stroke="#000", sw=1.5 * k, rx=6 * k)
        for hx, hy in ((x + 10 * k, y + 47 * k), (x + W - 10 * k, y + 47 * k),
                       (x + 10 * k, y + H - 10 * k), (x + W - 10 * k, y + H - 10 * k)):
            s.circle(hx, hy, 4.5 * k, fill="#ffffff", stroke="#90a4ae", sw=1.5 * k)
        cx, cy = x + 65 * k, y + 107 * k
        s.rect(cx - 46 * k, cy - 46 * k, 92 * k, 92 * k, fill="#9e9e9e", stroke="#616161", sw=1 * k, rx=4 * k)
        s.circle(cx, cy, 36 * k, fill="#1a1a1a", stroke="#000", sw=1 * k)
        for r in (28, 20, 12):
            s.circle(cx, cy, r * k, stroke="#3a3a3a", sw=1.4 * k)
        pins = {}
        pts = [(x + 33 * k + i * 16 * k, y + 14 * k) for i in range(5)]
        header_pins(s, pts, pin=6 * k)
        for name, (px, py) in zip(("GND", "+5V", "VRx", "VRy", "SW"), pts):
            pins[name] = (px, py)
            s.text(px, py + 10 * k, name, size=7 * k, fill=SILK, anchor="end", rotate=-90)
        for key, color in (highlight or {}).items():
            s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
        pins["_centre"] = (cx, cy)
        pins["_box"] = (x, y, W, H)
        return pins
    W, H = 175 * k, 130 * k
    s.rect(x, y, W, H, fill=PCB_DARK, stroke="#000", sw=1.5 * k, rx=6 * k)
    for hx, hy in ((x + 10 * k, y + 10 * k), (x + 10 * k, y + H - 10 * k),
                   (x + 128 * k, y + 10 * k), (x + 128 * k, y + H - 10 * k)):
        s.circle(hx, hy, 4.5 * k, fill="#ffffff", stroke="#90a4ae", sw=1.5 * k)
    cx, cy = x + 68 * k, y + 65 * k
    s.rect(cx - 46 * k, cy - 46 * k, 92 * k, 92 * k, fill="#9e9e9e", stroke="#616161", sw=1 * k, rx=4 * k)
    s.rect(cx + 40 * k, cy - 14 * k, 10 * k, 28 * k, fill="#757575")
    s.rect(cx - 14 * k, cy + 40 * k, 28 * k, 10 * k, fill="#757575")
    s.circle(cx, cy, 36 * k, fill="#1a1a1a", stroke="#000", sw=1 * k)
    for r in (28, 20, 12):
        s.circle(cx, cy, r * k, stroke="#3a3a3a", sw=1.4 * k)
    s.circle(cx, cy, 5 * k, fill="#2e2e2e")
    pins = {}
    pts = [(x + W - 14 * k, y + 33 * k + i * 16 * k) for i in range(5)]
    header_pins(s, pts, pin=6 * k)
    for name, (px, py) in zip(("GND", "+5V", "VRx", "VRy", "SW"), pts):
        pins[name] = (px, py)
        s.text(px - 9 * k, py, name, size=7.5 * k, fill=SILK, anchor="end")
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_centre"] = (cx, cy)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- ESP32 DevKit V1
ESP_LEFT = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
ESP_RIGHT = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"]


def draw_esp32(s, x, y, k=1.0, highlight=None, label_size=None):
    """ESP32 DevKit V1 (30-pin, DOIT layout), antenna up, USB down. 150 x 330 px."""
    W, H = 150 * k, 330 * k
    ls = label_size or 7.3 * k
    s.rect(x, y, W, H, fill=PCB_DARK, stroke="#000", sw=1.5 * k, rx=6 * k)
    # module: antenna area + shield
    s.rect(x + 28 * k, y + 8 * k, 94 * k, 150 * k, fill="#24384a", stroke="#101a22", sw=1 * k, rx=2 * k)
    ant = [(x + 36 * k, y + 34 * k)]
    for i in range(6):
        xx = x + 40 * k + i * 13 * k
        ant += [(xx, y + 16 * k), (xx + 6 * k, y + 16 * k), (xx + 6 * k, y + 34 * k), (xx + 13 * k, y + 34 * k)]
    s.polyline(ant, stroke="#c9a227", sw=2 * k)
    s.rect(x + 33 * k, y + 46 * k, 84 * k, 104 * k, fill="#cfd3d6", stroke="#8c9297", sw=1 * k, rx=2 * k)
    s.text(x + 75 * k, y + 82 * k, "ESP32-", size=10 * k, fill="#4b5157", anchor="middle", weight="700")
    s.text(x + 75 * k, y + 96 * k, "WROOM-32", size=10 * k, fill="#4b5157", anchor="middle", weight="700")
    s.text(x + 75 * k, y + 116 * k, "Wi-Fi + BT", size=7.5 * k, fill="#4b5157", anchor="middle")
    # regulator, USB chip, buttons, USB connector
    s.rect(x + 50 * k, y + 180 * k, 26 * k, 18 * k, fill="#1b1b1b", rx=1 * k)
    s.rect(x + 82 * k, y + 214 * k, 22 * k, 22 * k, fill="#1b1b1b", rx=1 * k)
    for bx, name in ((x + 42 * k, "EN"), (x + 96 * k, "BOOT")):
        s.rect(bx, y + 262 * k, 16 * k, 16 * k, fill="#d0d0d0", stroke="#777", sw=0.8 * k, rx=1 * k)
        s.circle(bx + 8 * k, y + 270 * k, 4.5 * k, fill="#3a3a3a")
        s.text(bx + 8 * k, y + 286 * k, name, size=6.5 * k, fill=SILK, anchor="middle")
    s.rect(x + 57 * k, y + 300 * k, 36 * k, 36 * k, fill="#c9ced3", stroke="#7d868f", sw=1 * k, rx=2 * k)
    s.text(x + 75 * k, y + 318 * k, "USB", size=7 * k, fill="#4a5258", anchor="middle", weight="600")
    pins = {}
    left = [(x + 12 * k, y + 70 * k + i * 16 * k) for i in range(15)]
    right = [(x + W - 12 * k, y + 70 * k + i * 16 * k) for i in range(15)]
    header_pins(s, left, pin=6 * k)
    header_pins(s, right, pin=6 * k)
    for name, (px, py) in zip(ESP_LEFT, left):
        pins["L_" + name if name == "GND" else name] = (px, py)
        s.text(px + 8 * k, py, name, size=ls, fill=SILK)
    for name, (px, py) in zip(ESP_RIGHT, right):
        pins["R_" + name if name == "GND" else name] = (px, py)
        s.text(px - 8 * k, py, name, size=ls, fill=SILK, anchor="end")
    pins["GPIO16"], pins["GPIO17"] = pins["RX2"], pins["TX2"]
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_usb"] = (x + 75 * k, y + 336 * k)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- level shifter
def draw_level_shifter(s, x, y, k=1.0, highlight=None):
    """4-channel BSS138 shifter: HV pins on the left, LV pins on the right. 110 x 120 px."""
    W, H = 110 * k, 120 * k
    s.rect(x, y, W, H, fill="#c62828", stroke="#7f1414", sw=1.5 * k, rx=5 * k)
    pins = {}
    names = ["1", "2", "", "GND", "3", "4"]
    left = [(x + 11 * k, y + 20 * k + i * 16 * k) for i in range(6)]
    right = [(x + W - 11 * k, y + 20 * k + i * 16 * k) for i in range(6)]
    header_pins(s, left, pin=6 * k)
    header_pins(s, right, pin=6 * k)
    for n, (lx, ly), (rx, ry) in zip(names, left, right):
        hv, lv = ("GND_HV", "GND_LV") if n == "GND" else ("HV" + n, "LV" + n)
        pins[hv], pins[lv] = (lx, ly), (rx, ry)
        s.text(lx + 9 * k, ly, "GND" if n == "GND" else "HV" + n, size=7 * k, fill=SILK)
        s.text(rx - 9 * k, ry, "GND" if n == "GND" else "LV" + n, size=7 * k, fill=SILK, anchor="end")
    for i in range(4):
        my = y + 22 * k + i * 22 * k
        s.rect(x + 48 * k, my, 14 * k, 10 * k, fill="#1b1b1b", rx=1 * k)
        s.rect(x + 50 * k, my + 12 * k, 10 * k, 4 * k, fill="#d9c7a0")
    s.text(x + W / 2, y + H - 9 * k, "BSS138", size=7 * k, fill=SILK, anchor="middle", weight="600")
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- buzzer module
def draw_buzzer(s, x, y, k=1.0, highlight=None):
    """Active buzzer module, 3 pins at the bottom (VCC, I/O, GND). 100 x 120 px."""
    W, H = 100 * k, 120 * k
    s.rect(x, y, W, H, fill=PCB_BLUE, stroke="#0d3a7a", sw=1.5 * k, rx=5 * k)
    cx, cy = x + W / 2, y + 46 * k
    s.circle(cx, cy, 32 * k, fill="#1a1a1a", stroke="#000", sw=1 * k)
    s.circle(cx, cy, 24 * k, stroke="#333", sw=1 * k)
    s.circle(cx, cy, 4 * k, fill="#555")
    s.text(cx + 16 * k, cy - 17 * k, "+", size=10 * k, fill="#bbb", anchor="middle", weight="700")
    s.rect(x + 16 * k, y + 84 * k, 10 * k, 8 * k, fill="#1b1b1b")
    s.rect(x + 70 * k, y + 84 * k, 12 * k, 6 * k, fill="#b08d57")
    pins = {}
    pts = [(x + 34 * k + i * 16 * k, y + H - 12 * k) for i in range(3)]
    header_pins(s, pts, pin=6 * k)
    for name, (px, py) in zip(("VCC", "I/O", "GND"), pts):
        pins[name] = (px, py)
        s.text(px, py - 11 * k, name, size=6.8 * k, fill=SILK, anchor="middle")
    pins["SIG"] = pins["I/O"]
    for key, color in (highlight or {}).items():
        s.circle(*pins[key], 6.5 * k, stroke=color, sw=2.2 * k)
    pins["_box"] = (x, y, W, H)
    return pins


# --------------------------------------------------------------------------- discrete parts
def draw_button(s, x, y, k=1.0):
    """6 x 6 mm tactile switch, top view. Legs at the four corners. 56 x 56 px."""
    W = 56 * k
    for lx, ly in ((x - 8 * k, y + 10 * k), (x - 8 * k, y + W - 14 * k), (x + W, y + 10 * k), (x + W, y + W - 14 * k)):
        s.rect(lx, ly, 8 * k, 4 * k, fill="#b0b0b0", stroke="#777", sw=0.6 * k)
    s.rect(x, y, W, W, fill="#cfd3d6", stroke="#7b8288", sw=1.2 * k, rx=3 * k)
    s.rect(x + 5 * k, y + 5 * k, W - 10 * k, W - 10 * k, fill="#2a2a2a", rx=2 * k)
    s.circle(x + W / 2, y + W / 2, 15 * k, fill="#111", stroke="#555", sw=1.2 * k)
    for cx, cy in ((x + 9 * k, y + 9 * k), (x + W - 9 * k, y + 9 * k), (x + 9 * k, y + W - 9 * k), (x + W - 9 * k, y + W - 9 * k)):
        s.circle(cx, cy, 2.4 * k, fill="#666")
    return {"1": (x - 8 * k, y + 12 * k), "2": (x - 8 * k, y + W - 12 * k),
            "3": (x + W + 8 * k, y + 12 * k), "4": (x + W + 8 * k, y + W - 12 * k)}


def draw_led(s, x, y, color="#e53935", k=1.0, label=None):
    """5 mm LED, side view. Dome at the top, anode (long leg) left. 34 x 110 px."""
    light = {"#e53935": "#ff8a80", "#43a047": "#a5d6a7"}.get(color, "#ffffff")
    s.line(x + 11 * k, y + 52 * k, x + 11 * k, y + 110 * k, stroke="#9e9e9e", sw=2.4 * k)   # anode, long
    s.line(x + 23 * k, y + 52 * k, x + 23 * k, y + 96 * k, stroke="#9e9e9e", sw=2.4 * k)    # cathode, short
    s.path(f"M {x + 3 * k} {y + 50 * k} L {x + 3 * k} {y + 17 * k} A {14 * k} {14 * k} 0 0 1 {x + 31 * k} {y + 17 * k} "
           f"L {x + 31 * k} {y + 50 * k} Z", fill=color, stroke="#00000055", sw=1 * k, opacity=0.92)
    s.rect(x, y + 46 * k, 34 * k, 7 * k, fill=color, stroke="#00000055", sw=1 * k)
    s.rect(x + 30 * k, y + 46 * k, 4 * k, 7 * k, fill="#ffffff", opacity=0.55)              # flat side = cathode
    s.ellipse(x + 11 * k, y + 20 * k, 4 * k, 9 * k, fill=light, opacity=0.6)
    if label:
        s.text(x + 17 * k, y - 10 * k, label, size=10 * k, anchor="middle", weight="600")
    return {"A": (x + 11 * k, y + 110 * k), "K": (x + 23 * k, y + 96 * k)}


def draw_resistor(s, x, y, k=1.0, bands=("#d32f2f", "#d32f2f", "#6d4c41", "#c9a227"), vertical=False):
    """Axial resistor, 100 px long including leads. Returns pins '1' and '2'."""
    if vertical:
        s.line(x, y, x, y + 100 * k, stroke="#9e9e9e", sw=2.2 * k)
        s.rect(x - 8 * k, y + 25 * k, 16 * k, 50 * k, fill="#e8d3a2", stroke="#b39257", sw=1 * k, rx=6 * k)
        for i, c in enumerate(bands):
            s.rect(x - 8 * k, y + (32 + i * 9 + (6 if i == 3 else 0)) * k, 16 * k, 4.5 * k, fill=c)
        return {"1": (x, y), "2": (x, y + 100 * k)}
    s.line(x, y, x + 100 * k, y, stroke="#9e9e9e", sw=2.2 * k)
    s.rect(x + 25 * k, y - 8 * k, 50 * k, 16 * k, fill="#e8d3a2", stroke="#b39257", sw=1 * k, rx=6 * k)
    for i, c in enumerate(bands):
        s.rect(x + (32 + i * 9 + (6 if i == 3 else 0)) * k, y - 8 * k, 4.5 * k, 16 * k, fill=c)
    return {"1": (x, y), "2": (x + 100 * k, y)}


def draw_ceramic_cap(s, x, y, k=1.0, text="104"):
    """Disc capacitor, leads pointing down. 40 x 90 px."""
    s.line(x + 12 * k, y + 34 * k, x + 12 * k, y + 90 * k, stroke="#9e9e9e", sw=2 * k)
    s.line(x + 28 * k, y + 34 * k, x + 28 * k, y + 90 * k, stroke="#9e9e9e", sw=2 * k)
    s.ellipse(x + 20 * k, y + 20 * k, 20 * k, 19 * k, fill="#f2a33a", stroke="#b56d12", sw=1.2 * k)
    s.text(x + 20 * k, y + 20 * k, text, size=10 * k, fill="#5a3200", anchor="middle", weight="700")
    return {"1": (x + 12 * k, y + 90 * k), "2": (x + 28 * k, y + 90 * k)}


def draw_electrolytic(s, x, y, k=1.0, text="470\u00b5F"):
    """Radial electrolytic capacitor, stripe = negative lead. 44 x 120 px."""
    s.line(x + 14 * k, y + 76 * k, x + 14 * k, y + 120 * k, stroke="#9e9e9e", sw=2.2 * k)   # + (long)
    s.line(x + 30 * k, y + 76 * k, x + 30 * k, y + 108 * k, stroke="#9e9e9e", sw=2.2 * k)   # -
    s.rect(x, y, 44 * k, 78 * k, fill="#1f3f8f", stroke="#0e2357", sw=1.2 * k, rx=6 * k)
    s.rect(x + 28 * k, y + 2 * k, 13 * k, 74 * k, fill="#9fb4e8")
    for i in range(4):
        s.text(x + 34.5 * k, y + (14 + i * 17) * k, "\u2212", size=10 * k, fill="#0e2357", anchor="middle", weight="700")
    s.text(x + 13 * k, y + 39 * k, text, size=7 * k, fill="#ffffff", anchor="middle", rotate=-90, weight="600")
    s.ellipse(x + 22 * k, y + 2 * k, 20 * k, 3 * k, fill="#b0b8c0")
    return {"+": (x + 14 * k, y + 120 * k), "-": (x + 30 * k, y + 108 * k)}


def draw_aa(s, x, y, k=1.0, w=110, h=30):
    """AA cell lying down, + on the right."""
    s.rect(x, y, w * k, h * k, fill="#2f2f2f", stroke="#111", sw=1 * k, rx=4 * k)
    s.rect(x + w * 0.62 * k, y, w * 0.38 * k, h * k, fill="#d4a017", rx=4 * k)
    s.rect(x + w * k, y + h * 0.3 * k, 5 * k, h * 0.4 * k, fill="#bdbdbd", rx=1 * k)
    s.text(x + w * 0.31 * k, y + h * 0.5 * k, "1.5V AA", size=8.5 * k, fill="#f5f5f5", anchor="middle", weight="600")
    s.text(x + w * 0.85 * k, y + h * 0.5 * k, "+", size=12 * k, fill="#3a2a00", anchor="middle", weight="700")


def draw_battery_holder(s, x, y, k=1.0, switch=True):
    """6 x AA holder (two rows of three), wires to a DC plug on the right. Returns plug pins."""
    W, H = 300 * k, 120 * k
    s.rect(x, y, W, H, fill="#1c1c1c", stroke="#000", sw=1.5 * k, rx=6 * k)
    for row in range(2):
        for col in range(3):
            draw_aa(s, x + 12 * k + col * 92 * k, y + 16 * k + row * 50 * k, k=k * 0.8)
    if switch:
        s.rect(x + W - 46 * k, y - 14 * k, 34 * k, 14 * k, fill="#424242", stroke="#000", sw=1 * k, rx=2 * k)
        s.rect(x + W - 40 * k, y - 11 * k, 12 * k, 8 * k, fill="#9e9e9e")
        s.text(x + W - 29 * k, y - 24 * k, "ON/OFF", size=8 * k, fill="#333", anchor="middle")
    # wires to the plug
    s.path(f"M {x + W} {y + 50 * k} C {x + W + 50 * k} {y + 50 * k}, {x + W + 40 * k} {y + 70 * k}, {x + W + 80 * k} {y + 70 * k}",
           stroke="#d32f2f", sw=3.5 * k)
    s.path(f"M {x + W} {y + 66 * k} C {x + W + 40 * k} {y + 66 * k}, {x + W + 40 * k} {y + 78 * k}, {x + W + 80 * k} {y + 78 * k}",
           stroke="#212121", sw=3.5 * k)
    px = x + W + 80 * k
    s.rect(px, y + 62 * k, 26 * k, 24 * k, fill="#2b2b2b", stroke="#000", sw=1 * k, rx=3 * k)
    s.rect(px + 26 * k, y + 66 * k, 36 * k, 16 * k, fill="#bdbdbd", stroke="#7d7d7d", sw=1 * k, rx=2 * k)
    return {"PLUG": (px + 62 * k, y + 74 * k), "_box": (x, y, W, H)}


def draw_rocker(s, x, y, k=1.0):
    """Rocker switch, front view, with the two solder tabs below. 70 x 80 px."""
    s.rect(x, y, 70 * k, 46 * k, fill="#2b2b2b", stroke="#000", sw=1.5 * k, rx=4 * k)
    s.polygon([(x + 8 * k, y + 8 * k), (x + 62 * k, y + 4 * k), (x + 62 * k, y + 42 * k), (x + 8 * k, y + 38 * k)],
              fill="#424242", stroke="#111", sw=1 * k)
    s.text(x + 22 * k, y + 23 * k, "I", size=14 * k, fill="#eeeeee", anchor="middle", weight="700")
    s.circle(x + 48 * k, y + 23 * k, 7 * k, stroke="#eeeeee", sw=2 * k)
    s.rect(x + 16 * k, y + 46 * k, 8 * k, 26 * k, fill="#c0c0c0", stroke="#888", sw=0.8 * k)
    s.rect(x + 46 * k, y + 46 * k, 8 * k, 26 * k, fill="#c0c0c0", stroke="#888", sw=0.8 * k)
    return {"1": (x + 20 * k, y + 72 * k), "2": (x + 50 * k, y + 72 * k)}


# --------------------------------------------------------------------------- schematic symbols
def gnd_symbol(s, x, y, k=1.0, color="#212121"):
    s.line(x, y, x, y + 10 * k, stroke=color, sw=2 * k)
    for i, w in enumerate((14, 9, 4)):
        s.line(x - w * k, y + (10 + i * 4) * k, x + w * k, y + (10 + i * 4) * k, stroke=color, sw=2 * k)


def vcc_symbol(s, x, y, label="+5V", k=1.0, color="#d32f2f", up=True):
    d = -1 if up else 1
    s.line(x, y, x, y + d * 12 * k, stroke=color, sw=2 * k)
    s.line(x - 10 * k, y + d * 12 * k, x + 10 * k, y + d * 12 * k, stroke=color, sw=2.6 * k)
    s.text(x, y + d * 22 * k, label, size=11 * k, fill=color, anchor="middle", weight="700")


def resistor_symbol(s, x1, y, x2, k=1.0, label=None, color="#333"):
    """Zig-zag resistor between (x1, y) and (x2, y)."""
    mid, half = (x1 + x2) / 2, 22 * k
    s.line(x1, y, mid - half, y, stroke=color, sw=2 * k)
    pts = [(mid - half, y)]
    for i in range(6):
        pts.append((mid - half + (i + 0.5) * 2 * half / 6, y + (-7 if i % 2 == 0 else 7) * k))
    pts.append((mid + half, y))
    s.polyline(pts, stroke=color, sw=2 * k)
    s.line(mid + half, y, x2, y, stroke=color, sw=2 * k)
    if label:
        s.text(mid, y - 16 * k, label, size=10.5 * k, anchor="middle", fill=color, weight="600")


def led_symbol(s, x1, y, x2, k=1.0, fill="#e53935", label=None):
    """LED symbol, anode at x1 (left), cathode at x2 (right)."""
    mid = (x1 + x2) / 2
    s.line(x1, y, mid - 10 * k, y, stroke="#333", sw=2 * k)
    s.polygon([(mid - 10 * k, y - 10 * k), (mid - 10 * k, y + 10 * k), (mid + 8 * k, y)], fill=fill, stroke="#333", sw=1.6 * k)
    s.line(mid + 8 * k, y - 10 * k, mid + 8 * k, y + 10 * k, stroke="#333", sw=2.2 * k)
    s.line(mid + 8 * k, y, x2, y, stroke="#333", sw=2 * k)
    for dx in (0, 7):
        s.line(mid + (0 + dx) * k, y - 12 * k, mid + (6 + dx) * k, y - 20 * k, stroke=fill, sw=1.6 * k)
        s.polygon([(mid + (6 + dx) * k, y - 20 * k), (mid + (2 + dx) * k, y - 18.5 * k), (mid + (5 + dx) * k, y - 15.5 * k)], fill=fill)
    if label:
        s.text(mid, y + 22 * k, label, size=10.5 * k, anchor="middle", fill="#333", weight="600")


def cap_symbol(s, x, y1, y2, k=1.0, label=None, polarized=False, label_left=False):
    """Vertical capacitor between (x, y1) top and (x, y2) bottom. Polarised: + at the top."""
    mid = (y1 + y2) / 2
    s.line(x, y1, x, mid - 4 * k, stroke="#333", sw=2 * k)
    s.line(x - 12 * k, mid - 4 * k, x + 12 * k, mid - 4 * k, stroke="#333", sw=2.6 * k)
    if polarized:
        s.path(f"M {x - 12 * k} {mid + 7 * k} Q {x} {mid + 1 * k} {x + 12 * k} {mid + 7 * k}", stroke="#333", sw=2.6 * k)
        s.text(x - 16 * k, mid - 12 * k, "+", size=11 * k, anchor="middle", weight="700")
    else:
        s.line(x - 12 * k, mid + 4 * k, x + 12 * k, mid + 4 * k, stroke="#333", sw=2.6 * k)
    s.line(x, mid + 4 * k, x, y2, stroke="#333", sw=2 * k)
    if label:
        s.text(x + (-18 if label_left else 18) * k, mid, label, size=10.5 * k, fill="#333", weight="600",
               anchor="end" if label_left else "start")


def hcap_symbol(s, x1, y, x2, k=1.0, label=None, polarized=False, label_below=True, plus_right=False):
    """Horizontal capacitor between (x1, y) and (x2, y), x1 < x2. Polarised: + on the left
    plate, or on the right plate with plus_right=True."""
    mid = (x1 + x2) / 2
    if polarized:
        sgn = -1 if plus_right else 1          # +1: flat (+) plate left, curved plate right
        flat, curve = mid - 4 * k * sgn, mid + 7 * k * sgn
        s.line(x1 if sgn > 0 else x2, y, flat, y, stroke="#333", sw=2 * k)
        s.line(flat, y - 12 * k, flat, y + 12 * k, stroke="#333", sw=2.6 * k)
        s.path(f"M {curve} {y - 12 * k} Q {mid + 1 * k * sgn} {y} {curve} {y + 12 * k}", stroke="#333", sw=2.6 * k)
        s.text(mid - 12 * k * sgn, y - 16 * k, "+", size=11 * k, anchor="middle", weight="700")
        s.line(mid + 3 * k * sgn, y, x2 if sgn > 0 else x1, y, stroke="#333", sw=2 * k)
    else:
        s.line(x1, y, mid - 4 * k, y, stroke="#333", sw=2 * k)
        s.line(mid - 4 * k, y - 12 * k, mid - 4 * k, y + 12 * k, stroke="#333", sw=2.6 * k)
        s.line(mid + 4 * k, y - 12 * k, mid + 4 * k, y + 12 * k, stroke="#333", sw=2.6 * k)
        s.line(mid + 4 * k, y, x2, y, stroke="#333", sw=2 * k)
    if label:
        s.text(mid, y + (24 if label_below else -24) * k, label, size=10.5 * k, anchor="middle", fill="#333", weight="600")


def switch_symbol(s, x1, y, x2, k=1.0, label=None, closed_label=None, color="#333"):
    """SPST switch between (x1, y) and (x2, y)."""
    s.line(x1, y, x1 + 10 * k, y, stroke=color, sw=2 * k)
    s.circle(x1 + 12 * k, y, 2.6 * k, fill="#fff", stroke=color, sw=1.6 * k)
    s.circle(x2 - 12 * k, y, 2.6 * k, fill="#fff", stroke=color, sw=1.6 * k)
    s.line(x1 + 14 * k, y - 1 * k, x2 - 14 * k, y - 14 * k, stroke=color, sw=2.2 * k)
    s.line(x2 - 10 * k, y, x2, y, stroke=color, sw=2 * k)
    if label:
        s.text((x1 + x2) / 2, y + 16 * k, label, size=10.5 * k, anchor="middle", fill=color, weight="600")


def pushbutton_symbol(s, x1, y, x2, k=1.0, label=None):
    s.line(x1, y, x1 + 10 * k, y, stroke="#333", sw=2 * k)
    s.circle(x1 + 12 * k, y, 2.6 * k, fill="#fff", stroke="#333", sw=1.6 * k)
    s.circle(x2 - 12 * k, y, 2.6 * k, fill="#fff", stroke="#333", sw=1.6 * k)
    s.line(x1 + 8 * k, y - 10 * k, x2 - 8 * k, y - 10 * k, stroke="#333", sw=2.2 * k)
    s.line((x1 + x2) / 2, y - 10 * k, (x1 + x2) / 2, y - 20 * k, stroke="#333", sw=2 * k)
    s.line((x1 + x2) / 2 - 7 * k, y - 20 * k, (x1 + x2) / 2 + 7 * k, y - 20 * k, stroke="#333", sw=2 * k)
    s.line(x2 - 10 * k, y, x2, y, stroke="#333", sw=2 * k)
    if label:
        s.text((x1 + x2) / 2, y + 16 * k, label, size=10.5 * k, anchor="middle", fill="#333", weight="600")


def battery_symbol(s, x, y1, y2, k=1.0, label=None):
    """Multi-cell battery, + at the top (y1), - at the bottom (y2)."""
    mid = (y1 + y2) / 2
    s.line(x, y1, x, mid - 16 * k, stroke="#333", sw=2 * k)
    for i in range(3):
        yy = mid - 16 * k + i * 12 * k
        s.line(x - 16 * k, yy, x + 16 * k, yy, stroke="#333", sw=2.4 * k)
        s.line(x - 8 * k, yy + 5 * k, x + 8 * k, yy + 5 * k, stroke="#333", sw=4 * k)
    s.line(x, mid + 21 * k, x, y2, stroke="#333", sw=2 * k)
    s.text(x - 22 * k, mid - 18 * k, "+", size=12 * k, anchor="middle", weight="700")
    if label:
        s.text(x + 24 * k, mid, label, size=11 * k, fill="#333", weight="600")
