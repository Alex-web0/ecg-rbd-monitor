"""Hardware-free tests (synthetic data only).  Run: python3 -m unittest discover -s host -v"""
import io
import unittest

import numpy as np

import cap
import ecg_sim
import hrv
import rbd_model
from ecg_logger import notch


def rmssd_of(peaks):
    rr, _, ok = hrv.clean_rr(peaks)
    return np.sqrt(np.mean(np.diff(rr)[ok[1:] & ok[:-1]] ** 2)) * 1000


class Detector(unittest.TestCase):
    def test_finds_every_beat_and_true_rmssd(self):
        for fs in (100, 250, 512):                       # CAP rates and the device rate
            for true_ms in (5, 10, 40, 60):              # from severe autonomic failure to healthy
                rr = ecg_sim.rr_series(300, 0.9, true_ms / 1000, seed=fs + true_ms)
                ecg, truth = ecg_sim.ecg_from_rr(rr, fs, noise=0.05, hum=0.05, seed=1)
                peaks = hrv.detect_r_peaks(ecg, fs)
                self.assertEqual(len(peaks), len(truth), f"{fs} Hz {true_ms} ms")
                self.assertAlmostEqual(rmssd_of(peaks), true_ms, delta=0.06 * true_ms)

    def test_interpolation_beats_sample_rounding(self):
        rr = ecg_sim.rr_series(300, 0.9, 0.005, seed=3)
        ecg, truth = ecg_sim.ecg_from_rr(rr, 250, noise=0.02, seed=1)
        rounded = np.round(truth * 250) / 250
        self.assertLess(abs(rmssd_of(hrv.detect_r_peaks(ecg, 250)) - 5), abs(rmssd_of(rounded) - 5))

    def test_window_rejected_when_too_many_bad_beats(self):
        t = np.cumsum(np.full(100, 0.9))
        t = np.sort(np.r_[t, t[::10][:9] + 0.3])                 # ~9 % extra (false) beats
        self.assertIsNone(hrv.window_features(*hrv.clean_rr(t)))


class CapFormat(unittest.TestCase):
    def test_edf_roundtrip_and_channel_pick(self):
        labels, spr, recs = ["EEG C3", "EKG", "CHIN", "TIB DX"], [4, 4, 2, 2], 3
        def fields(vals, w): return "".join(str(v).ljust(w)[:w] for v in vals).encode()
        head = b" " * 168 + b"01.01.02" + b"22.30.00" + b" " * 52 + str(recs).ljust(8).encode() + b"1".ljust(8) + str(len(labels)).ljust(4).encode()
        head += fields(labels, 16) + b" " * 80 * 4 + fields(["uV"] * 4, 8) + fields([-100] * 4, 8) + fields([100] * 4, 8)
        head += fields([-1000] * 4, 8) + fields([1000] * 4, 8) + b" " * 80 * 4 + fields(spr, 8) + b" " * 32 * 4
        data = np.arange(recs * sum(spr), dtype="<i2")
        start, sig = cap.read_edf(io.BytesIO(head + data.tobytes()), cap.pick_channels)
        self.assertEqual(start, 22 * 3600 + 30 * 60)
        self.assertEqual(list(sig), ["EKG", "CHIN"])                          # leg EMG skipped
        ekg, fs = sig["EKG"]
        self.assertEqual(fs, 4)
        self.assertAlmostEqual(float(ekg[0]), 0.4, places=5)                  # digital 4 → 0.4 µV

    def test_hypnogram_parse_across_midnight(self):
        txt = "x\nSleep Stage\tPosition\tTime [hh:mm:ss]\tEvent\tDuration[s]\tLocation\n" \
              "W\tSupine\t23:59:30\tSLEEP-S0\t30\tC4\nS2\tSupine\t00:00:00\tSLEEP-S2\t30\tC4\n" \
              "S2\tSupine\t00:00:10\tMCAP-A1\t4\tC4\nR\tSupine\t00:00:30\tSLEEP-REM\t30\tC4\n"
        on, st = cap.read_stages(txt, start=23 * 3600 + 59 * 60)
        self.assertEqual(list(on), [30, 60, 90])
        self.assertEqual(list(st), [0, 2, 5])                                  # CAP A-phase line ignored

    def test_stage_windows_need_consecutive_epochs(self):
        on = np.arange(12) * 30.0
        st = np.array([5] * 5 + [2] + [5] * 6)
        self.assertEqual(rbd_model.stage_windows(on, st, 5), [0.0, 180.0])


class Model(unittest.TestCase):
    def test_loso_separates_separable_data(self):
        rng = np.random.default_rng(0)
        y = np.r_[np.ones(15), np.zeros(15)]
        X = np.c_[y * 3 + rng.normal(size=30), rng.normal(size=30)]
        self.assertGreater(rbd_model.auc(y, rbd_model.loso(X, y)), 0.95)

    def test_noise_never_looks_like_a_finding(self):
        # Leave-one-out on pure noise scores at or *below* 0.5 (a known LOO bias), never clearly above it.
        y = np.r_[np.ones(20), np.zeros(20)]
        for seed in range(5):
            X = np.random.default_rng(seed).normal(size=(40, 5))
            self.assertLess(rbd_model.auc(y, rbd_model.loso(X, y)), 0.7)


class Device(unittest.TestCase):
    def test_notch_removes_50hz_keeps_ecg_band(self):
        t = np.arange(2500) / 250
        def out_amp(f0):
            step = notch(250.0)
            y = np.array([step(512 + 100 * np.sin(2 * np.pi * f0 * k)) for k in t])[1000:]
            return (y.max() - y.min()) / 2
        self.assertLess(out_amp(50), 2)          # 100 → < 2 counts
        self.assertGreater(out_amp(10), 95)      # ECG band untouched

    def test_mock_serial_lines_parse(self):
        m = ecg_sim.MockSerial(250, seconds=5)
        vals = [int(m.readline()) for _ in range(500)]
        self.assertTrue(all(0 <= v <= 1023 for v in vals))
        self.assertGreater(max(vals) - min(vals), 200)


if __name__ == "__main__":
    unittest.main()
