"""Flask API: receives recordings from the ESP32, classifies them and stores them.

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

from flask import Flask, jsonify, request

import cnn_model
from classifier import classify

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
