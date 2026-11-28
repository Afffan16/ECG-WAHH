"""Write an ECG waveform file for the Proteus FILE generator (plan A5).

Each line is "<time in s> <voltage>" at 1 kHz, shaped like the AD8232 output:
1.65 V baseline, 1.1 V per mV, limited to 0-3.3 V. Connect the FILE generator to A0
of the Uno model instead of the AD8232.

usage (from SOFTWARE/server):
  python make_proteus_ecg.py                             synthetic 72 BPM, 30 s -> ecg_proteus.txt
  python make_proteus_ecg.py --bpm 120 --seconds 20
  python make_proteus_ecg.py --record 221 --start 120    MIT-BIH excerpt (atrial fibrillation)
  python make_proteus_ecg.py --sep ,                     comma-separated, if your Proteus wants that
"""
import argparse
from pathlib import Path

import numpy as np
from scipy.signal import butter, lfilter, lfilter_zi, resample_poly

from synthetic_ecg import synth_mv

FS_OUT = 1000


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("ecg_proteus.txt"))
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--bpm", type=float, default=72.0)
    ap.add_argument("--record", help="MIT-BIH record, e.g. 100 (default: synthetic signal)")
    ap.add_argument("--start", type=float, default=60.0)
    ap.add_argument("--sep", default=" ")
    args = ap.parse_args()

    if args.record:
        import physionet
        a = int(args.start * physionet.MITDB_FS)
        mv = physionet.read_mlii(args.record, a, a + int(args.seconds * physionet.MITDB_FS))
        mv = resample_poly(mv - np.median(mv), 25, 9)          # 360 Hz -> 1000 Hz
        b, a_ = butter(2, (0.5, 40.0), btype="bandpass", fs=FS_OUT)  # AD8232 filters
        mv, _ = lfilter(b, a_, mv, zi=lfilter_zi(b, a_) * mv[0])
    else:
        mv = synth_mv(seconds=args.seconds, fs=FS_OUT, bpm=args.bpm, noise_mv=0.01)

    volts = np.clip(1.65 + 1.1 * mv, 0.0, 3.3)
    lines = [f"{i / FS_OUT:.3f}{args.sep}{v:.4f}" for i, v in enumerate(volts)]
    args.out.write_text("\n".join(lines) + "\n", encoding="ascii")
    print(f"{len(lines)} points ({len(lines) / FS_OUT:.1f} s, {volts.min():.2f}-{volts.max():.2f} V) "
          f"written to {args.out.resolve()}")


if __name__ == "__main__":
    main()
