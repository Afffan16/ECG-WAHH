"""Signal processing shared by the rule classifier, the CNN and the CNN training-set builder.

Every recording goes through prepare(): device recordings on the server, and 3-second
MIT-BIH windows in ml/build_dataset.py. Using one implementation for both is how this
project makes training and inference see the same kind of signal (plan 2.1 and 12.1).
"""
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

FS = 250                    # device sample rate (Hz)
BAND_HZ = (0.5, 40.0)       # removes baseline wander and high-frequency noise
MIN_RR_S = 0.25             # R peaks are at least 250 ms apart (at most 240 BPM)
PEAK_REL_HEIGHT = 0.5       # R peaks are taller than half the 99th percentile
SLOPE_HALF_WIDTH_S = 0.04   # steepest slope is searched within +-40 ms of each peak
QRS_SLOPE_RATIO = 0.2       # peaks with < 20 % of the typical QRS slope are P or T waves
T_WAVE_WINDOW_S = 0.36      # Pan-Tompkins T-wave rule: a peak this soon after a beat...
T_WAVE_SLOPE_RATIO = 0.5    # ...with less than half of that beat's slope is its T wave
OPPOSITE_HEIGHT_RATIO = 0.8  # a complex pointing the other way (often a ventricular beat) counts
OPPOSITE_SLOPE_RATIO = 0.7   # if it is as tall and nearly as steep as the typical R peak
SHAPE_HALF_WIDTH_S = 0.1    # +-100 ms around each R peak for the beat-shape check

# CNN input: one window per R peak, 256 ms before to 512 ms after it, in two channels:
#   0: the beat, divided by the recording's median R height
#   1: the beat minus the recording's median beat (how much it differs from its neighbours)
# Channel 1 and the template correlation do not depend on what one patient's normal beat
# looks like, which helps on patients the model never saw.
PRE, POST = 64, 128
BEAT_LEN = PRE + POST       # 192 samples
BEAT_CHANNELS = 2
BEAT_CLIP = 5.0             # in units of the recording's median R height
BEAT_FEATURES = ("pre_rr_ratio", "post_rr_ratio", "has_pre", "has_post", "mean_rr_s", "template_corr")


@dataclass
class Prepared:
    y: np.ndarray       # band-passed signal, flipped so that R peaks point up
    peaks: np.ndarray   # R-peak sample indices into y
    fs: int


_filters = {}


def bandpass(x, fs=FS):
    """Zero-phase Butterworth band-pass (order 2) after removing the mean."""
    if fs not in _filters:
        _filters[fs] = butter(2, BAND_HZ, btype="bandpass", fs=fs)
    b, a = _filters[fs]
    x = np.asarray(x, dtype=float)
    return filtfilt(b, a, x - x.mean())


def orient(y, fs=FS):
    """Flip the signal so that most beats point up (RA and LA swapped).

    Each beat's largest deflection votes with its sign. The plan's rule (flip when the
    single largest deflection is negative) is only the tie-break: on its own, one big
    inverted ventricular beat would flip a recording of upright normal beats.
    """
    a = np.abs(y)
    dominant, _ = find_peaks(a, height=PEAK_REL_HEIGHT * np.percentile(a, 99), distance=int(MIN_RR_S * fs))
    up = int((y[dominant] > 0).sum())
    down = len(dominant) - up
    if up != down:
        return -y if down > up else y
    return -y if abs(y.min()) > abs(y.max()) else y


def _steepness(y, peaks, fs):
    """Steepest slope within +-40 ms of each peak."""
    slope = np.abs(np.gradient(y))
    w = int(SLOPE_HALF_WIDTH_S * fs)
    return np.array([slope[max(p - w, 0):p + w + 1].max() for p in peaks])


def find_r_peaks(y, fs=FS):
    """R peaks: tall, at least 250 ms apart, and steep like a QRS complex.

    Height and spacing alone (plan B4.3) also accept a tall T wave 250-400 ms after the
    R peak as a beat. On MIT-BIH records 111, 113, 117 and 232 that happens on almost
    every beat and doubles the BPM. The two slope rules remove these T waves; on 14
    test records they cut false detections from 5,112 to 861 and kept 99 % of the
    ventricular beats whose QRS points the same way as the normal beats.

    Ventricular beats often point the other way. A complex below the baseline that is at
    least as tall (x0.8) and nearly as steep (x0.7) as the typical R peak, and 250 ms
    from any other beat, is added as a beat; on 16 MIT-BIH records this found 19 % more
    ventricular beats.
    """
    gap = int(MIN_RR_S * fs)
    peaks, _ = find_peaks(y, height=PEAK_REL_HEIGHT * np.percentile(y, 99), distance=gap)
    if len(peaks) < 2:
        return peaks
    steep = _steepness(y, peaks, fs)
    keep = steep >= QRS_SLOPE_RATIO * np.percentile(steep, 80)
    last = None
    for i in np.flatnonzero(keep):
        if (last is not None and peaks[i] - peaks[last] < T_WAVE_WINDOW_S * fs
                and steep[i] < T_WAVE_SLOPE_RATIO * steep[last]):
            keep[i] = False
        else:
            last = i
    peaks, steep = peaks[keep], steep[keep]

    inverted, _ = find_peaks(-y, height=OPPOSITE_HEIGHT_RATIO * np.median(y[peaks]), distance=gap)
    if len(inverted):
        inverted = inverted[_steepness(y, inverted, fs) >= OPPOSITE_SLOPE_RATIO * np.median(steep)]
        inverted = [q for q in inverted if np.min(np.abs(peaks - q)) >= gap]
        if inverted:
            peaks = np.sort(np.concatenate([peaks, np.asarray(inverted, dtype=peaks.dtype)]))
    return peaks


def prepare(samples, fs=FS):
    y = orient(bandpass(samples, fs), fs)
    return Prepared(y=y, peaks=find_r_peaks(y, fs), fs=fs)


def shape_windows(prep, keep=None):
    """+-100 ms around each R peak, for peaks far enough from both ends.

    keep: optional set of beat indices to use. Returns a list of 1-D arrays.
    """
    w = int(SHAPE_HALF_WIDTH_S * prep.fs)
    n = len(prep.y)
    return [prep.y[p - w:p + w] for i, p in enumerate(prep.peaks)
            if (keep is None or i in keep) and w <= p < n - w]


def min_beat_correlation(windows):
    """Smallest correlation between any beat and the average beat; None if fewer than 2 beats."""
    if len(windows) < 2:
        return None
    template = np.mean(windows, axis=0)
    corrs = []
    for beat in windows:
        c = np.corrcoef(beat, template)[0, 1]
        corrs.append(float(c) if np.isfinite(c) else -1.0)
    return min(corrs)


def beat_windows(prep):
    """CNN beat input, shape (n_beats, BEAT_CHANNELS, BEAT_LEN), float32.

    The signal is divided by the median R height (absolute value) of the recording, so a
    normal beat peaks near 1. Samples outside the recording are zero (the filtered baseline).
    """
    y, peaks = prep.y, prep.peaks
    beats = np.zeros((len(peaks), BEAT_LEN), dtype=np.float32)
    if len(peaks) == 0:
        return np.zeros((0, BEAT_CHANNELS, BEAT_LEN), dtype=np.float32)
    scale = float(np.median(np.abs(y[peaks])))
    if scale <= 0:
        scale = float(np.max(np.abs(y))) or 1.0
    yn = y / scale
    for i, p in enumerate(peaks):
        lo, hi = p - PRE, p + POST
        src_lo, src_hi = max(lo, 0), min(hi, len(yn))
        beats[i, src_lo - lo:src_hi - lo] = yn[src_lo:src_hi]
    np.clip(beats, -BEAT_CLIP, BEAT_CLIP, out=beats)
    template = np.median(beats, axis=0)
    return np.stack([beats, beats - template], axis=1).astype(np.float32)


def beat_features(prep, windows):
    """Per-beat features, shape (n_beats, 6), float32. Columns: BEAT_FEATURES.

    R-R intervals relative to the recording's mean R-R (1.0 when there is no neighbour),
    flags for whether a neighbour exists, the mean R-R in seconds, and the correlation of
    the beat with the median beat over +-100 ms around the R peak.
    """
    peaks, fs = prep.peaks, prep.fs
    n = len(peaks)
    feats = np.zeros((n, len(BEAT_FEATURES)), dtype=np.float32)
    feats[:, 0:2] = 1.0
    if n == 0:
        return feats
    w = int(SHAPE_HALF_WIDTH_S * fs)
    core = windows[:, 0, PRE - w:PRE + w]
    template = np.median(core, axis=0)
    for i in range(n):
        c = np.corrcoef(core[i], template)[0, 1] if n >= 2 else 1.0
        feats[i, 5] = c if np.isfinite(c) else 0.0
    if n < 2:
        return feats
    rr = np.diff(peaks) / fs
    mean_rr = float(rr.mean())
    for i in range(n):
        if i > 0:
            feats[i, 0] = rr[i - 1] / mean_rr
            feats[i, 2] = 1.0
        if i < n - 1:
            feats[i, 1] = rr[i] / mean_rr
            feats[i, 3] = 1.0
        feats[i, 4] = mean_rr
    return feats
