"""Plot device beats next to MIT-BIH training beats (plan 12.1 step 4).

Both come out of ecg_signal.beat_windows(), so with a correct pipeline they look alike:
the R peak at 0 ms with a height near 1, the T wave 200-400 ms later. If your device
beats look very different (upside down, much wider, much noisier), fix that before
trusting the CNN on them.

usage (from SOFTWARE):
  server\\.venv\\Scripts\\python.exe ml\\compare_beats.py --id 4821     a stored device recording
  server\\.venv\\Scripts\\python.exe ml\\compare_beats.py --synthetic   a synthetic recording
Writes ml/results/beat_comparison.png
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

SOFTWARE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOFTWARE / "server"))

import ecg_signal as sig  # noqa: E402
from cnn_model import CLASSES  # noqa: E402


def device_samples(args):
    if args.synthetic:
        from synthetic_ecg import synth_counts
        return synth_counts(bpm=72, noise_mv=0.02), "synthetic 72 BPM recording"
    con = sqlite3.connect(Path(args.db).resolve().as_uri() + "?mode=ro", uri=True)
    row = con.execute("SELECT samples, label FROM records WHERE id = ?", (args.id,)).fetchone()
    con.close()
    if row is None:
        sys.exit(f"No record {args.id} in {args.db}")
    return json.loads(row[0]), f"device record {args.id} ({row[1]})"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--id", type=int, help="sample ID of a stored recording")
    src.add_argument("--synthetic", action="store_true")
    ap.add_argument("--db", default=str(SOFTWARE / "server" / "ecg.db"))
    ap.add_argument("--out", type=Path, default=SOFTWARE / "ml" / "results" / "beat_comparison.png")
    args = ap.parse_args()

    data = SOFTWARE / "ml" / "data" / "beats_ds1.npz"
    if not data.exists():
        sys.exit(f"{data} not found. Run ml/build_dataset.py first.")
    with np.load(data) as d:
        beats, y = d["beats"][:, 0, :], d["y"]      # channel 0: the normalised beat
    rng = np.random.default_rng(0)
    t_ms = (np.arange(sig.BEAT_LEN) - sig.PRE) * 1000 / sig.FS

    samples, title = device_samples(args)
    prep = sig.prepare(samples, sig.FS)
    dev = sig.beat_windows(prep)[:, 0, :]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for k, color in ((0, "tab:blue"), (2, "tab:red")):
        sel = beats[y == k]
        sel = sel[rng.choice(len(sel), min(2000, len(sel)), replace=False)]
        lo, mid, hi = np.percentile(sel, [10, 50, 90], axis=0)
        ax1.fill_between(t_ms, lo, hi, color=color, alpha=0.2)
        ax1.plot(t_ms, mid, color=color, label=f"class {CLASSES[k]} median (10-90 % band)")
    ax1.set_title("MIT-BIH training beats (device format)")
    for b in dev:
        ax2.plot(t_ms, b, color="0.6", lw=0.8)
    if len(dev):
        ax2.plot(t_ms, dev.mean(axis=0), color="k", label=f"mean of {len(dev)} beats")
    ax2.set_title(title)
    for ax in (ax1, ax2):
        ax.axvline(0, color="0.8", lw=0.8)
        ax.set_xlabel("time from R peak (ms)")
        ax.legend(loc="upper right", fontsize=8)
    ax1.set_ylabel("signal / median R height")
    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=120)
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
