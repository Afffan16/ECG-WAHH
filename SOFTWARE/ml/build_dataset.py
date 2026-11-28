"""Build the CNN training and test sets from MIT-BIH, in the device's format.

Every 3-second window goes through the same steps as a real recording:
  MIT-BIH lead MLII (360 Hz, mV)
  -> device_format.py: AD8232 filter, 250 Hz, Uno moving average, 8-bit counts, with random
     gain, offset, polarity, noise and baseline wander so the model sees device-like variation
  -> classifier.signal_quality(): windows the server would reject are skipped
  -> ecg_signal.prepare(), beat_windows(), beat_features(): the exact code the server runs
Each detected beat takes the AAMI class of the nearest MIT-BIH beat annotation within 150 ms.
Beats of class Q and detections with no annotation nearby are left out.

Split by patient (de Chazal et al. 2004): DS1 for training and validation, DS2 for testing.

Output (git-ignored): ml/data/beats_ds1.npz and ml/data/beats_ds2.npz
usage (from SOFTWARE):  server\\.venv\\Scripts\\python.exe ml\\build_dataset.py
"""
import argparse
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

SOFTWARE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOFTWARE / "server"))  # the shared signal code lives in server/

import ecg_signal as sig  # noqa: E402
import physionet  # noqa: E402
from classifier import signal_quality  # noqa: E402
from cnn_model import CLASSES  # noqa: E402
from device_format import BASELINE, COUNTS_PER_MV, FS, ad8232_filter, resample_to_device, uno_adc  # noqa: E402

DATA = SOFTWARE / "ml" / "data"
WINDOW = int(3.0 * FS)
MATCH_TOL = int(0.15 * FS)


def ensure_mitdb():
    """Put the 48 MIT-BIH records in ml/data/mitdb: from mitdb.zip if present, else download."""
    dest = physionet.LOCAL_DIR
    if (dest / "234.atr").exists():
        return
    dest.mkdir(parents=True, exist_ok=True)
    zpath = DATA / "mitdb.zip"
    if zpath.exists():
        print(f"Extracting {zpath.name} ...")
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                name = Path(info.filename).name
                if name[:3].isdigit() and name.endswith((".hea", ".dat", ".atr")):
                    (dest / name).write_bytes(z.read(info))
    else:
        import wfdb
        print("Downloading MIT-BIH from PhysioNet (about 100 MB) ...")
        wfdb.dl_database("mitdb", str(dest))


def device_window(mv, rng):
    """One 3-second window (already AD8232-filtered, mV) -> device counts with random variation."""
    t = np.arange(len(mv)) / FS
    if rng.random() < 0.25:                      # electrodes swapped
        mv = -mv
    mv = mv + rng.uniform(0, 0.15) * np.sin(2 * np.pi * rng.uniform(0.1, 0.4) * t + rng.uniform(0, 6.28))
    mv = mv + rng.normal(0, rng.uniform(0, 0.02), len(mv))
    return uno_adc(mv, gain=COUNTS_PER_MV * rng.uniform(0.6, 1.4), baseline=rng.uniform(72, 96))


def process_record(record, stride, rng, vary):
    x = ad8232_filter(resample_to_device(physionet.read_mlii(record), physionet.MITDB_FS))
    samples, symbols, _ = physionet.read_annotations(record)
    keep = [i for i, s in enumerate(symbols) if s in physionet.AAMI]
    ann_t = np.round(samples[keep] * FS / physionet.MITDB_FS).astype(int)
    ann_c = [physionet.AAMI[symbols[i]] for i in keep]

    beats, feats, labels, windows, times = [], [], [], [], []
    stats = {"windows": 0, "skipped": 0, "unmatched": 0, "q": 0}
    for start in range(0, len(x) - WINDOW + 1, stride):
        counts = device_window(x[start:start + WINDOW], rng) if vary else uno_adc(x[start:start + WINDOW])
        prep = sig.prepare(counts, FS) if signal_quality(counts)[0] else None
        if prep is None or len(prep.peaks) < 2:
            stats["skipped"] += 1
            continue
        stats["windows"] += 1
        b = sig.beat_windows(prep)
        f = sig.beat_features(prep, b)
        for j, p in enumerate(prep.peaks + start):
            k = int(np.searchsorted(ann_t, p))
            near = min((c for c in (k - 1, k) if 0 <= c < len(ann_t)), key=lambda c: abs(ann_t[c] - p))
            if abs(ann_t[near] - p) > MATCH_TOL:
                stats["unmatched"] += 1
                continue
            if ann_c[near] not in CLASSES:
                stats["q"] += 1
                continue
            beats.append(b[j])
            feats.append(f[j])
            labels.append(CLASSES.index(ann_c[near]))
            windows.append(start)
            times.append(p / FS)
    arrays = {"beats": np.array(beats, dtype=np.float32).reshape(-1, sig.BEAT_CHANNELS, sig.BEAT_LEN),
              "feats": np.array(feats, dtype=np.float32).reshape(-1, len(sig.BEAT_FEATURES)),
              "y": np.array(labels, dtype=np.int8), "window": np.array(windows, dtype=np.int32),
              "t": np.array(times, dtype=np.float32)}
    return arrays, stats


def build(records, stride_s, vary, seed, out):
    parts = []
    for record in records:
        t0 = time.time()
        arrays, stats = process_record(record, int(stride_s * FS), np.random.default_rng(seed + int(record)), vary)
        arrays["record"] = np.full(len(arrays["y"]), int(record), dtype=np.int16)
        parts.append(arrays)
        counts = np.bincount(arrays["y"], minlength=len(CLASSES))
        print(f"  {record}: {stats['windows']} windows ({stats['skipped']} skipped), beats "
              + " ".join(f"{c}={n}" for c, n in zip(CLASSES, counts))
              + f", unmatched {stats['unmatched']}, Q {stats['q']}  ({time.time() - t0:.1f} s)")
    data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    np.savez(out, **data)
    counts = np.bincount(data["y"], minlength=len(CLASSES))
    print(f"-> {out.name}: {len(data['y'])} beats, " + " ".join(f"{c}={n}" for c, n in zip(CLASSES, counts)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train-stride", type=float, default=1.5, help="window step in DS1 (s); overlap = more data")
    ap.add_argument("--test-stride", type=float, default=3.0, help="window step in DS2 (s)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    ensure_mitdb()
    DATA.mkdir(parents=True, exist_ok=True)
    print("DS1 (training and validation), with device-like variation:")
    build(physionet.DS1, args.train_stride, True, args.seed, DATA / "beats_ds1.npz")
    print("DS2 (test), standard device conversion:")
    build(physionet.DS2, args.test_stride, False, args.seed, DATA / "beats_ds2.npz")


if __name__ == "__main__":
    main()
