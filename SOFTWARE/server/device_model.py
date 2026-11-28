"""Python copy of the firmware logic, for tests and simulate_device.py.

uno_*    mirrors firmware/uno_ecg/uno_ecg.ino (R peaks, BPM, irregularity, frame, RES parsing)
Esp32* / esp32_*  mirrors firmware/esp32_bridge/esp32_bridge.ino (frame parser, JSON, reply lines)

If you change the protocol or the Uno's algorithm, change both the sketch and this file.
"""
import json
import math
import re

SYNC = b"\xAA\x55"
TYPE_ECG = ord("E")
FS = 250
MAX_SAMPLES = 1000          # ESP32 buffer size
MAX_PEAKS = 16              # Uno peaks[] size
DEVICE_ID = "ecg-01"


# ---------------- Uno ----------------

def uno_find_r_peaks(x, max_out=MAX_PEAKS):
    """findRPeaks(): steepest upslopes, highest sample in the next 100 ms, 200 ms refractory."""
    x = [int(v) for v in x]  # plain ints: NumPy uint8 would wrap around when subtracting
    n = len(x)
    max_slope = 0
    for i in range(2, n - 2):
        max_slope = max(max_slope, x[i + 2] - x[i - 2])
    if max_slope < 6:
        return []
    thr = max_slope // 2
    out, i = [], 2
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


def uno_analyse(x, fs=FS):
    """analyseRecording(): (peaks, bpm, irregularity %), integer maths as on the Uno."""
    peaks = uno_find_r_peaks(x)
    if len(peaks) < 2:
        return peaks, 0, 0
    rr = [b - a for a, b in zip(peaks, peaks[1:])]
    rr_mean = sum(rr) // len(rr)
    bpm = min(255, 60 * fs // rr_mean)
    irr = min(255, (max(rr) - min(rr)) * 100 // rr_mean) if len(peaks) >= 3 else 0
    return peaks, bpm, irr


def uno_offline_result(peak_count, bpm, irr):
    """(label, code) the Uno shows when the server can't be reached."""
    if peak_count < 2:
        return "NO_BEATS", 2
    if irr > 20:
        return "IRREGULAR", 1
    if bpm < 50:
        return "BRADYCARDIA", 1
    if bpm > 100:
        return "TACHYCARDIA", 1
    return "NORMAL", 0


def uno_build_frame(samples, fs=FS, bpm=0, irr=0):
    """sendFrame(): sync, header, samples, XOR checksum of everything after the sync bytes."""
    n = len(samples)
    body = bytes([TYPE_ECG, n >> 8, n & 0xFF, fs, bpm, irr]) + bytes(samples)
    chk = 0
    for b in body:
        chk ^= b
    return SYNC + body + bytes([chk])


def uno_parse_result(line):
    """parseResult(): dict for 'RES,<id>,<code>,<bpm>,<label>', else None."""
    m = re.fullmatch(r"RES,(\d{1,4}),([0-2]),(\d{1,3}),([A-Z0-9_]{1,15})", line)
    if not m:
        return None
    return {"id": int(m[1]), "code": int(m[2]), "bpm": int(m[3]), "label": m[4]}


# ---------------- ESP32 ----------------

class Esp32FrameParser:
    """pollFrame() state machine. feed() returns a list of ('ACK', frame) / ('NAK', None)."""

    def __init__(self):
        self.reset()

    def reset(self):  # the sketch also does this after 500 ms without a byte
        self.state, self.header, self.samples, self.chk, self.count = "SYNC1", [], [], 0, 0

    def feed(self, data):
        events = []
        for b in data:
            if self.state == "SYNC1":
                if b == 0xAA:
                    self.state = "SYNC2"
            elif self.state == "SYNC2":
                if b == 0x55:
                    self.state, self.header, self.samples, self.chk = "HEADER", [], [], 0
                elif b != 0xAA:
                    self.state = "SYNC1"
            elif self.state == "HEADER":
                self.header.append(b)
                self.chk ^= b
                if len(self.header) == 6:
                    self.count = (self.header[1] << 8) | self.header[2]
                    if self.header[0] == TYPE_ECG and 0 < self.count <= MAX_SAMPLES:
                        self.state = "PAYLOAD"
                    else:
                        self.state = "SYNC1"
                        events.append(("NAK", None))
            elif self.state == "PAYLOAD":
                self.samples.append(b)
                self.chk ^= b
                if len(self.samples) == self.count:
                    self.state = "CHECKSUM"
            elif self.state == "CHECKSUM":
                self.state = "SYNC1"
                if b == self.chk:
                    events.append(("ACK", {"fs": self.header[3], "bpm_device": self.header[4],
                                           "irr_device": self.header[5], "samples": list(self.samples)}))
                else:
                    events.append(("NAK", None))
        return events


def esp32_json_body(frame, device_id=DEVICE_ID):
    """The JSON document uploadAndReply() posts."""
    return {"device_id": device_id, "fs": frame["fs"], "bpm_device": frame["bpm_device"],
            "irr_device": frame["irr_device"], "samples": frame["samples"]}


def esp32_sanitize_label(label):
    """sanitizeLabel(): keep A-Z, 0-9 and _, at most 15 characters."""
    clean = "".join(c for c in str(label).upper() if c.isascii() and (c.isalnum() or c == "_"))[:15]
    return clean or "UNKNOWN"


def esp32_reply_line(status, body):
    """The line the ESP32 sends to the Uno after the POST. status None = no Wi-Fi."""
    if status is None:
        return "ERR,1"
    if status != 201:
        return "ERR,2"
    try:
        res = json.loads(body)
    except ValueError:
        return "ERR,3"
    if not isinstance(res, dict):
        return "ERR,3"

    def number(value, default):  # ArduinoJson's  doc["x"] | default
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else default

    rid = min(max(int(number(res.get("id"), 0)), 0), 9999)
    code = min(max(int(number(res.get("code"), 2)), 0), 2)
    bpm = min(max(float(number(res.get("bpm"), 0.0)), 0.0), 255.0)
    label = res.get("label") if isinstance(res.get("label"), str) else "UNKNOWN"
    return f"RES,{rid},{code},{int(math.floor(bpm + 0.5))},{esp32_sanitize_label(label)}"
