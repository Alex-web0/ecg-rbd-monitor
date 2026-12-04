"""Synthetic ECG for mock mode and tests. Its output tests code only: never report it as a result."""
import time

import numpy as np

# (offset from R in s, width in s, amplitude in mV) for the P, Q, R, S and T waves
WAVES = [(-0.20, 0.025, 0.12), (-0.03, 0.010, -0.15), (0.0, 0.012, 1.0), (0.03, 0.010, -0.25), (0.25, 0.045, 0.30)]


def rr_series(n, mean_rr=0.9, rmssd=0.040, resp_hz=0.25, seed=None, lf=0.0, sdnn=0.0, breath=1.0):
    """n RR intervals (s): breathing-linked swing plus random beat-to-beat noise, scaled to an exact RMSSD.
    Optional, as in real recordings: lf = power (s²) of a 0.1 Hz blood-pressure wave; sdnn = total SD (s), topped
    up with a slow 0.02 Hz drift; breath = weight of the breathing swing against the random part."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) * mean_rr
    x = breath * np.sin(2 * np.pi * resp_hz * t) + 0.5 * rng.normal(size=n)
    wave = np.sqrt(2 * lf) * np.sin(2 * np.pi * 0.1 * t + rng.uniform(0, 2 * np.pi))
    k = np.sqrt(max(rmssd ** 2 - np.mean(np.diff(wave) ** 2), 1e-12) / np.mean(np.diff(x) ** 2))
    y = k * x + wave
    if sdnn > y.std():
        y += np.sqrt(2 * (sdnn ** 2 - y.var())) * np.sin(2 * np.pi * 0.02 * t + rng.uniform(0, 2 * np.pi))
    return mean_rr + y


def ecg_from_rr(rr, fs, noise=0.02, hum=0.0, wander=0.1, start=1.0, seed=None, waves=WAVES):
    """ECG in mV sampled at fs. Returns (signal, true R-peak times in s); peaks sit between samples.
    waves: the beat shape (default WAVES); other shapes stand in for other people in the heartbeat-ID tests."""
    rng = np.random.default_rng(seed)
    beats = start + np.concatenate([[0.0], np.cumsum(rr[:-1])])
    n = int((beats[-1] + 1.5) * fs)
    y = np.zeros(n)
    for off, width, amp in waves:
        centre = (beats + off) * fs
        half = int(4 * width * fs) + 1
        k = np.floor(centre).astype(int)[:, None] + np.arange(-half, half + 1)
        vals = amp * np.exp(-0.5 * ((k - centre[:, None]) / (width * fs)) ** 2)
        inside = (k >= 0) & (k < n)
        np.add.at(y, k[inside], vals[inside])
    t = np.arange(n) / fs
    y += wander * np.sin(2 * np.pi * 0.2 * t) + hum * np.sin(2 * np.pi * 50 * t) + noise * rng.normal(size=n)
    return y, beats


class MockSerial:
    """Stands in for serial.Serial: emits '<adc>\\r\\n' lines at fs in real time, like the ESP8266."""

    def __init__(self, fs=250.0, seconds=120, seed=0):
        rr = rr_series(int(seconds / 0.85) + 2, mean_rr=0.85, rmssd=0.035, seed=seed, lf=4e-4, sdnn=0.045, breath=0.75)
        ecg, _ = ecg_from_rr(rr, fs, noise=0.03, hum=0.08, seed=seed)    # 50 Hz hum: the notch should remove it
        self.adc = np.clip(np.round(512 + 300 * ecg), 0, 1023).astype(int)
        self.fs, self.i, self.t0 = fs, 0, time.monotonic()

    @property
    def in_waiting(self):
        return max(0, int((time.monotonic() - self.t0) * self.fs) - self.i)

    def readline(self):
        line = f"{self.adc[self.i % len(self.adc)]}\r\n".encode()
        self.i += 1
        return line

    def reset_input_buffer(self):
        self.t0, self.i = time.monotonic(), 0

    def close(self):
        pass
