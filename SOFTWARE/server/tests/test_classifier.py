"""Classifier checks from plan B4.3 (rules only), plus the CNN decision paths with a stub model."""
import numpy as np
import pytest

import cnn_model
from classifier import classify
from synthetic_ecg import synth_counts


def rules(x):
    return classify(x, use_cnn=False)


@pytest.mark.parametrize("kwargs", [{}, {"invert": True}, {"wander_mv": 0.4}, {"r_mv": 1.7}],
                         ids=["upright", "upside down", "baseline wander", "tall R at 3.3 V"])
def test_normal_72_bpm(kwargs):
    r = rules(synth_counts(bpm=72, noise_mv=0.02, **kwargs))
    assert r["label"] == "NORMAL" and r["code"] == 0 and r["abnormal"] is False
    assert abs(r["bpm"] - 72) < 2


@pytest.mark.parametrize("bpm,label", [(120, "TACHYCARDIA"), (42, "BRADYCARDIA")])
def test_rate_rules(bpm, label):
    r = rules(synth_counts(bpm=bpm, noise_mv=0.02))
    assert r["label"] == label and r["code"] == 1 and r["abnormal"] is True
    assert abs(r["bpm"] - bpm) < 2


def test_uneven_spacing_is_irregular():
    r = rules(synth_counts(rr=[0.62, 1.05, 0.70, 0.95], noise_mv=0.02))
    assert r["label"] == "IRREGULAR" and r["details"]["irregularity"] > 0.2


def stuck_at_rail():
    x = synth_counts(bpm=72, noise_mv=0.02)
    return x[:500] + [168] * 250


@pytest.mark.parametrize("x", [
    [84] * 750,
    stuck_at_rail(),
    np.clip(84 + np.random.default_rng(1).normal(0, 20, 750), 0, 168).astype(int).tolist(),
], ids=["flat line", "1 s stuck at 3.3 V", "random noise"])
def test_poor_signal(x):
    r = rules(x)
    assert r["label"] == "POOR_SIGNAL" and r["code"] == 2 and r["bpm"] is None


def test_premature_ventricular_beat_rules_only():
    # Plan B4.3 known limit: without the CNN a PVC gives POOR_SIGNAL or IRREGULAR.
    r = rules(synth_counts(rr=[0.83, 0.55, 1.11, 0.83], pvc_beats=(2,), noise_mv=0.02))
    assert r["label"] in ("POOR_SIGNAL", "IRREGULAR")


WIDE_TALL = ((0.0, 1.8, 0.07), (0.38, -0.8, 0.09))   # very wide, tall complex with an inverted T


def wide_beat_recording():
    """Regular 75 BPM with beat 3 replaced by a tall, wide complex: the shape check fails."""
    return synth_counts(bpm=75, pvc_beats=(2,), pvc_shape=WIDE_TALL, noise_mv=0.01)


class StubModel:
    """Flags beats whose template correlation (feature 5) is low; or raises on demand."""
    threshold = 0.9
    ectopic_classes = ("V", "F")
    name = "stub"

    def __init__(self, flag_all=False, fail=False):
        self.flag_all, self.fail = flag_all, fail

    def predict_proba(self, beats, feats):
        if self.fail:
            raise RuntimeError("broken model")
        p = np.tile([0.98, 0.01, 0.005, 0.005], (len(beats), 1)).astype(np.float32)
        odd = np.ones(len(beats), bool) if self.flag_all else feats[:, 5] < 0.7
        p[odd] = [0.02, 0.01, 0.96, 0.01]
        return p


def test_cnn_explains_shape_mismatch(monkeypatch):
    x = wide_beat_recording()
    assert rules(x)["label"] == "POOR_SIGNAL"
    monkeypatch.setattr(cnn_model, "get_model", lambda: StubModel())
    r = classify(x)
    assert r["label"] == "ECTOPIC_BEATS" and r["code"] == 1
    assert r["details"]["cnn"]["ectopic_beats"] == 1


def test_cnn_flags_ectopic_beat_in_regular_rhythm(monkeypatch):
    monkeypatch.setattr(cnn_model, "get_model", lambda: StubModel(flag_all=True))
    r = classify(synth_counts(bpm=72, noise_mv=0.02))
    assert r["label"] == "ECTOPIC_BEATS" and abs(r["bpm"] - 72) < 2


def test_cnn_normal_beats_keep_rule_label(monkeypatch):
    monkeypatch.setattr(cnn_model, "get_model", lambda: StubModel())
    assert classify(synth_counts(bpm=72, noise_mv=0.02))["label"] == "NORMAL"
    assert classify(synth_counts(bpm=120, noise_mv=0.02))["label"] == "TACHYCARDIA"


def test_cnn_error_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(cnn_model, "get_model", lambda: StubModel(fail=True))
    r = classify(synth_counts(bpm=72, noise_mv=0.02))
    assert r["label"] == "NORMAL" and "error" in r["details"]["cnn"]


def test_cnn_ectopic_comes_before_irregular(monkeypatch):
    # A premature beat with a pause is irregular too; the CNN label is the more specific one.
    x = synth_counts(rr=[0.62, 1.05, 0.70, 0.95], noise_mv=0.02)
    assert rules(x)["label"] == "IRREGULAR"
    monkeypatch.setattr(cnn_model, "get_model", lambda: StubModel(flag_all=True))
    assert classify(x)["label"] == "ECTOPIC_BEATS"
