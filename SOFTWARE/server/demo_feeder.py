"""Demo feeder: posts a SIMULATED recording every 5-7 minutes when no real one has arrived.

Keeps the web dashboard alive when the hardware isn't recording. Every simulated record is
stored with device_id "simulated" and the viewer shows a "Simulated" badge on it, so it can't
be mistaken for a real measurement. The recordings go through the normal API, so they are
classified exactly like real ones.

Run (from SOFTWARE/server, with the server running):
    $env:ECG_API_KEY = "<key>"; .\\.venv\\Scripts\\python.exe demo_feeder.py
    python demo_feeder.py --once          # one simulated record now, then exit
On EC2 it runs as the wahhecg-demo systemd service (see README).
"""
import argparse
import json
import logging
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from synthetic_ecg import synth_counts

DEVICE_ID = "simulated"          # must match SIMULATED_DEVICE in app.py
log = logging.getLogger("demo-feeder")

# (weight, description, synth_counts arguments). Mostly normal, some abnormal for variety.
SCENARIOS = [
    (50, "normal",      lambda r: dict(bpm=r.uniform(62, 88))),
    (10, "slow",        lambda r: dict(bpm=r.uniform(42, 48))),
    (10, "fast",        lambda r: dict(bpm=r.uniform(108, 125))),
    (15, "PVC",         lambda r: dict(bpm=r.uniform(65, 80), pvc_beats=(2,))),
    (15, "irregular",   lambda r: dict(rr=[r.uniform(0.55, 1.05) for _ in range(6)])),
]


def make_recording(rng):
    weights = [s[0] for s in SCENARIOS]
    _, name, args = rng.choices(SCENARIOS, weights=weights)[0]
    kw = args(rng)
    kw.update(noise_mv=rng.uniform(0.01, 0.03), wander_mv=rng.uniform(0.0, 0.1),
              first_r=rng.uniform(0.15, 0.6), seed=rng.randrange(1 << 30))
    return name, synth_counts(**kw)


def latest_real_age_s(base):
    """Seconds since the newest non-simulated record, or None if there is none."""
    with urllib.request.urlopen(base + "/api/records?limit=50", timeout=10) as r:
        records = json.load(r)["records"]
    for rec in records:
        if not rec["simulated"]:
            t = datetime.fromisoformat(rec["created_at"])
            return (datetime.now(timezone.utc) - t).total_seconds()
    return None


def post(base, key, samples):
    body = json.dumps({"device_id": DEVICE_ID, "fs": 250, "samples": samples}).encode()
    req = urllib.request.Request(base + "/api/records", body,
                                 {"Content-Type": "application/json", "X-API-Key": key})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def feed_once(base, key, rng):
    name, samples = make_recording(rng)
    res = post(base, key, samples)
    log.info("simulated %s -> record %s: %s, %s BPM", name, res["id"], res["label"], res["bpm"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=os.environ.get("ECG_BASE_URL", "http://127.0.0.1:5000"),
                    help="server base URL (default: $ECG_BASE_URL or http://127.0.0.1:5000)")
    ap.add_argument("--min", type=float, default=5.0, help="shortest wait in minutes (default 5)")
    ap.add_argument("--max", type=float, default=7.0, help="longest wait in minutes (default 7)")
    ap.add_argument("--once", action="store_true", help="post one simulated record and exit")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    key = os.environ.get("ECG_API_KEY")
    if not key:
        sys.exit("Set ECG_API_KEY to the key the server uses.")
    base, rng = a.url.rstrip("/"), random.Random()

    if a.once:
        feed_once(base, key, rng)
        return
    log.info("posting a simulated record every %.0f-%.0f min when no real one arrives", a.min, a.max)
    while True:
        wait = rng.uniform(a.min, a.max) * 60
        time.sleep(wait)
        try:
            age = latest_real_age_s(base)
            if age is not None and age < wait:
                log.info("real recording %.0f s ago: skipping", age)
                continue
            feed_once(base, key, rng)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
            log.warning("server not reachable or bad reply (%s); trying again later", exc)


if __name__ == "__main__":
    main()
