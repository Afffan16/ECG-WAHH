"""Mock-ups of the OLED screens that SOFTWARE/firmware/uno_ecg/uno_ecg.ino draws.

Text positions, the progress bar, the waveform (min/max per pixel column, autoscaled),
the R-peak ticks and the message line follow the firmware's draw functions, so this is
what the 128 x 64 display shows. The ECG is synthetic: the beat shapes of
SOFTWARE/server/synthetic_ecg.py with the Uno's 5-point moving average.
"""
import math
from html import escape

from svgkit import Svg

PX = 3                                   # picture pixels per OLED pixel
OLED_W, OLED_H = 128, 64
PAD = 14                                 # bezel width
MOD_W, MOD_H = OLED_W * PX + 2 * PAD, OLED_H * PX + 2 * PAD
INK, GLASS, BEZEL = "#7fd8ff", "#05080b", "#1f252b"
FS, BUF_LEN = 250, 750

# (offset from the R peak in s, amplitude in mV, width in s), as in server/synthetic_ecg.py
NORMAL_BEAT = ((-0.20, 0.15, 0.025), (-0.03, -0.10, 0.008), (0.00, 1.00, 0.010),
               (0.03, -0.25, 0.010), (0.25, 0.30, 0.040))
PVC_BEAT = ((0.00, 1.30, 0.032), (0.06, -0.35, 0.030), (0.32, -0.45, 0.060))


def ecg_counts(seconds, bpm=72.0, rr=None, first_r=0.3, pvc=(), seed=11):
    """Synthetic recording in the Uno's 8-bit format (baseline 84, 56 counts per mV)."""
    n = int(round(seconds * FS))
    if rr is None:
        rr = [60.0 / bpm] * int(seconds * bpm / 60.0 + 2)
    times, t = [], first_r
    for interval in [0.0, *rr]:
        t += interval
        if t >= seconds:
            break
        times.append(t)
    mv = [0.0] * n
    for k, tr in enumerate(times):
        for off, amp, width in (PVC_BEAT if k in pvc else NORMAL_BEAT):
            c = tr + off
            for i in range(max(0, int((c - 5 * width) * FS)), min(n, int((c + 5 * width) * FS) + 2)):
                mv[i] += amp * math.exp(-((i / FS - c) ** 2) / (2 * width ** 2))
    state, raw = seed, []
    for v in mv:                         # small, reproducible noise (+-0.015 mV)
        state = (1103515245 * state + 12345) % 2 ** 31
        raw.append(84 + 56 * (v + (state / 2 ** 31 - 0.5) * 0.03))
    out = []
    for i in range(n):                   # the sampling ISR's 5-point moving average
        win = raw[max(0, i - 4):i + 1]
        out.append(max(0, min(168, int(sum(win) / len(win)))))
    return out


def uno_peaks(x, max_out=16):
    """findRPeaks() from uno_ecg.ino."""
    n = len(x)
    max_slope = max(x[i + 2] - x[i - 2] for i in range(2, n - 2))
    if max_slope < 6:
        return []
    thr, out, i = max_slope // 2, [], 2
    while i < n - 2 and len(out) < max_out:
        if x[i + 2] - x[i - 2] >= thr:
            best = i
            for j in range(i, min(n, i + 25)):
                if x[j] > x[best]:
                    best = j
            out.append(best)
            i = best + 50
        else:
            i += 1
    return out


def uno_bpm_irr(peaks):
    """analyseRecording() from uno_ecg.ino: (BPM, irregularity %)."""
    if len(peaks) < 2:
        return 0, 0
    rr = [b - a for a, b in zip(peaks, peaks[1:])]
    mean = sum(rr) // len(rr)
    irr = min(255, (max(rr) - min(rr)) * 100 // mean) if len(peaks) >= 3 else 0
    return min(255, 60 * FS // mean), irr


class Screen:
    """One 128 x 64 display. Coordinates and calls mirror U8g2 in the firmware."""

    def __init__(self, s, x, y):
        self.s, self.ox, self.oy = s, x + PAD, y + PAD
        s.rect(x, y, MOD_W, MOD_H, fill=BEZEL, rx=12)
        s.rect(self.ox - 4, self.oy - 4, OLED_W * PX + 8, OLED_H * PX + 8, fill=GLASS, rx=3)

    def box(self, x, y, w, h, color=INK):
        self.s.rect(self.ox + x * PX, self.oy + y * PX, w * PX, h * PX, fill=color)

    def frame(self, x, y, w, h):
        self.box(x, y, w, 1)
        self.box(x, y + h - 1, w, 1)
        self.box(x, y, 1, h)
        self.box(x + w - 1, y, 1, h)

    def text(self, x, y, txt):
        """u8g2_font_6x10_tr with setFontPosTop: 6 pixels per character, capitals 7 pixels tall."""
        self.s.raw(f'<text x="{self.ox + x * PX}" y="{self.oy + (y + 7) * PX}" '
                   f'font-family="Consolas, DejaVu Sans Mono, monospace" font-size="{7 * PX / 0.64:.1f}" '
                   f'fill="{INK}" textLength="{len(txt) * 6 * PX}" lengthAdjust="spacingAndGlyphs" '
                   f'xml:space="preserve" style="white-space:pre">{escape(txt)}</text>')

    def trace(self, x, start, step, cols, top, bottom=63):
        """drawTrace(): one vertical line per column from its smallest to its largest sample."""
        vals = x[start:start + cols * step]
        lo, span = min(vals), max(max(vals) - min(vals), 8)
        h = bottom - top
        for c in range(cols):
            seg = vals[c * step:(c + 1) * step]
            y_top = bottom - (max(seg) - lo) * h // span
            y_bot = bottom - (min(seg) - lo) * h // span
            self.box(c, y_top, 1, y_bot - y_top + 1)

    def ticks(self, peaks, start, step, cols):
        """drawReview(): a 3-pixel tick above each R peak the Uno found."""
        for p in peaks:
            if p >= start and (p - start) // step < cols:
                self.box((p - start) // step, 21, 1, 3)

    def message(self, txt):
        """drawMessage(): bottom line, drawn over the waveform."""
        self.box(0, 53, 128, 11, GLASS)
        self.box(0, 53, 128, 1)
        self.text(2, 54, txt)


def result(sc, top_left, bpm_text, label, x, peaks, start, step):
    """drawReview() for a recording seen from sample 'start' at 'step' samples per column."""
    sc.text(0, 0, top_left)
    sc.text(74, 0, bpm_text)
    sc.text(0, 10, label)
    tenths = min(128 * step, BUF_LEN) * 10 // FS
    sc.text(104, 10, f"{tenths // 10}.{tenths % 10}s")
    cols = min(128, (BUF_LEN - start) // step)
    sc.ticks(peaks, start, step, cols)
    sc.trace(x, start, step, cols, 25)


def led(s, x, y, color, text):
    s.circle(x, y, 8, fill=color, stroke="#00000066", sw=1)
    s.circle(x - 2.5, y - 2.5, 2.6, fill="#ffffff", opacity=0.6)
    s.text(x + 16, y, text, size=13, fill="#333")


def oled_screens(out):
    s = Svg(1054, 1220)
    s.title("What the OLED shows",
            "Screens drawn by uno_ecg.ino on the 128 x 64 display: the four states in order, then two kinds of result")
    xs, ys = (50, 592), (130, 500, 870)
    live = ecg_counts(4.0)
    normal = ecg_counts(3.0)
    pvc = ecg_counts(3.0, rr=[0.83, 0.55, 1.11, 0.83], pvc=(2,))
    p_normal, p_pvc = uno_peaks(normal), uno_peaks(pvc)
    bpm, irr = uno_bpm_irr(p_normal)

    # 1. IDLE: status line and a live 2-second view (512 samples, 4 per column)
    sc = Screen(s, xs[0], ys[0])
    sc.text(0, 0, "READY")
    sc.text(42, 0, "W:OK")
    sc.text(80, 0, "LEAD OK")
    sc.trace(live, 100, 4, 128, 12)

    # 2. RECORDING: 450 of 750 samples stored
    written = 450
    sc = Screen(s, xs[1], ys[0])
    sc.text(0, 0, "REC 1.8/3.0s")
    sc.frame(80, 1, 48, 8)
    sc.box(80, 1, written * 48 // BUF_LEN, 8)
    sc.trace(normal, 0, 4, written // 4, 12)

    # 3. UPLOADING: the Uno's own analysis, frame acknowledged, waiting for the server
    sc = Screen(s, xs[0], ys[1])
    sc.text(0, 0, "UPLOADING try 1/3")
    sc.text(0, 14, f"Uno: {bpm} BPM  irr {irr}%")
    sc.text(0, 28, "Server: waiting 1s")
    sc.text(0, 44, "Wi-Fi connected")

    # 4. RESULT: whole recording (6 samples per column)
    sc = Screen(s, xs[1], ys[1])
    result(sc, "ID 4821", f"{bpm} BPM", "NORMAL", normal, p_normal, 0, 6)

    # 5. RESULT, abnormal: zoomed in once (2 s) and scrolled right to the end
    sc = Screen(s, xs[0], ys[2])
    result(sc, "ID 8228", "72 BPM", "ECTOPIC BEATS", pvc, p_pvc, 238, 4)

    # 6. RESULT without Wi-Fi: the Uno's own result and the reason
    sc = Screen(s, xs[1], ys[2])
    result(sc, "OFFLINE", f"{bpm} BPM", "NORMAL", normal, p_normal, 0, 6)
    sc.message("No Wi-Fi")

    captions = (
        (xs[0], ys[0], "1  IDLE", ["Live 2 s waveform. W:OK = Wi-Fi up, LEAD OK = all",
                                   "electrodes on. Press the record button to start."], None),
        (xs[1], ys[0], "2  RECORDING", ["3 s at 250 Hz (750 samples) with a progress bar.",
                                        "An electrode coming off aborts the recording."], None),
        (xs[0], ys[1], "3  UPLOADING", ["The Uno's own BPM and irregularity. The frame goes",
                                        "to the ESP32 (up to 3 tries), which asks the server."], None),
        (xs[1], ys[1], "4  RESULT", ["Sample ID, BPM and result; ticks mark the R peaks.",
                                     "Joystick: scroll and zoom. Record button: back to IDLE."],
         ("#43a047", "green LED: normal")),
        (xs[0], ys[2], "RESULT, abnormal (joystick zoom)", ["The neural network found a ventricular ectopic beat.",
                                                            "Zoomed to 2 s: normal beat, early wide beat, pause."],
         ("#e53935", "red LED + 3 beeps")),
        (xs[1], ys[2], "RESULT without Wi-Fi", ["The Uno's own rules give the result, marked",
                                                "OFFLINE. The bottom line says why."],
         ("#43a047", "green LED (the Uno's own NORMAL)")),
    )
    for x, y, title, lines, light in captions:
        s.text(x, y - 18, title, size=16, weight="700", fill="#1a1a1a")
        for i, line in enumerate(lines):
            s.text(x, y + MOD_H + 22 + i * 20, line, size=13, fill="#333")
        if light:
            led(s, x + 8, y + MOD_H + 70, *light)

    gap_mid = (xs[0] + MOD_W + xs[1]) / 2
    for y, top_line, bottom_line in ((ys[0], "record button", "(electrodes on)"),
                                     (ys[1], "result line", "from the ESP32")):
        my = y + MOD_H / 2
        s.arrow(xs[0] + MOD_W + 14, my, xs[1] - 14, my, color="#555", sw=2.5, head=11)
        s.text(gap_mid, my - 34, top_line, size=12, anchor="middle", fill="#333", weight="600")
        s.text(gap_mid, my - 18, bottom_line, size=12, anchor="middle", fill="#555")
    s.text(50, 1190, "Mock-up generated from the firmware's drawing code (HARDWARE/tools/screens.py) "
                     "with a synthetic ECG; the real display shows the live signal.", size=12, fill="#777")
    return s.save(out)
