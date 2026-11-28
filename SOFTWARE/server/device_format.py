"""Convert an ECG in millivolts into what the device sends: 250 Hz, 8-bit AD8232 counts.

The chain copies the hardware:
  AD8232 board   gain 1100 (1.1 V per mV), 0.5-40 Hz band-pass, output 0-3.3 V around 1.65 V
  Uno ADC        5 V reference, 10-bit, 5-point moving average in the ISR, divided down to 8 bits
So 1 mV is about 56 counts, the baseline sits near 84 and the output can't exceed 168 (3.3 V).
"""
from fractions import Fraction

import numpy as np
from scipy.signal import butter, lfilter, lfilter_zi, resample_poly

FS = 250
COUNTS_PER_MV = 56.0   # 1.1 V per mV / (5 V / 256 counts)
BASELINE = 84.0        # 1.65 V
RAIL = 168             # 3.3 V: the AD8232 output can't go higher

_AD8232_BA = butter(2, (0.5, 40.0), btype="bandpass", fs=FS)


def resample_to_device(mv, fs_in):
    """Resample to 250 Hz (for MIT-BIH: 360 Hz x 25/36)."""
    if fs_in == FS:
        return np.asarray(mv, dtype=float)
    ratio = Fraction(FS, int(round(fs_in))).limit_denominator(1000)
    return resample_poly(np.asarray(mv, dtype=float), ratio.numerator, ratio.denominator)


def ad8232_filter(mv250):
    """Causal 0.5-40 Hz band-pass, like the analog filters on the AD8232 board.

    The filter starts in its steady state for the first sample, so a DC offset in the
    input does not cause a start-up transient.
    """
    b, a = _AD8232_BA
    x = np.asarray(mv250, dtype=float)
    if len(x) == 0:
        return x
    y, _ = lfilter(b, a, x, zi=lfilter_zi(b, a) * x[0])
    return y


def uno_adc(mv250, gain=COUNTS_PER_MV, baseline=BASELINE):
    """AD8232 output in mV -> the Uno's 8-bit samples (5-point moving average, clipped at the rails)."""
    counts = baseline + gain * np.asarray(mv250, dtype=float)
    padded = np.concatenate([np.full(4, counts[0]), counts]) if len(counts) else counts
    averaged = np.convolve(padded, np.ones(5) / 5, mode="valid")
    return np.clip(np.floor(averaged), 0, RAIL).astype(int)


def mv_to_device(mv, fs_in, gain=COUNTS_PER_MV, baseline=BASELINE, settle_s=0.0):
    """Full chain. settle_s seconds at the start are used to settle the filter, then dropped."""
    x = ad8232_filter(resample_to_device(mv, fs_in))
    x = x[int(round(settle_s * FS)):]
    return uno_adc(x, gain=gain, baseline=baseline)
