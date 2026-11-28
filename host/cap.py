"""CAP Sleep Database (PhysioNet, ODC-By 1.0): stream recordings, keep only what the model needs.

Each EDF (50–500 MB) is streamed, never saved. Per recording we keep a ~0.5 MB cache in data/cap/<rec>.npz:
R-peak times (from the ECG), 30-s sleep stages, and 3-s chin-EMG RMS (stored now for the EMG model).
"""
import io
import json
import re
import subprocess
import time
import zipfile

import numpy as np

import hrv

BASE = "https://physionet.org/files/capslpdb/1.0.0/"
TARGET_FS = 100.0     # lowest ECG rate in the database; all recordings are brought down to about this
STAGE = {"W": 0, "S1": 1, "S2": 2, "S3": 3, "S4": 3, "R": 5, "REM": 5}   # S3+S4 → N3; others (MT) → -1


class _Curl:
    """Stream a URL through curl (python.org Python on macOS lacks CA certificates; curl uses the system's)."""

    def __init__(self, url):
        self.p = subprocess.Popen(["curl", "-sfL", "--retry", "3", url], stdout=subprocess.PIPE)
        self.read = self.p.stdout.read

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.p.stdout.close()
        if self.p.wait() != 0 and exc[0] is None:
            raise IOError(f"curl exit {self.p.returncode}")


def _get(url):
    with _Curl(url) as f:
        return f.read()


def _read(f, n):
    out = bytearray()
    while len(out) < n:
        b = f.read(n - len(out))
        if not b:
            break
        out += b
    return bytes(out)


def read_edf(f, pick):
    """Read an EDF stream. pick(labels) -> channel indices. Returns (start s-of-day, {label: (signal, fs)})."""
    h = _read(f, 256)
    ns = int(h[252:256])
    hh = _read(f, 256 * ns)
    field = lambda off, w: [hh[ns * off + i * w: ns * off + (i + 1) * w].decode("latin-1").strip() for i in range(ns)]
    labels = field(0, 16)
    pmin, pmax, dmin, dmax = (np.array(field(o, 8), float) for o in (104, 112, 120, 128))
    spr = np.array(field(216, 8), int)
    dur = float(h[244:252])
    hms = [int(v) for v in h[176:184].decode().split(".")]
    start = hms[0] * 3600 + hms[1] * 60 + hms[2]
    chans, rec = pick(labels), int(spr.sum())
    offs = np.concatenate([[0], np.cumsum(spr)[:-1]])
    parts = {c: [] for c in chans}
    while True:
        b = _read(f, 2 * rec * 64)                                    # 64 data records per read
        n = len(b) // (2 * rec)
        if n == 0:
            break
        a = np.frombuffer(b[:2 * rec * n], "<i2").reshape(n, rec)
        for c in chans:
            parts[c].append(a[:, offs[c]:offs[c] + spr[c]].ravel().copy())
    out = {}
    for c in chans:
        d = np.concatenate(parts[c]).astype(np.float32)
        out[labels[c]] = ((d - dmin[c]) * (pmax[c] - pmin[c]) / (dmax[c] - dmin[c]) + pmin[c], spr[c] / dur)
    return start, out


def pick_channels(labels):
    """ECG channel first, then chin EMG (EMG1-EMG2 / chin), never the leg (tibialis) channels."""
    up = [l.upper() for l in labels]
    ecg = next(i for i, l in enumerate(up) if "ECG" in l or "EKG" in l)
    chin = [i for i, l in enumerate(up) if ("EMG" in l or "CHIN" in l) and not any(k in l for k in ("TIB", "DX", "SX"))]
    return [ecg] + chin[:1]


def read_stages(text, start):
    """30-s epochs from a REMlogic .txt: (onset s from EDF start, stage code)."""
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith("Sleep Stage"))
    head = lines[i].split("\t")
    ti, ei = head.index(next(c for c in head if c.startswith("Time"))), head.index("Event")
    on, st = [], []
    for l in lines[i + 1:]:
        c = l.split("\t")
        if len(c) <= ei or not c[ei].startswith("SLEEP-"):
            continue
        hh, mm, ss = (int(v) for v in c[ti].replace(".", ":").split(":"))
        on.append((hh * 3600 + mm * 60 + ss - start) % 86400)
        st.append(STAGE.get(c[0].strip(), -1))
    return np.array(on, float), np.array(st, np.int8)


def ages():
    """{record: (age, sex)} parsed from gender-age.xlsx (fixes the sheet's 'RDB11'/'SBD1' typos)."""
    z = zipfile.ZipFile(io.BytesIO(_get(BASE + "gender-age.xlsx")))
    strs = [re.sub(r"<[^>]+>", "", s) for s in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    out = {}
    for row in re.findall(r"<row[^>]*>(.*?)</row>", z.read("xl/worksheets/sheet1.xml").decode(), re.S):
        vals = []
        for attrs, body in re.findall(r"<c([^>]*)>(.*?)</c>", row, re.S):
            v = re.search(r"<v>(.*?)</v>", body)
            v = v.group(1) if v else ""
            vals.append(strs[int(v)] if 't="s"' in attrs and v else v)
        if len(vals) >= 3 and vals[2].isdigit():
            name = vals[0].strip().lower().replace("rdb", "rbd").replace("sbd", "sdb")
            out[name] = (int(vals[2]), vals[1].strip())
    return out


def fetch_one(rec, out_dir, tries=5):
    """Stream one recording and write its cache. Returns a one-line status."""
    path = out_dir / f"{rec}.npz"
    if path.exists():
        return f"{rec}: cached"
    for attempt in range(tries):
        try:
            text = _get(BASE + rec + ".txt").decode("latin-1")
            with _Curl(BASE + rec + ".edf") as f:
                start, sig = read_edf(f, pick_channels)
            break
        except Exception as exc:                                        # network hiccup: try again
            if attempt == tries - 1:
                return f"{rec}: FAILED ({exc})"
            time.sleep(30 * (attempt + 1))                             # wait out network drops
    names = list(sig)
    ecg, fs_orig = sig[names[0]]
    k = max(1, int(round(fs_orig / TARGET_FS)))                # harmonise: every ECG analysed at ~100 Hz,
    ecg = hrv.bandpass(ecg, fs_orig, 0.5, 40.0)[::k]            # so the sampling rate can't differ by group
    fs = fs_orig / k
    peaks = hrv.detect_r_peaks(ecg, fs)
    emg_rms = np.array([])
    if len(names) > 1:
        emg, fe = sig[names[1]]
        bp = hrv.bandpass(emg, fe, 10.0, min(100.0, fe / 2 - 1))
        k = int(3 * fe)
        emg_rms = np.sqrt((bp[:len(bp) // k * k].reshape(-1, k) ** 2).mean(1)).astype(np.float32)
    onsets, stages = read_stages(text, start)
    meta = {"ecg_label": names[0], "ecg_fs_orig": fs_orig, "ecg_fs": fs, "emg_label": names[1] if len(names) > 1 else None,
            "hours": len(ecg) / fs / 3600}
    np.savez_compressed(path, peaks=peaks, onsets=onsets, stages=stages, emg_rms=emg_rms, meta=json.dumps(meta))
    return f"{rec}: {len(peaks)} beats, {len(stages)} epochs, ECG {fs:g} Hz, {meta['hours']:.1f} h"


def load(rec, out_dir):
    z = np.load(out_dir / f"{rec}.npz")
    return {k: z[k] for k in ("peaks", "onsets", "stages", "emg_rms")} | json.loads(str(z["meta"]))
