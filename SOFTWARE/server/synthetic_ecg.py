"""Synthetic ECG recordings for tests, the device simulator and the Proteus file.

Each beat is a sum of Gaussian bumps for the P, Q, R, S and T waves. A premature
ventricular beat has no P wave, a wide QRS and a T wave of opposite sign.
The output of synth_counts() is in the device format (250 Hz, 8-bit counts).
"""
import numpy as np

from device_format import FS, uno_adc

# (offset from the R peak in s, amplitude in mV, width in s)
NORMAL_BEAT = ((-0.20, 0.15, 0.025),   # P
               (-0.03, -0.10, 0.008),  # Q
               (0.00, 1.00, 0.010),    # R
               (0.03, -0.25, 0.010),   # S
               (0.25, 0.30, 0.040))    # T
PVC_BEAT = ((0.00, 1.30, 0.032),
            (0.06, -0.35, 0.030),
            (0.32, -0.45, 0.060))


def r_times(seconds=3.0, bpm=72.0, first_r=0.3, rr=None):
    """R-peak times in seconds, from a fixed rate or an explicit list of R-R intervals."""
    if rr is None:
        rr = [60.0 / bpm] * int(seconds * bpm / 60.0 + 2)
    times, t = [], first_r
    for interval in [0.0, *rr]:
        t += interval
        if t >= seconds:
            break
        times.append(t)
    return times


def synth_mv(seconds=3.0, fs=FS, bpm=72.0, rr=None, first_r=0.3, r_mv=1.0, invert=False,
             wander_mv=0.0, noise_mv=0.0, pvc_beats=(), pvc_shape=PVC_BEAT, seed=0):
    """ECG in millivolts. pvc_beats: indices of beats drawn with pvc_shape instead of a normal beat."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(round(seconds * fs))) / fs
    x = np.zeros_like(t)
    for k, tr in enumerate(r_times(seconds, bpm, first_r, rr)):
        for offset, amp, width in (pvc_shape if k in pvc_beats else NORMAL_BEAT):
            x += r_mv * amp * np.exp(-((t - tr - offset) ** 2) / (2 * width ** 2))
    if wander_mv:
        x += wander_mv * np.sin(2 * np.pi * 0.3 * t)
    if noise_mv:
        x += rng.normal(0.0, noise_mv, len(t))
    return -x if invert else x


def synth_counts(**kwargs):
    """Synthetic recording in the device format: list of ints, 0-168."""
    return uno_adc(synth_mv(**kwargs)).tolist()
