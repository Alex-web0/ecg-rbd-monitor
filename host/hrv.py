"""R-peak detection and heart-rate-variability features (numpy only).

Used for CAP Sleep recordings (512 Hz) and for device CSVs (250 Hz) alike, so both go through one pipeline.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

WIN_S = 150.0          # analysis window: 5 sleep epochs of 30 s (RMSSD is valid from ~2 min, HF from 1 min)
MAX_CORRECTED = 0.05   # skip a window if more than 5 % of its beats are rejected (pre-set rule)


def bandpass(x, fs, lo, hi, chunk=2 ** 20, pad=4096):
    """Zero-phase band-pass with Butterworth-like (4th-order) magnitude, done in FFT chunks to bound memory."""
    x = np.asarray(x, dtype=np.float64)
    out, step = np.empty(len(x)), chunk - 2 * pad
    for s in range(0, len(x), step):
        a, b = max(0, s - pad), min(len(x), s + step + pad)
        seg = x[a:b] - x[a:b].mean()
        f = np.fft.rfftfreq(len(seg), 1 / fs)
        with np.errstate(divide="ignore"):
            gain = 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-9)) ** 8) / np.sqrt(1 + (f / hi) ** 8)
        y = np.fft.irfft(np.fft.rfft(seg) * gain, len(seg))
        m = min(step, len(x) - s)
        out[s:s + m] = y[s - a:s - a + m]
    return out


def detect_r_peaks(ecg, fs):
    """R-peak times in s. Energy-envelope detector, then parabolic interpolation for sub-sample timing."""
    bp = bandpass(ecg, fs, 5.0, 25.0)
    w = max(3, int(0.12 * fs))
    env = np.convolve(np.gradient(bp) ** 2, np.ones(w) / w, mode="same")
    blk = int(10 * fs)                                            # adaptive threshold per 10-s block
    lvl = np.array([np.percentile(env[i:i + blk], 98) for i in range(0, len(env), blk)])
    lvl = np.maximum(lvl, 0.5 * np.median(lvl))                  # floor: beat-free / leads-off blocks stay quiet
    thr = 0.3 * np.repeat(lvl, blk)[:len(env)]
    c = np.flatnonzero((env[1:-1] > env[:-2]) & (env[1:-1] >= env[2:]) & (env[1:-1] > thr[1:-1])) + 1
    keep = []
    for k in c:                                                   # 250 ms refractory period
        if keep and k - keep[-1] < 0.25 * fs:
            if env[k] > env[keep[-1]]:
                keep[-1] = k
        else:
            keep.append(k)
    h = int(0.08 * fs)
    keep = np.array([k for k in keep if h + 1 <= k < len(bp) - h - 1], dtype=int)
    if len(keep) < 3:
        return np.array([])
    win = sliding_window_view(bp, 2 * h + 1)[keep - h]
    pol = np.sign(np.median(win[np.arange(len(keep)), np.abs(win).argmax(1)])) or 1.0  # lead polarity
    idx = keep - h + (pol * win).argmax(1)
    y0, y1, y2 = pol * bp[idx - 1], pol * bp[idx], pol * bp[idx + 1]
    den = y0 - 2 * y1 + y2
    frac = np.where(np.abs(den) > 1e-12, 0.5 * (y0 - y2) / np.where(den == 0, 1, den), 0.0)
    return (idx + np.clip(frac, -0.5, 0.5)) / fs


def clean_rr(times, tol=0.2):
    """RR intervals (s), their end times, and a mask of plausible beats (0.3–2.0 s, within tol (20 %) of local median)."""
    rr = np.diff(times)
    if len(rr) < 11:
        return rr, times[1:], np.zeros(len(rr), bool)
    med = np.median(sliding_window_view(np.pad(rr, 5, mode="edge"), 11), axis=1)
    ok = (rr > 0.3) & (rr < 2.0) & (np.abs(rr - med) < tol * med)
    return rr, times[1:], ok


def band_powers(rr, t, ok, fs_i=4.0):
    """LF (0.04–0.15 Hz) and HF (0.15–0.40 Hz) power in ms² from the RR series resampled at 4 Hz."""
    grid = np.arange(t[ok][0], t[ok][-1], 1 / fs_i)
    x = np.interp(grid, t[ok], rr[ok] * 1000)
    x = x - np.polyval(np.polyfit(grid, x, 1), grid)
    win = np.hanning(len(x))
    p = np.abs(np.fft.rfft(x * win)) ** 2 / (fs_i * (win ** 2).sum()) * 2
    f = np.fft.rfftfreq(len(x), 1 / fs_i)
    df = f[1] - f[0]
    return p[(f >= 0.04) & (f < 0.15)].sum() * df, p[(f >= 0.15) & (f < 0.40)].sum() * df


def window_features(rr, t, ok):
    """HRV of one window, or None if it has too few beats or too many rejected ones."""
    if len(rr) < 60 or 1 - ok.mean() > MAX_CORRECTED:
        return None
    d = np.diff(rr)[ok[1:] & ok[:-1]]
    lf, hf = band_powers(rr, t, ok)
    return {"hr": 60 / rr[ok].mean(), "ln_rmssd": np.log(np.sqrt(np.mean(d ** 2)) * 1000),
            "ln_sdnn": np.log(rr[ok].std() * 1000), "ln_lf": np.log(lf + 1e-9), "ln_hf": np.log(hf + 1e-9)}


def windowed(times, starts, length=WIN_S):
    """Median HRV over the windows that start at `starts` (s). Returns (features or None, windows used)."""
    rows = []
    for s in starts:
        b = times[(times >= s) & (times < s + length)]
        f = window_features(*clean_rr(b)) if len(b) > 61 else None
        if f:
            rows.append(f)
    if not rows:
        return None, 0
    return {k: float(np.median([r[k] for r in rows])) for k in rows[0]}, len(rows)
