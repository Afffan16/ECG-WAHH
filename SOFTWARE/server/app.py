"""Flask API: receives recordings from the ESP32, classifies them and stores them.
It also serves the web viewer (static/) at / on the same port.

Run (from this folder, see README):
    $env:ECG_API_KEY = "<key>"
    .\\.venv\\Scripts\\python.exe -m flask --app app run --host 0.0.0.0 --port 5000
"""
import hmac
import json
import logging
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from flask import Flask, jsonify, request

import cnn_model
import ecg_signal as sig
from classifier import classify, signal_quality
from device_format import BASELINE, COUNTS_PER_MV

API_KEY = os.environ.get("ECG_API_KEY", "")
if not API_KEY:
    raise SystemExit("ECG_API_KEY is not set. In PowerShell: $env:ECG_API_KEY = \"<your key>\"")
DB_PATH = os.environ.get("ECG_DB", str(Path(__file__).resolve().with_name("ecg.db")))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ecg-api")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # a 1000-sample recording is about 4 KB

with sqlite3.connect(DB_PATH) as con:
    con.execute("""CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, device_id TEXT NOT NULL,
        fs INTEGER NOT NULL, samples TEXT NOT NULL, bpm_device INTEGER, irr_device INTEGER,
        label TEXT NOT NULL, code INTEGER NOT NULL, bpm REAL, details TEXT)""")


def is_valid(d):
    s = d.get("samples")
    return (d.get("fs") == 250
            and isinstance(s, list) and 250 <= len(s) <= 1000
            and all(type(v) is int and 0 <= v <= 255 for v in s)
            and all(type(d.get(k, 0)) is int for k in ("bpm_device", "irr_device")))


@app.get("/api/health")
def health():
    """Open this in a phone browser to check the network path to the laptop."""
    return jsonify(status="ok", cnn=cnn_model.get_model() is not None)


@app.post("/api/records")
def create_record():
    key = request.headers.get("X-API-Key", "").encode()
    if not hmac.compare_digest(key, API_KEY.encode()):  # constant-time comparison
        log.warning("401 from %s: wrong API key", request.remote_addr)
        return jsonify(error="unauthorized"), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not is_valid(data):
        log.warning("400 from %s: invalid payload", request.remote_addr)
        return jsonify(error="invalid payload"), 400

    result = classify(data["samples"], data["fs"])
    row = [None, datetime.now(timezone.utc).isoformat(timespec="seconds"),
           str(data.get("device_id", "unknown"))[:32], data["fs"], json.dumps(data["samples"]),
           data.get("bpm_device"), data.get("irr_device"),
           result["label"], result["code"], result["bpm"], json.dumps(result["details"])]
    with sqlite3.connect(DB_PATH) as con:
        for _ in range(100):  # random 4-digit sample ID; retry if it is taken
            row[0] = 1000 + secrets.randbelow(9000)
            try:
                con.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
                break
            except sqlite3.IntegrityError:
                continue
        else:
            return jsonify(error="no free sample IDs"), 503
    log.info("record %d from %s: %s, %s BPM (device %s BPM)", row[0], row[2], result["label"],
             result["bpm"], data.get("bpm_device"))
    return jsonify(id=row[0], **result), 201


# ---- Web viewer -------------------------------------------------------------------------
# Same access rule as the old Streamlit viewer: anyone who knows a sample ID can open it.

@app.get("/")
def index():
    return app.send_static_file("index.html")


SIMULATED_DEVICE = "simulated"   # device_id used by demo_feeder.py; the viewer labels these


@app.get("/api/records")
def list_records():
    """Public list of recordings, newest first. ?limit=50 (1-200)."""
    limit = request.args.get("limit", 50, type=int)
    limit = max(1, min(200, limit if limit is not None else 50))
    with sqlite3.connect(DB_PATH) as con:
        rows = con.execute("SELECT id, created_at, device_id, label, code, bpm FROM records "
                           "ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
        total = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    items = [{"id": r[0], "created_at": r[1], "device_id": r[2], "label": r[3], "code": r[4],
              "bpm": r[5], "simulated": r[2] == SIMULATED_DEVICE} for r in rows]
    return jsonify(total=total, records=items)


@app.get("/api/records/<int:rid>")
def get_record(rid):
    """One stored recording, with the R peaks and the filtered trace for the viewer's chart."""
    if not 1000 <= rid <= 9999:
        return jsonify(error="not found"), 404
    with sqlite3.connect(DB_PATH) as con:
        row = con.execute("SELECT created_at, device_id, fs, samples, bpm_device, irr_device, "
                          "label, code, bpm, details FROM records WHERE id = ?", (rid,)).fetchone()
    if row is None:
        return jsonify(error="not found"), 404
    created, device, fs, samples, bpm_device, irr_device, label, code, bpm, details = row
    x = json.loads(samples)
    peaks, filtered = [], None
    if signal_quality(x)[0]:  # same preprocessing the classifier used, so the peaks match its beats
        prep = sig.prepare(np.asarray(x, dtype=float), fs)
        peaks = [int(p) for p in prep.peaks]
        filtered = [round(float(v) / COUNTS_PER_MV, 4) for v in prep.y]
    return jsonify(id=rid, created_at=created, device_id=device, fs=fs, samples=x,
                   mv_per_count=1 / COUNTS_PER_MV, baseline=BASELINE,
                   bpm_device=bpm_device, irr_device=irr_device, label=label, code=code,
                   abnormal=code == 1, bpm=bpm, details=json.loads(details),
                   simulated=device == SIMULATED_DEVICE,
                   peaks=peaks, filtered_mv=filtered)


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.path == "/" or request.path.startswith("/static/"):
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    if request.path.startswith("/api/records"):
        resp.headers["Cache-Control"] = "no-store"  # health data: don't keep it in caches
    return resp
