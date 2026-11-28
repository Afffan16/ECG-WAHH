"""1D CNN beat classifier: NumPy inference for the weights trained by ml/train_cnn.py.

The server needs only NumPy to run the model. ml/train_cnn.py builds the same network in
PyTorch from the layer table below, trains it and saves the weights to models/ecg_cnn.npz.

Input per beat (from ecg_signal.py): 2 channels x 192 samples, plus 6 beat features.
  conv1 2->16 (k=7) ReLU maxpool2 | conv2 16->32 (k=5) ReLU maxpool2 | conv3 32->64 (k=5) ReLU
  global mean + global max (128) + beat features (6) -> fc1 134->32 ReLU -> fc2 32->4 -> softmax
Output: probabilities of the AAMI classes N, S, V, F.
"""
import json
import logging
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from ecg_signal import BEAT_CHANNELS, BEAT_FEATURES, BEAT_LEN

MODEL_PATH = Path(__file__).resolve().with_name("models") / "ecg_cnn.npz"
CLASSES = ("N", "S", "V", "F")
# (name, in channels, out channels, kernel size, max-pool by 2 afterwards)
CONV_LAYERS = (("conv1", BEAT_CHANNELS, 16, 7, True), ("conv2", 16, 32, 5, True),
               ("conv3", 32, 64, 5, False))
HIDDEN = 32
N_FEATURES = 2 * CONV_LAYERS[-1][2] + len(BEAT_FEATURES)
DEFAULT_THRESHOLD = 0.9
DEFAULT_ECTOPIC = ("V", "F")   # classes whose probabilities count as "ectopic"

log = logging.getLogger(__name__)


def expected_shapes():
    shapes = {}
    for name, cin, cout, k, _ in CONV_LAYERS:
        shapes[f"{name}.weight"] = (cout, cin, k)
        shapes[f"{name}.bias"] = (cout,)
    shapes["fc1.weight"] = (HIDDEN, N_FEATURES)
    shapes["fc1.bias"] = (HIDDEN,)
    shapes["fc2.weight"] = (len(CLASSES), HIDDEN)
    shapes["fc2.bias"] = (len(CLASSES),)
    return shapes


def conv1d(x, w, b):
    """Same as torch.nn.Conv1d(padding=k//2): x (B, C, L), w (O, C, K) -> (B, O, L)."""
    k = w.shape[2]
    xp = np.pad(x, ((0, 0), (0, 0), (k // 2, k // 2)))
    windows = sliding_window_view(xp, k, axis=2)            # (B, C, L, K)
    return np.einsum("bclk,ock->bol", windows, w, optimize=True) + b[None, :, None]


def maxpool2(x):
    length = x.shape[2] // 2 * 2
    return x[:, :, :length].reshape(x.shape[0], x.shape[1], -1, 2).max(axis=3)


def softmax(z):
    e = np.exp(z - z.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


class BeatCNN:
    def __init__(self, weights, meta):
        shapes = expected_shapes()
        for key, shape in shapes.items():
            if key not in weights or tuple(weights[key].shape) != shape:
                raise ValueError(f"weight {key}: expected shape {shape}")
        if (tuple(meta.get("classes", CLASSES)) != CLASSES or meta.get("beat_len", BEAT_LEN) != BEAT_LEN
                or tuple(meta.get("features", BEAT_FEATURES)) != BEAT_FEATURES):
            raise ValueError("model was trained for different classes, beat length or features")
        self.w = {k: np.asarray(weights[k], dtype=np.float32) for k in shapes}
        self.meta = meta
        self.threshold = float(meta.get("threshold", DEFAULT_THRESHOLD))
        self.ectopic_classes = tuple(meta.get("ectopic_classes", DEFAULT_ECTOPIC))
        if not set(self.ectopic_classes) <= set(CLASSES[1:]):
            raise ValueError(f"ectopic_classes must be among {CLASSES[1:]}")
        self.name = f"{meta.get('name', 'ecg_cnn')} ({meta.get('trained', 'unknown date')})"

    @classmethod
    def load(cls, path=MODEL_PATH):
        with np.load(path, allow_pickle=False) as data:
            meta = json.loads(str(data["meta"])) if "meta" in data.files else {}
            weights = {k: data[k] for k in data.files if k != "meta"}
        return cls(weights, meta)

    def logits(self, beats, feats):
        x = np.asarray(beats, dtype=np.float32)
        for name, _, _, _, pool in CONV_LAYERS:
            x = np.maximum(conv1d(x, self.w[f"{name}.weight"], self.w[f"{name}.bias"]), 0)
            if pool:
                x = maxpool2(x)
        f = np.concatenate([x.mean(axis=2), x.max(axis=2), np.asarray(feats, dtype=np.float32)], axis=1)
        h = np.maximum(f @ self.w["fc1.weight"].T + self.w["fc1.bias"], 0)
        return h @ self.w["fc2.weight"].T + self.w["fc2.bias"]

    def predict_proba(self, beats, feats):
        """Class probabilities, shape (n_beats, 4), columns in CLASSES order."""
        if len(beats) == 0:
            return np.zeros((0, len(CLASSES)), dtype=np.float32)
        return softmax(self.logits(beats, feats).astype(np.float64)).astype(np.float32)


_cache = {}


def get_model(path=MODEL_PATH):
    """The loaded model, or None when the file is missing or invalid (rules-only mode)."""
    path = Path(path)
    if path not in _cache:
        model = None
        if path.exists():
            try:
                model = BeatCNN.load(path)
                log.info("CNN loaded: %s, threshold %.2f", model.name, model.threshold)
            except Exception as exc:  # a bad file must never stop the server
                log.warning("CNN not used, %s could not be loaded: %s", path.name, exc)
        else:
            log.warning("CNN not used, %s not found: rule-based classification only", path)
        _cache[path] = model
    return _cache[path]
