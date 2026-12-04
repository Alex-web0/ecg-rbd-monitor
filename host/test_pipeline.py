"""Hardware-free tests (synthetic data only).  Run: python3 -m unittest discover -s host -v"""
import argparse
import io
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

import numpy as np

import cap
import ecg_sim
import hrv
import lab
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

    def test_browser_bluetooth_lines_reach_the_chain(self):
        import monitor
        mon = monitor.Monitor(argparse.Namespace(port=monitor.BROWSER, mock=False, fs=250.0, baud=115200))
        threading.Thread(target=mon.read_loop, daemon=True).start()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), monitor.handler(mon))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        time.sleep(0.7)                          # read_loop waits 0.5 s after opening, like a USB board reset
        body = "\n".join(["512", "600", "AT+NAMEECG", "x\x9f", "1100"]).encode()   # setup text and garbage are skipped
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/api/push", body, method="POST"))
        for _ in range(50):
            if mon.n >= 3:
                break
            time.sleep(0.02)
        srv.shutdown()
        self.assertEqual((mon.n, list(mon.raw), mon.device), (3, [512, 600, 1023], "live"))
        link = monitor.Pushed(mon)
        mon.push_t = time.monotonic() - 4        # the page stopped sending: like an unplugged port
        with self.assertRaises(OSError):
            link.in_waiting


def ecg_for(hr_at, seconds, fs=250, seed=0, waves=ecg_sim.WAVES, noise=0.03):
    """Synthetic ECG whose heart rate follows hr_at(t) (bpm), cut to `seconds`. Returns (ecg, true beat times)."""
    t, times = 0.4, []
    while t < seconds - 0.5:
        times.append(t)
        t += 60 / hr_at(t)
    rr = np.diff(times + [t])
    ecg, _ = ecg_sim.ecg_from_rr(rr, fs, noise=noise, hum=0.05, start=times[0], seed=seed, waves=waves)
    return ecg[:int(seconds * fs)], np.array(times)


def truth(test, times):
    """The test value computed straight from the true beat times (what the ECG chain should reproduce)."""
    rr, t, ok = hrv.clean_rr(times, lab.TOL)
    return lab.TESTS[test](rr, t, ok, lab.phase_times(test))[0]


class LabTests(unittest.TestCase):
    """Each Ewing / stress test on a synthetic person with a known response: the ECG chain must recover the value set."""

    def run_test(self, test, hr_at, seed=0):
        ecg, times = ecg_for(hr_at, lab.seconds(test), seed=seed)
        return lab.analyse(test, ecg, 250), truth(test, times)

    def test_deep_breathing_swing(self):
        r, want = self.run_test("breathing", lambda t: 70 + (10 * np.sin(2 * np.pi * (t - 30) / 10) if 30 <= t < 90 else 0))
        self.assertEqual(r["state"], "done")
        self.assertAlmostEqual(r["value"], want, delta=0.5)
        self.assertGreater(r["value"], 17)                       # set ±10 bpm → swing near 20
        self.assertEqual(r["grade"], "NORMAL")
        flat, _ = self.run_test("breathing", lambda t: 70 + 1.5 * np.sin(2 * np.pi * t / 10))
        self.assertEqual(flat["grade"], "ABNORMAL")              # no breathing response

    def test_lying_to_standing_ratio(self):
        def hr(t):
            s = t - 60
            return 65 if s < 0 else 70 + 28 * np.exp(-((s - 9) / 3.5) ** 2) - 14 * np.exp(-((s - 22) / 4) ** 2)
        r, want = self.run_test("standing", hr)
        self.assertEqual(r["state"], "done")
        self.assertAlmostEqual(r["value"], round(want, 2), delta=0.01)
        self.assertEqual(r["grade"], "NORMAL")
        flat, _ = self.run_test("standing", lambda t: 70)
        self.assertEqual(flat["grade"], "ABNORMAL")              # ratio ≈ 1.00: no overshoot

    def test_stress_response(self):
        hr = lambda t: 70 + 2 * np.sin(2 * np.pi * t / 4) + (10 if 120 <= t < 240 else 2 if t >= 240 else 0)
        r, want = self.run_test("stress", hr)
        self.assertEqual(r["state"], "done")
        self.assertAlmostEqual(r["value"], round(want, 1), delta=0.3)
        self.assertEqual(r["grade"], "RESPONSE")
        self.assertTrue(r["metrics"]["recovered"])

    def test_every_grade_is_explained_with_its_numbers(self):
        metrics = {"breathing": {"cycles": 6, "swing_per_cycle_bpm": [9.0, 12.0], "ei_ratio": 1.2},
                   "standing": {"shortest_rr_ms": 600, "longest_rr_ms": 700, "hr_lying": 65.0, "hr_peak": 100.0, "hr_rise": 35.0},
                   "stress": {"hr_rest": 70.0, "hr_task": 75.0, "hr_recovery": 71.0, "rmssd_rest": 40.0, "rmssd_task": 30.0,
                              "rmssd_recovery": 38.0, "rmssd_change_pct": -25.0, "recovered": True, "sums_correct": 20, "sums_total": 30}}
        for test, m in metrics.items():
            normal, abnormal = lab.PROTOCOLS[test]["limits"]
            for v in (normal + 1, (normal + abnormal) / 2, abnormal - 0.5):
                g = lab.grade(test, v)
                e = lab.explain(test, v, g, m, 120, 1.0)
                self.assertTrue(e["abstract"] and e["verdict"])
                self.assertEqual([t for t, _ in e["sections"]], ["What happened", "Why the body does this",
                                                                 "What it means medically", "Could it be the test?"])
        e = lab.explain("stress", 2.6, "WEAK", lab.parse_detail("hr_rest=74.3 hr_task=76.9 rmssd_change_pct=13.9 recovered=False"))
        self.assertIn("+2.6 bpm", e["sections"][0][1])                 # the label is explained in its own numbers

    def test_noisy_recording_is_not_graded(self):
        ecg, _ = ecg_for(lambda t: 70, lab.seconds("breathing"))
        ecg = ecg + np.random.default_rng(0).normal(0, 0.6, len(ecg))   # electrode noise as big as the R wave
        self.assertEqual(lab.analyse("breathing", ecg, 250)["state"], "failed")


def person(t_amp, s_amp, qrs):
    """A beat shape: (P, Q, R, S, T) with a different T wave, S wave and QRS width."""
    return [(-0.20, 0.025, 0.12), (-0.03, 0.010, -0.15), (0.0, qrs, 1.0), (0.03, 0.010, s_amp), (0.25, 0.045, t_amp)]


class HeartbeatId(unittest.TestCase):
    PEOPLE = {"A": person(0.30, -0.25, 0.012), "B": person(0.12, -0.45, 0.016), "C": person(0.45, -0.10, 0.010)}

    def rec(self, waves, seconds, seed, hr=70):
        return ecg_for(lambda t: hr + 3 * np.sin(2 * np.pi * t / 4), seconds, seed=seed, waves=waves)[0]

    def test_enrolled_people_are_recognised(self):
        gallery = {n: lab.enroll(self.rec(w, 60, seed=i), 250)[0] for i, (n, w) in enumerate(self.PEOPLE.items())}
        for i, (name, w) in enumerate(self.PEOPLE.items()):
            r, err = lab.identify(self.rec(w, 20, seed=10 + i, hr=78), 250, gallery)   # new day, faster heart rate
            self.assertIsNone(err)
            self.assertEqual(r["predicted"], name)

    def test_every_test_enrolls_then_recognises(self):
        g = {}
        info, entry = lab.auto_id(self.rec(self.PEOPLE["A"], 100, seed=1), 250, "A", g)   # A's first test: enrolled
        self.assertEqual(info["enrolled_now"], entry["beats"])
        g["A"] = entry
        new = person(-0.25, -0.6, 0.02)                                                      # clearly different beat
        info, entry = lab.auto_id(self.rec(new, 100, seed=2), 250, "N", g)                  # new person: must not pass as A
        self.assertEqual((info["predicted"], info["correct"]), (None, "yes"))
        g["N"] = entry
        info, entry = lab.auto_id(self.rec(self.PEOPLE["A"], 120, seed=3, hr=80), 250, "A", g)   # A again, another test
        self.assertEqual((info["predicted"], info["correct"]), ("A", "yes"))
        self.assertTrue(info["updated"])                                                      # template follows A
        self.assertGreater(entry["beats"], g["A"]["beats"])

    def test_rename_keeps_the_same_person(self):
        import pathlib, tempfile
        d = pathlib.Path(tempfile.mkdtemp())
        keep = lab.IDS, lab.RESULTS, lab.TRIALS
        lab.IDS, lab.RESULTS, lab.TRIALS = d / "ids.json", d / "r.csv", d / "t.csv"
        try:
            lab.save_gallery({"P1": {"beats": 40}, "Bob": {"beats": 50}})
            lab.save_result({"when": "w", "person": "P1", "age": "20", "test": "breathing", "value": 18})
            lab.save_trial({"when": "w", "actual": "P1", "predicted": "P1", "correct": "yes"})
            self.assertIsNotNone(lab.rename("P1", "Bob"))                    # name taken: refused, nothing changed
            self.assertIsNone(lab.rename("P1", "Saleh"))
            self.assertEqual(sorted(lab.load_gallery()), ["Bob", "Saleh"])   # renamed, not added
            self.assertEqual(lab.read_rows(lab.RESULTS)[0]["person"], "Saleh")
            t = lab.read_rows(lab.TRIALS)[0]
            self.assertEqual((t["actual"], t["predicted"]), ("Saleh", "Saleh"))
        finally:
            lab.IDS, lab.RESULTS, lab.TRIALS = keep

    def test_stranger_is_unknown(self):
        gallery = {"A": lab.enroll(self.rec(self.PEOPLE["A"], 60, seed=1), 250)[0]}
        stranger = person(-0.25, -0.6, 0.02)                                         # inverted T wave, wide QRS
        r, _ = lab.identify(self.rec(stranger, 20, seed=2), 250, gallery)
        self.assertIsNone(r["predicted"])


if __name__ == "__main__":
    unittest.main()
