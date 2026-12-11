"""API checks from plan B4.4, with Flask's test client and a temporary database."""
import importlib
import json
import secrets
import sqlite3
import sys

import pytest

import device_model as dm
from classifier import CODES
from synthetic_ecg import synth_counts

KEY = "test-key-123"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ECG_API_KEY", KEY)
    monkeypatch.setenv("ECG_DB", str(tmp_path / "test.db"))
    sys.modules.pop("app", None)
    app = importlib.import_module("app").app
    app.config["TESTING"] = True
    with app.test_client() as c:
        c.db_path = tmp_path / "test.db"
        yield c


def body(**changes):
    d = {"device_id": "ecg-01", "fs": 250, "samples": synth_counts(bpm=72, noise_mv=0.02),
         "bpm_device": 72, "irr_device": 3}
    d.update(changes)
    return d


def post(client, payload, key=KEY):
    headers = {} if key is None else {"X-API-Key": key}
    return client.post("/api/records", json=payload, headers=headers)


def test_valid_upload_is_stored(client):
    r = post(client, body())
    assert r.status_code == 201
    d = r.get_json()
    assert 1000 <= d["id"] <= 9999 and d["label"] in CODES and d["code"] == CODES[d["label"]]
    with sqlite3.connect(client.db_path) as con:
        row = con.execute("SELECT label, bpm_device, device_id, fs FROM records WHERE id = ?", (d["id"],)).fetchone()
    assert row == (d["label"], 72, "ecg-01", 250)


@pytest.mark.parametrize("key", [None, "wrong", "clé"], ids=["missing", "wrong", "non-ASCII"])
def test_bad_key_is_401(client, key):
    assert post(client, body(), key).status_code == 401


@pytest.mark.parametrize("changes", [
    {"fs": 360}, {"samples": [84] * 249}, {"samples": [84] * 1001}, {"samples": [84] * 749 + [256]},
    {"samples": [84] * 749 + [-1]}, {"samples": [84] * 749 + [84.5]}, {"samples": [True] * 750},
    {"samples": "84,84,84"}, {"bpm_device": "72"}, {"irr_device": None}, {"fs": True},
], ids=["wrong fs", "too short", "too long", "above 255", "negative", "float", "booleans",
        "not a list", "bpm as text", "irr null", "fs boolean"])
def test_invalid_payload_is_400(client, changes):
    assert post(client, body(**changes)).status_code == 400


def test_non_json_body_is_400(client):
    r = client.post("/api/records", data="not json", content_type="text/plain", headers={"X-API-Key": KEY})
    assert r.status_code == 400


def test_no_free_ids_is_503(client, monkeypatch):
    monkeypatch.setattr(secrets, "randbelow", lambda n: 0)   # every attempt picks ID 1000
    assert post(client, body()).status_code == 201
    assert post(client, body()).status_code == 503


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_full_chain_through_the_device_model(client):
    """Uno frame -> ESP32 parser -> JSON POST -> reply line -> Uno parser, as on the hardware."""
    samples = synth_counts(bpm=72, noise_mv=0.02)
    peaks, bpm, irr = dm.uno_analyse(samples)
    (kind, frame), = dm.Esp32FrameParser().feed(dm.uno_build_frame(samples, 250, bpm, irr))
    assert kind == "ACK"
    r = client.post("/api/records", json=dm.esp32_json_body(frame), headers={"X-API-Key": KEY})
    line = dm.esp32_reply_line(r.status_code, r.get_data(as_text=True))
    res = dm.uno_parse_result(line)
    stored = json.loads(r.get_data(as_text=True))
    assert res == {"id": stored["id"], "code": stored["code"], "bpm": round(stored["bpm"]),
                   "label": stored["label"]}
    assert abs(res["bpm"] - bpm) <= 3          # plan 8.4: device and server BPM agree within 3


# ---- Web viewer ----

def test_get_record_returns_samples_and_peaks(client):
    samples = synth_counts(bpm=72, noise_mv=0.02)
    rid = post(client, body(samples=samples)).get_json()["id"]
    r = client.get(f"/api/records/{rid}")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    d = r.get_json()
    assert d["id"] == rid and d["samples"] == samples and d["fs"] == 250 and d["bpm_device"] == 72
    assert len(d["filtered_mv"]) == len(samples)
    rr = [b - a for a, b in zip(d["peaks"], d["peaks"][1:])]
    assert [round(v / 250, 3) for v in rr] == d["details"]["rr_s"]  # same peaks as the classifier


def test_get_record_poor_signal_has_no_peaks(client):
    rid = post(client, body(samples=[84] * 750)).get_json()["id"]
    d = client.get(f"/api/records/{rid}").get_json()
    assert d["label"] == "POOR_SIGNAL" and d["peaks"] == [] and d["filtered_mv"] is None


@pytest.mark.parametrize("rid", [1000, 999, 10000])
def test_get_missing_record_is_404(client, rid):
    assert client.get(f"/api/records/{rid}").status_code == 404


def test_viewer_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200 and b"WAHHECG viewer" in r.data
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    for f in ("app.js", "app.css", "theme.js", "favicon.svg"):
        assert client.get(f"/static/{f}").status_code == 200


def test_list_records_newest_first_and_marks_simulated(client):
    a = post(client, body()).get_json()["id"]
    b = post(client, body(device_id="simulated")).get_json()["id"]
    r = client.get("/api/records?limit=10")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    d = r.get_json()
    assert d["total"] == 2 and [x["id"] for x in d["records"]] == [b, a]
    assert [x["simulated"] for x in d["records"]] == [True, False]
    assert client.get(f"/api/records/{b}").get_json()["simulated"] is True


def test_demo_feeder_recordings_are_valid_and_varied():
    import random
    import demo_feeder
    from classifier import classify
    rng, labels = random.Random(1), set()
    for _ in range(40):
        _, s = demo_feeder.make_recording(rng)
        assert len(s) == 750 and all(type(v) is int and 0 <= v <= 255 for v in s)
        labels.add(classify(s)["label"])
    assert "NORMAL" in labels and len(labels) >= 3
