"""The shipped CNN: loads, gives valid probabilities, and matches the PyTorch network it came from."""
import sys
from pathlib import Path

import numpy as np
import pytest

import cnn_model
import ecg_signal as sig
from synthetic_ecg import synth_counts


def test_missing_model_means_rules_only(tmp_path):
    assert cnn_model.get_model(tmp_path / "missing.npz") is None


def test_corrupt_model_means_rules_only(tmp_path):
    bad = tmp_path / "bad.npz"
    np.savez(bad, meta=np.array("{}"), **{"conv1.weight": np.zeros((1, 1, 1))})
    assert cnn_model.get_model(bad) is None


@pytest.fixture(scope="module")
def model():
    m = cnn_model.get_model()
    if m is None:
        pytest.skip("models/ecg_cnn.npz not found (train it with ml/train_cnn.py)")
    return m


def test_shipped_model_probabilities(model):
    prep = sig.prepare(synth_counts(bpm=72, noise_mv=0.02))
    windows = sig.beat_windows(prep)
    p = model.predict_proba(windows, sig.beat_features(prep, windows))
    assert p.shape == (len(prep.peaks), 4)
    assert np.allclose(p.sum(axis=1), 1.0, atol=1e-5) and (p >= 0).all()
    assert 0.5 <= model.threshold < 1.0


@pytest.mark.parametrize("kwargs,label", [
    ({"bpm": 72}, "NORMAL"), ({"bpm": 72, "invert": True}, "NORMAL"), ({"bpm": 120}, "TACHYCARDIA"),
    ({"bpm": 42}, "BRADYCARDIA"), ({"rr": [0.62, 1.05, 0.70, 0.95]}, "IRREGULAR"),
    ({"bpm": 75, "pvc_beats": (2,)}, "ECTOPIC_BEATS"),
    ({"rr": [0.83, 0.55, 1.11, 0.83], "pvc_beats": (2,)}, "ECTOPIC_BEATS"),
], ids=["normal", "normal inverted", "fast", "slow", "uneven", "PVC", "PVC with pause"])
def test_shipped_model_end_to_end(model, kwargs, label):
    """The real model must not flag clean normal beats and must flag a premature ventricular beat."""
    from classifier import classify
    assert classify(synth_counts(noise_mv=0.02, **kwargs))["label"] == label


def test_numpy_inference_matches_pytorch(model):
    torch = pytest.importorskip("torch")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
    from train_cnn import TorchBeatCNN

    net = TorchBeatCNN()
    net.load_state_dict({k: torch.from_numpy(v) for k, v in model.w.items()})
    net.eval()
    rng = np.random.default_rng(0)
    beats = rng.normal(0, 0.5, (16, sig.BEAT_CHANNELS, sig.BEAT_LEN)).astype(np.float32)
    feats = rng.uniform(0, 1.5, (16, len(sig.BEAT_FEATURES))).astype(np.float32)
    with torch.no_grad():
        expected = torch.softmax(net(torch.from_numpy(beats), torch.from_numpy(feats)), dim=1).numpy()
    assert np.abs(model.predict_proba(beats, feats) - expected).max() < 1e-4
