"""Run one recording through a software copy of the device and the real server.

  Uno (Python copy) -> binary UART frame -> ESP32 (Python copy) -> HTTP POST -> server
  -> reply line -> Uno result screen

This checks the server, the API key, the protocol code and the classifier without any
hardware. Start the API first (README: "Run the server").

Examples (from SOFTWARE/server, with $env:ECG_API_KEY set):
  python simulate_device.py                          normal 72 BPM synthetic recording
  python simulate_device.py --bpm 120                fast rate
  python simulate_device.py --irregular              uneven beat spacing
  python simulate_device.py --pvc                    one premature ventricular beat
  python simulate_device.py --record 233 --start 60  MIT-BIH excerpt (ml/data/mitdb or internet)
  python simulate_device.py --corrupt                bad checksum: the ESP32 answers NAK
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

import device_model as dm
from synthetic_ecg import synth_counts

LEDS = {0: "green LED", 1: "red LED + 3 beeps", 2: "no LED, 'Re-record'"}


def get_samples(args):
    if args.record:
        from physionet import excerpt
        return excerpt(args.record, args.start), f"MIT-BIH record {args.record} at {args.start:g} s"
    rr, pvc, desc = None, (), f"synthetic, {args.bpm:g} BPM"
    if args.irregular:
        rr, desc = [0.62, 1.05, 0.70, 0.95], "synthetic, uneven beat spacing"
    if args.pvc:
        rr, pvc, desc = [0.83, 0.55, 1.11, 0.83], (2,), "synthetic, beat 3 is a premature ventricular beat"
    samples = synth_counts(bpm=args.bpm, rr=rr, pvc_beats=pvc, invert=args.invert,
                           noise_mv=args.noise, seed=args.seed)
    return samples, desc


def post(url, key, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-API-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        print(f"   POST failed: {getattr(exc, 'reason', exc)}")
        return -1, ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=os.environ.get("ECG_URL", "http://127.0.0.1:5000/api/records"))
    ap.add_argument("--key", default=os.environ.get("ECG_API_KEY"), help="default: $env:ECG_API_KEY")
    ap.add_argument("--bpm", type=float, default=72)
    ap.add_argument("--irregular", action="store_true")
    ap.add_argument("--pvc", action="store_true")
    ap.add_argument("--invert", action="store_true", help="RA and LA swapped")
    ap.add_argument("--noise", type=float, default=0.02, help="noise in mV (default 0.02)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--record", help="MIT-BIH record instead of a synthetic signal, e.g. 100")
    ap.add_argument("--start", type=float, default=60, help="excerpt start in seconds")
    ap.add_argument("--corrupt", action="store_true", help="flip one sample bit after the checksum")
    args = ap.parse_args()
    if not args.key:
        sys.exit("Set $env:ECG_API_KEY (the same key the server uses) or pass --key.")

    samples, desc = get_samples(args)
    print(f"1. Uno records {len(samples)} samples at 250 Hz ({desc})")
    peaks, bpm, irr = dm.uno_analyse(samples)
    print(f"2. Uno analysis: {len(peaks)} R peaks, {bpm} BPM, irregularity {irr} %")

    frame = bytearray(dm.uno_build_frame(samples, 250, bpm, irr))
    if args.corrupt:
        frame[8 + len(samples) // 2] ^= 0x01
    print(f"3. Uno sends a {len(frame)}-byte frame ({len(frame) * 10 / 38400:.2f} s at 38400 baud)")

    kind, parsed = dm.Esp32FrameParser().feed(bytes(frame))[-1]
    print(f"4. ESP32 checks the frame and answers {kind}")
    if kind == "NAK":
        label, code = dm.uno_offline_result(len(peaks), bpm, irr)
        print(f"   The Uno would resend up to 3 times, then show OFFLINE {label} ({LEDS[code]})")
        return 1

    status, text = post(args.url, args.key, dm.esp32_json_body(parsed))
    print(f"5. ESP32 POST {args.url} -> HTTP {status}")
    line = dm.esp32_reply_line(status, text)
    print(f"6. ESP32 -> Uno: {line}")

    res = dm.uno_parse_result(line)
    if res is None:
        label, code = dm.uno_offline_result(len(peaks), bpm, irr)
        print(f"7. Uno shows OFFLINE {label}, {bpm} BPM ({LEDS[code]})")
        if status == 401:
            print("   401 = wrong API key: use the same ECG_API_KEY here and in the server terminal.")
        return 1
    print(f"7. Uno shows ID {res['id']}, {res['bpm']} BPM, {res['label']} ({LEDS[res['code']]})")

    details = json.loads(text).get("details", {})
    cnn = details.get("cnn")
    if isinstance(cnn, dict) and "beats" in cnn:
        beats = ", ".join(f"{b['t']:.2f}s {b['class']} {b['p']:.2f}" for b in cnn["beats"])
        print(f"   CNN beats: {beats}")
    else:
        print(f"   CNN: {cnn}")
    print(f"   Open the viewer and enter {res['id']} to see the recording.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
