"""MIT-BIH Arrhythmia Database (PhysioNet) access and conversion to the device format.

Records are read from SOFTWARE/ml/data/mitdb when ml/build_dataset.py has downloaded them,
otherwise they are streamed from PhysioNet (internet needed). wfdb is imported only when a
record is read, so the server itself runs without it.
"""
from pathlib import Path

import numpy as np

from device_format import FS, mv_to_device

MITDB_FS = 360
LOCAL_DIR = Path(__file__).resolve().parents[1] / "ml" / "data" / "mitdb"

# MIT-BIH beat symbols -> AAMI classes. Other symbols are not beats.
AAMI = {**dict.fromkeys("NLRej", "N"), **dict.fromkeys("AaJS", "S"),
        **dict.fromkeys("VE", "V"), "F": "F", **dict.fromkeys("/fQ", "Q")}

# Patient-wise split of de Chazal et al. (2004). Paced records are left out.
DS1 = ("101", "106", "108", "109", "112", "114", "115", "116", "118", "119", "122",
       "124", "201", "203", "205", "207", "208", "209", "215", "220", "223", "230")
DS2 = ("100", "103", "105", "111", "113", "117", "121", "123", "200", "202", "210",
       "212", "213", "214", "219", "221", "222", "228", "231", "232", "233", "234")
PACED = ("102", "104", "107", "217")


def _wfdb():
    try:
        import wfdb
    except ImportError as exc:
        raise SystemExit("wfdb is not installed. Run: python -m pip install -r requirements.txt") from exc
    return wfdb


def _source(record):
    record = str(record)
    if (LOCAL_DIR / f"{record}.hea").exists():
        return str(LOCAL_DIR / record), {}
    return record, {"pn_dir": "mitdb"}


def record_seconds(record):
    path, kw = _source(record)
    return _wfdb().rdheader(path, **kw).sig_len / MITDB_FS


def read_mlii(record, sampfrom=0, sampto=None):
    """Lead MLII in millivolts at 360 Hz. Record 114 stores MLII as its second signal."""
    wfdb = _wfdb()
    path, kw = _source(record)
    names = list(wfdb.rdheader(path, **kw).sig_name)
    channel = names.index("MLII") if "MLII" in names else 0
    rec = wfdb.rdrecord(path, sampfrom=sampfrom, sampto=sampto, channels=[channel], **kw)
    return rec.p_signal[:, 0].astype(float)


def read_annotations(record):
    """(sample indices at 360 Hz, symbols, aux notes) of the reference annotations."""
    path, kw = _source(record)
    ann = _wfdb().rdann(path, "atr", **kw)
    aux = [(note or "").rstrip("\x00") for note in ann.aux_note]
    return np.asarray(ann.sample), list(ann.symbol), aux


def rhythm_episodes(record, rhythm="(AFIB", annotations=None):
    """[(start_s, end_s), ...] for every episode of one rhythm, e.g. "(AFIB" or "(SBR"."""
    samples, symbols, aux = annotations or read_annotations(record)
    total = record_seconds(record)
    episodes, current, start = [], None, 0.0
    for s, sym, note in zip(samples, symbols, aux):
        if sym == "+" and note:
            if current == rhythm:
                episodes.append((start, s / MITDB_FS))
            current, start = note, s / MITDB_FS
    if current == rhythm:
        episodes.append((start, total))
    return episodes


def beats_between(record, start_s, end_s, annotations=None):
    """AAMI classes of the annotated beats in [start_s, end_s)."""
    samples, symbols, _ = annotations or read_annotations(record)
    t = samples / MITDB_FS
    return [AAMI[sym] for ti, sym in zip(t, symbols) if start_s <= ti < end_s and sym in AAMI]


def excerpt(record, start_s, seconds=3.0, settle_s=5.0):
    """A device-format excerpt (list of ints, 250 Hz) starting at start_s.

    Up to settle_s seconds before the excerpt are passed through the simulated AD8232
    filter first, as if the device had been running, then dropped.
    """
    settle = min(settle_s, start_s)
    a = int(round((start_s - settle) * MITDB_FS))
    b = int(round((start_s + seconds) * MITDB_FS))
    x = mv_to_device(read_mlii(record, a, b), MITDB_FS, settle_s=settle)
    return x[:int(round(seconds * FS))].tolist()
