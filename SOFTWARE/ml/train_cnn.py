"""Train the 1D CNN on MIT-BIH DS1, test it on DS2 (unseen patients) and export it for the server.

Steps
  1. Load ml/data/beats_ds1.npz and beats_ds2.npz (run build_dataset.py first).
  2. 4-fold cross-validation over the 22 DS1 patients: each fold trains on about 16 patients
     and predicts the others, so every DS1 beat gets a prediction from a model that never
     saw that patient ("out-of-fold" predictions).
  3. Pick the ectopic threshold on those predictions: the smallest value at which at most
     2 % of the 3-second windows without ventricular beats would be flagged.
     A beat counts as ectopic when P(V) + P(F) reaches the threshold (see ECTOPIC_CLASSES).
  4. Train the final model on all of DS1 (cross-entropy with 1/sqrt(frequency) class
     weights, Adam, cosine learning rate, fixed number of epochs).
  5. Report DS2: per-class precision, recall and F1, and window-level detection.
  6. Save server/models/ecg_cnn.npz and check that the NumPy inference matches PyTorch.

usage (from SOFTWARE):  server\\.venv\\Scripts\\python.exe ml\\train_cnn.py [--epochs 12] [--folds 4]
"""
import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import torch
from torch import nn

SOFTWARE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOFTWARE / "server"))

from cnn_model import CLASSES, CONV_LAYERS, HIDDEN, MODEL_PATH, N_FEATURES, BeatCNN  # noqa: E402
from ecg_signal import BEAT_CHANNELS, BEAT_FEATURES, BEAT_LEN, POST, PRE  # noqa: E402

DATA = SOFTWARE / "ml" / "data"
RESULTS = SOFTWARE / "ml" / "results"
ECTOPIC_CLASSES = ("V", "F")   # S and F are unreliable on unseen patients; premature S beats
                               # are caught by the IRREGULAR rule. F is a V/N fusion beat.
MAX_FALSE_ALARM = 0.02
THRESHOLDS = np.round(np.arange(0.50, 0.995, 0.01), 2)
K = len(CLASSES)
ECT = [CLASSES.index(c) for c in ECTOPIC_CLASSES]


class TorchBeatCNN(nn.Module):
    """Same layers and names as cnn_model.py, so the state_dict exports one-to-one."""

    def __init__(self):
        super().__init__()
        for name, cin, cout, k, _ in CONV_LAYERS:
            setattr(self, name, nn.Conv1d(cin, cout, k, padding=k // 2))
        self.fc1 = nn.Linear(N_FEATURES, HIDDEN)
        self.fc2 = nn.Linear(HIDDEN, K)
        self.drop = nn.Dropout(0.3)

    def forward(self, beats, feats):
        x = beats                                   # (batch, BEAT_CHANNELS, BEAT_LEN)
        for name, _, _, _, pool in CONV_LAYERS:
            x = torch.relu(getattr(self, name)(x))
            if pool:
                x = nn.functional.max_pool1d(x, 2)
        f = torch.cat([x.mean(dim=2), x.amax(dim=2), feats], dim=1)
        return self.fc2(self.drop(torch.relu(self.fc1(f))))


def load(name):
    path = DATA / name
    if not path.exists():
        sys.exit(f"{path} not found. Run ml/build_dataset.py first.")
    with np.load(path) as d:
        return {k: d[k] for k in d.files}


def subset(d, mask):
    return {k: v[mask] for k, v in d.items()}


def make_folds(d, k):
    """Patient-wise folds: records sorted by their number of V beats, dealt out in snake order."""
    records = np.unique(d["record"])
    v = [int(((d["record"] == r) & (d["y"] == CLASSES.index("V"))).sum()) for r in records]
    order = records[np.argsort(v)[::-1]]
    fold_of = {}
    for i, r in enumerate(order):
        lap, pos = divmod(i, k)
        fold_of[int(r)] = pos if lap % 2 == 0 else k - 1 - pos
    return np.array([fold_of[int(r)] for r in d["record"]]), fold_of


def train(d, args, label):
    torch.manual_seed(args.seed)
    counts = np.bincount(d["y"], minlength=K)
    weights = 1.0 / np.sqrt(np.maximum(counts, 1) / counts.sum())
    weights = weights / weights.mean()
    model = TorchBeatCNN()
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32))
    xb, xf = torch.from_numpy(d["beats"]), torch.from_numpy(d["feats"])
    y = torch.from_numpy(d["y"].astype(np.int64))
    t0 = time.time()
    for epoch in range(1, args.epochs + 1):
        model.train()
        perm = torch.randperm(len(y))
        total = 0.0
        for i in range(0, len(y), args.batch):
            idx = perm[i:i + args.batch]
            opt.zero_grad()
            loss = loss_fn(model(xb[idx], xf[idx]), y[idx])
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        sched.step()
        print(f"  {label} epoch {epoch:2d}/{args.epochs}  loss {total / len(y):.4f}  ({time.time() - t0:.0f} s)")
    return model, counts, weights


def predict(model, d, batch=4096):
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(d["y"]), batch):
            logits = model(torch.from_numpy(d["beats"][i:i + batch]), torch.from_numpy(d["feats"][i:i + batch]))
            out.append(torch.softmax(logits, dim=1).numpy())
    return np.concatenate(out) if out else np.zeros((0, K), dtype=np.float32)


def per_class(y, pred):
    cm = np.zeros((K, K), dtype=int)
    np.add.at(cm, (y, pred), 1)
    stats = {}
    for k, c in enumerate(CLASSES):
        tp = cm[k, k]
        fp, fn = cm[:, k].sum() - tp, cm[k, :].sum() - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        stats[c] = {"precision": round(float(precision), 3), "recall": round(float(recall), 3),
                    "f1": round(float(f1), 3), "support": int(cm[k].sum())}
    return cm, stats


def window_flags(d, probs, thr):
    """Per 3-s window: (contains an annotated V or F beat, flagged at this threshold)."""
    key = d["record"].astype(np.int64) * 10_000_000 + d["window"]
    _, inv = np.unique(key, return_inverse=True)
    n = inv.max() + 1
    truth, flag = np.zeros(n, bool), np.zeros(n, bool)
    np.logical_or.at(truth, inv, np.isin(d["y"], ECT))
    np.logical_or.at(flag, inv, probs[:, ECT].sum(axis=1) >= thr)
    return truth, flag


def window_stats(d, probs, thr):
    truth, flag = window_flags(d, probs, thr)
    return {"windows": int(len(truth)), "with_ventricular": int(truth.sum()),
            "sensitivity": round(float(flag[truth].mean()), 3) if truth.any() else None,
            "false_alarm_rate": round(float(flag[~truth].mean()), 3) if (~truth).any() else None,
            "ppv": round(float(truth[flag].mean()), 3) if flag.any() else None}


def choose_threshold(d, probs):
    for thr in THRESHOLDS:
        truth, flag = window_flags(d, probs, thr)
        if not (~truth).any() or flag[~truth].mean() <= MAX_FALSE_ALARM:
            return float(thr)
    return float(THRESHOLDS[-1])


def fmt_table(stats):
    lines = ["| Class | Precision | Recall | F1 | Beats |", "|---|---|---|---|---|"]
    for c in CLASSES:
        s = stats[c]
        lines.append(f"| {c} | {s['precision']:.3f} | {s['recall']:.3f} | {s['f1']:.3f} | {s['support']:,} |")
    return "\n".join(lines)


def fmt_cm(cm):
    lines = ["| annotation \\ CNN | " + " | ".join(CLASSES) + " |", "|---|" + "---|" * K]
    for k, c in enumerate(CLASSES):
        lines.append(f"| {c} | " + " | ".join(f"{v:,}" for v in cm[k]) + " |")
    return "\n".join(lines)


def fmt_windows(w, thr):
    return (f"- Windows: {w['windows']:,}, of which {w['with_ventricular']:,} contain an annotated V or F beat\n"
            f"- Sensitivity (those windows flagged at threshold {thr:.2f}): {w['sensitivity']}\n"
            f"- False-alarm rate (windows without V/F beats flagged): {w['false_alarm_rate']}\n"
            f"- Positive predictive value: {w['ppv']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--folds", type=int, default=4)
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    torch.set_num_threads(max(1, torch.get_num_threads()))

    ds1, ds2 = load("beats_ds1.npz"), load("beats_ds2.npz")
    fold, fold_of = make_folds(ds1, args.folds)
    print("Folds: " + "; ".join(f"{f}: " + ",".join(str(r) for r, g in fold_of.items() if g == f)
                                for f in range(args.folds)))

    oof = np.zeros((len(ds1["y"]), K), dtype=np.float32)
    for f in range(args.folds):
        model, _, _ = train(subset(ds1, fold != f), args, f"fold {f + 1}/{args.folds}")
        oof[fold == f] = predict(model, subset(ds1, fold == f))
    thr = choose_threshold(ds1, oof)
    cv_cm, cv_stats = per_class(ds1["y"], oof.argmax(axis=1))
    cv_win = window_stats(ds1, oof, thr)
    print(f"Cross-validation on DS1 (unseen patients):\n{fmt_table(cv_stats)}\nthreshold {thr:.2f}: {cv_win}")

    model, counts, weights = train(ds1, args, "final")
    p_test = predict(model, ds2)
    cm, test_stats = per_class(ds2["y"], p_test.argmax(axis=1))
    win_test = window_stats(ds2, p_test, thr)
    acc = float(np.trace(cm) / cm.sum())
    print(f"\nDS2 accuracy {acc:.3f}\n{fmt_table(test_stats)}\n{fmt_cm(cm)}\nDS2 windows: {win_test}")

    meta = {"name": "ecg_cnn", "version": 2, "trained": date.today().isoformat(),
            "classes": list(CLASSES), "ectopic_classes": list(ECTOPIC_CLASSES), "threshold": thr,
            "beat_len": BEAT_LEN, "channels": BEAT_CHANNELS, "pre": PRE, "post": POST,
            "features": list(BEAT_FEATURES), "epochs": args.epochs,
            "train_records": sorted(int(r) for r in np.unique(ds1["record"])),
            "test_records": sorted(int(r) for r in np.unique(ds2["record"])),
            "test": {"accuracy": round(acc, 3), "per_class": test_stats, "windows": win_test}}
    state = {k: v.detach().cpu().numpy().astype(np.float32) for k, v in model.state_dict().items()}
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez(MODEL_PATH, meta=np.array(json.dumps(meta)), **state)

    check = subset(ds2, np.arange(len(ds2["y"])) < 2000)
    diff = float(np.abs(BeatCNN.load(MODEL_PATH).predict_proba(check["beats"], check["feats"])
                        - predict(model, check)).max())
    print(f"Saved {MODEL_PATH} ({MODEL_PATH.stat().st_size / 1024:.0f} KB); "
          f"NumPy vs PyTorch max difference {diff:.2e}")
    if diff > 1e-4:
        sys.exit("NumPy inference does not match PyTorch: check cnn_model.py against TorchBeatCNN.")

    RESULTS.mkdir(parents=True, exist_ok=True)
    n_params = sum(int(v.size) for v in state.values())
    (RESULTS / "metrics.json").write_text(json.dumps(
        {**meta, "parameters": n_params, "cross_validation": {"per_class": cv_stats, "windows": cv_win,
                                                              "confusion_matrix": cv_cm.tolist(),
                                                              "folds": {str(r): g for r, g in fold_of.items()}},
         "confusion_matrix_ds2": cm.tolist(), "numpy_vs_torch_max_diff": diff,
         "training_beats": dict(zip(CLASSES, counts.tolist())),
         "class_weights": [round(float(w), 3) for w in weights], "batch": args.batch, "lr": args.lr},
        indent=2), encoding="utf-8")
    (RESULTS / "training_report.md").write_text(f"""# CNN training report

Generated by `ml/train_cnn.py` on {meta['trained']}. Model: `server/models/ecg_cnn.npz`, {n_params:,} weights.

- Data: 3-second MIT-BIH windows converted to the device format (`ml/build_dataset.py`), lead MLII,
  beats labelled with the AAMI classes N, S, V, F. Patient-wise split of de Chazal et al. (2004).
- Training: all 22 DS1 records, {len(ds1['y']):,} beats, {args.epochs} epochs.
- Threshold: {args.folds}-fold cross-validation over the DS1 patients. A beat counts as ectopic when
  P(V) + P(F) is at least **{thr:.2f}**, the smallest value at which at most {MAX_FALSE_ALARM:.0%} of the
  cross-validation windows without ventricular beats are flagged.
- Test: DS2, {len(ds2['y']):,} beats from {len(meta['test_records'])} patients the model never saw.

## DS2 per-beat results (accuracy {acc:.3f})

{fmt_table(test_stats)}

Confusion matrix (rows: MIT-BIH annotation, columns: CNN):

{fmt_cm(cm)}

## DS2 window-level results

This is the quantity behind the server's `ECTOPIC_BEATS` decision (together with the rules in
`classifier.py`): a window is flagged when any of its beats is ectopic by the threshold rule.

{fmt_windows(win_test, thr)}

## Cross-validation on DS1 (out-of-fold predictions)

{fmt_table(cv_stats)}

{fmt_windows(cv_win, thr)}

## How to read this

- V (ventricular ectopic) beats are detected well enough to be useful; S and F beats are not.
  This matches published inter-patient results: S beats look like normal beats, and with only
  3 seconds there are too few neighbours to judge prematurity reliably. That is why only
  P(V) + P(F) drives `ECTOPIC_BEATS`; premature S beats usually trigger `IRREGULAR` instead.
- These figures come from clinical Holter recordings converted to the device format. Expect lower
  accuracy on real AD8232 recordings (chest placement instead of lead MLII, more noise). Check your
  own recordings with `ml/compare_beats.py` and report both.
""", encoding="utf-8")
    print(f"Report written to {RESULTS / 'training_report.md'}")


if __name__ == "__main__":
    main()
