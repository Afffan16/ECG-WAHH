"""Rhythm check for short, 8-bit, 250 Hz ECG recordings: rules first, then the CNN.

Decision order (the first rule that matches wins):
  1. Flat or clipped signal                                  -> POOR_SIGNAL
  2. Fewer than 2 beats found                                -> POOR_SIGNAL
  3. Beats differ in shape:
       the CNN marks the odd beats as ectopic and
       the remaining beats look alike                        -> ECTOPIC_BEATS
       otherwise                                             -> POOR_SIGNAL
  4. The CNN marks any beat as ectopic                       -> ECTOPIC_BEATS
  5. (longest R-R - shortest R-R) / mean R-R > 0.20          -> IRREGULAR
  6. Below 50 BPM -> BRADYCARDIA, above 100 BPM -> TACHYCARDIA, otherwise NORMAL

"Ectopic" means P(V) + P(F) >= the model's threshold (0.93 for the shipped model; see
ml/results/training_report.md). The CNN comes before the R-R rule because a premature
ventricular beat followed by a pause also makes the rhythm irregular, and the CNN label is
the more specific one. Without a model file (or with use_cnn=False), steps 3 and 4 reduce
to the rules of plan B4.3.
"""
import logging

import numpy as np

import cnn_model
import ecg_signal as sig

BRADY_BPM = 50
TACHY_BPM = 100
IRREGULAR_RATIO = 0.20   # (longest RR - shortest RR) / mean RR
MIN_BEAT_CORR = 0.7      # every beat must resemble the average beat
MIN_STD = 2.0            # counts; below this the signal is flat
RAIL_LOW, RAIL_HIGH = 2, 166  # AD8232 output limits: 0 V and 3.3 V read as 0 and ~168 (5 V ADC, 8-bit)
MAX_CLIPPED = 0.05       # fraction of samples allowed at the limits
CODES = {"NORMAL": 0, "BRADYCARDIA": 1, "TACHYCARDIA": 1, "IRREGULAR": 1,
         "ECTOPIC_BEATS": 1, "POOR_SIGNAL": 2}

log = logging.getLogger(__name__)


def _result(label, bpm=None, **details):
    code = CODES[label]
    return {"label": label, "code": code, "abnormal": code == 1,
            "bpm": None if bpm is None else round(float(bpm), 1), "details": details}


def signal_quality(x):
    """(usable, clipped fraction) for raw 8-bit samples."""
    x = np.asarray(x, dtype=float)
    clipped = float(np.mean((x <= RAIL_LOW) | (x >= RAIL_HIGH)))
    return bool(x.std() >= MIN_STD and clipped <= MAX_CLIPPED), clipped


def _run_cnn(prep, model):
    """(indices of ectopic beats, details dict).

    A beat is ectopic when the probabilities of the model's ectopic classes (V and F for the
    shipped model, see its training report) add up to at least the model's threshold.
    """
    windows = sig.beat_windows(prep)
    probs = model.predict_proba(windows, sig.beat_features(prep, windows))
    cols = [cnn_model.CLASSES.index(c) for c in model.ectopic_classes]
    ectopic, beats = set(), []
    for i, (peak, row) in enumerate(zip(prep.peaks, probs)):
        k = int(np.argmax(row))
        p_ectopic = float(row[cols].sum())
        if p_ectopic >= model.threshold:
            ectopic.add(i)
        beats.append({"t": round(float(peak) / prep.fs, 3), "class": cnn_model.CLASSES[k],
                      "p": round(float(row[k]), 3), "p_ectopic": round(p_ectopic, 3)})
    info = {"model": model.name, "threshold": model.threshold, "beats": beats,
            "ectopic_beats": len(ectopic)}
    return ectopic, info


def classify(samples, fs=250, use_cnn=True):
    x = np.asarray(samples, dtype=float)

    # 1. Signal quality: flat line, or stuck at the AD8232's output limits
    usable, clipped = signal_quality(x)
    if not usable:
        return _result("POOR_SIGNAL", reason="flat or clipped signal", clipped=round(clipped, 3))

    # 2. Band-pass 0.5-40 Hz, flip if inverted, find R peaks (shared with the CNN training)
    prep = sig.prepare(x, fs)
    peaks = prep.peaks
    if len(peaks) < 2:
        return _result("POOR_SIGNAL", reason="fewer than 2 beats found")

    rr = np.diff(peaks) / fs
    bpm = 60.0 / rr.mean()
    irregularity = float((rr.max() - rr.min()) / rr.mean()) if len(rr) >= 2 else 0.0
    details = {"rr_s": [round(v, 3) for v in rr.tolist()], "irregularity": round(irregularity, 3)}

    # 3. CNN: one class per beat (skipped when no model is available)
    ectopic = set()
    model = cnn_model.get_model() if use_cnn else None
    if model is not None:
        try:
            ectopic, details["cnn"] = _run_cnn(prep, model)
        except Exception as exc:  # the rules still give a result
            log.exception("CNN failed; using the rules only")
            details["cnn"] = {"error": str(exc)}
    else:
        details["cnn"] = "not used"

    # 4. Real beats look alike; noise spikes don't. An ectopic beat also looks different,
    #    so the CNN may explain the mismatch if the remaining beats look alike.
    corr = sig.min_beat_correlation(sig.shape_windows(prep))
    if corr is not None and corr < MIN_BEAT_CORR:
        others = set(range(len(peaks))) - ectopic
        others_corr = sig.min_beat_correlation(sig.shape_windows(prep, keep=others))
        if ectopic and others_corr is not None and others_corr >= MIN_BEAT_CORR:
            return _result("ECTOPIC_BEATS", bpm, min_corr=round(corr, 2), **details)
        return _result("POOR_SIGNAL", reason="beats differ in shape", min_corr=round(corr, 2), **details)

    # 5. CNN beat classes, then rhythm, then rate
    if ectopic:
        return _result("ECTOPIC_BEATS", bpm, **details)
    if irregularity > IRREGULAR_RATIO:
        return _result("IRREGULAR", bpm, **details)
    if bpm < BRADY_BPM:
        return _result("BRADYCARDIA", bpm, **details)
    if bpm > TACHY_BPM:
        return _result("TACHYCARDIA", bpm, **details)
    return _result("NORMAL", bpm, **details)
