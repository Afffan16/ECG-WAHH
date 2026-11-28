"""UART protocol (plan B2) and the Uno's R-peak algorithm, through the Python copy of the firmware."""
import json

import pytest

import device_model as dm
from classifier import classify
from synthetic_ecg import synth_counts

SAMPLES = synth_counts(bpm=72, noise_mv=0.02)


def test_frame_layout_and_round_trip():
    frame = dm.uno_build_frame(SAMPLES, 250, 72, 4)
    assert len(frame) == 9 + 750 and frame[:3] == b"\xAA\x55E" and frame[3:5] == b"\x02\xEE"
    (kind, parsed), = dm.Esp32FrameParser().feed(frame)
    assert kind == "ACK"
    assert parsed == {"fs": 250, "bpm_device": 72, "irr_device": 4, "samples": SAMPLES}


def test_frame_after_garbage_and_split_into_chunks():
    parser = dm.Esp32FrameParser()
    data = b"\x00\x13\xAA\x01WIFI\n" + dm.uno_build_frame(SAMPLES)
    events = []
    for i in range(0, len(data), 7):          # bytes arrive in small pieces on a real UART
        events += parser.feed(data[i:i + 7])
    assert [e[0] for e in events] == ["ACK"]


def test_corrupted_sample_gives_nak():
    frame = bytearray(dm.uno_build_frame(SAMPLES))
    frame[8 + 375] ^= 0x01                    # plan 8.2: change one sample after the checksum
    assert dm.Esp32FrameParser().feed(bytes(frame)) == [("NAK", None)]


@pytest.mark.parametrize("header", [b"X\x02\xEE\xFA\x48\x04", b"E\x00\x00\xFA\x48\x04", b"E\x03\xE9\xFA\x48\x04"],
                         ids=["wrong type", "zero samples", "1001 samples"])
def test_bad_header_gives_nak(header):
    assert dm.Esp32FrameParser().feed(b"\xAA\x55" + header) == [("NAK", None)]


def test_reply_lines():
    ok = json.dumps({"id": 4821, "label": "NORMAL", "code": 0, "abnormal": False, "bpm": 72.4, "details": {}})
    assert dm.esp32_reply_line(201, ok) == "RES,4821,0,72,NORMAL"
    poor = json.dumps({"id": 1234, "label": "POOR_SIGNAL", "code": 2, "bpm": None})
    assert dm.esp32_reply_line(201, poor) == "RES,1234,2,0,POOR_SIGNAL"
    assert dm.esp32_reply_line(None, "") == "ERR,1"
    assert dm.esp32_reply_line(401, "") == "ERR,2"
    assert dm.esp32_reply_line(-1, "") == "ERR,2"
    assert dm.esp32_reply_line(201, "<html>") == "ERR,3"
    assert dm.esp32_sanitize_label("ectopic beats!") == "ECTOPICBEATS"
    assert dm.uno_parse_result("RES,4821,1,72,ECTOPIC_BEATS") == {"id": 4821, "code": 1, "bpm": 72,
                                                                 "label": "ECTOPIC_BEATS"}
    assert dm.uno_parse_result("ERR,2") is None


@pytest.mark.parametrize("bpm", [50, 60, 72, 90, 120, 150])
def test_uno_bpm_matches_server(bpm):
    x = synth_counts(bpm=bpm, noise_mv=0.02)
    _, uno_bpm, irr = dm.uno_analyse(x)
    server = classify(x, use_cnn=False)
    assert abs(uno_bpm - server["bpm"]) <= 3 and irr <= 20   # plan 8.4


def test_uno_offline_rules():
    assert dm.uno_offline_result(1, 0, 0) == ("NO_BEATS", 2)
    assert dm.uno_offline_result(4, 72, 25) == ("IRREGULAR", 1)
    assert dm.uno_offline_result(2, 45, 0) == ("BRADYCARDIA", 1)
    assert dm.uno_offline_result(5, 110, 5) == ("TACHYCARDIA", 1)
    assert dm.uno_offline_result(4, 72, 5) == ("NORMAL", 0)
