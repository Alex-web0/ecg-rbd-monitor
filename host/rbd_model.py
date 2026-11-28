"""RBD detector from ECG (heart-rate variability per sleep stage), trained and tested on CAP Sleep.

    python3 host/rbd_model.py fetch              # stream CAP recordings → data/cap/*.npz (hours; resumable)
    python3 host/rbd_model.py train              # leave-one-subject-out evaluation → docs/results.json
    python3 host/rbd_model.py train --mock       # same pipeline on synthetic subjects (no download, NOT results)
    python3 host/rbd_model.py predict --csv data/ecg_….csv --age 60 --person me   # recording → score + rating
    python3 host/rbd_model.py samples            # synthetic people through the same device chain → ratings
    python3 host/rbd_model.py ratings            # table of every rating, with a trend per person

RBD (REM sleep behaviour disorder) is the strongest early warning sign of Parkinson's disease.
Two model families: "night" uses HRV from every sleep stage (needs a sleep recording); "awake" uses only
the wake epochs, so it can run on a 10-min awake recording from the AD8232 device.
EMG (chin muscle tone in REM) is coming soon: its data is already cached; see emg_features().
"""
import argparse
import csv
import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import hrv

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cap"
STAGES = {"W": 0, "N2": 2, "N3": 3, "REM": 5}
FEATS = ["hr", "ln_rmssd", "ln_sdnn", "ln_lf", "ln_hf"]
ECG_COLS = [f"{s}_{f}" for s in STAGES for f in FEATS]    # "night" model: needs a sleep recording
AWAKE_COLS = [f"W_{f}" for f in FEATS]                       # "awake" model: what the device can record
MODELS = lambda age, awake, night: (("age only", age), ("awake ECG", awake), ("awake ECG + age", np.c_[awake, age]),
                                    ("night ECG", night), ("night ECG + age", np.c_[night, age]))
MIN_CLINIC_AGE = 50   # comparison patients must be at least this old (RBD patients are 58–82)


# ---------- features ----------
def stage_windows(onsets, stages, code, n_epochs=5):
    """Start times of non-overlapping windows of n consecutive 30-s epochs that all have stage `code`."""
    starts, run = [], []
    for t, s in zip(onsets, stages):
        if s == code and (not run or t - run[-1] == 30):
            run.append(t)
        else:
            run = [t] if s == code else []
        if len(run) == n_epochs:
            starts.append(run[0])
            run = []
    return starts


def ecg_features(d):
    """One row of features for one subject: median HRV per sleep stage, plus a quality summary."""
    row, quality = {}, {}
    for name, code in STAGES.items():
        f, n = hrv.windowed(d["peaks"], stage_windows(d["onsets"], d["stages"], code))
        quality[name] = n
        for k in FEATS:
            row[f"{name}_{k}"] = f[k] if f else np.nan
    return row, quality


def emg_features(d):
    """Coming soon: % of REM sleep with raised chin-EMG tone (REM sleep without atonia).
    The 3-s chin-EMG RMS is already cached in d['emg_rms'], so no new download is needed."""
    raise NotImplementedError("EMG model coming soon: chin-EMG RMS is cached, REM-atonia index not built yet")


# ---------- model: L2 logistic regression, numpy only ----------
def fit(X, y, lam=1.0):
    X1 = np.c_[np.ones(len(X)), X]
    w, R = np.zeros(X1.shape[1]), lam * np.eye(X1.shape[1])
    R[0, 0] = 0                                                   # don't shrink the intercept
    for _ in range(50):
        p = 1 / (1 + np.exp(-X1 @ w))
        step = np.linalg.solve(X1.T @ (X1 * (p * (1 - p))[:, None]) + R, X1.T @ (p - y) + R @ w)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def loso(X, y):
    """Leave-one-subject-out probabilities. Scaling and missing-value fill are learned inside each fold."""
    out = np.empty(len(y))
    for i in range(len(y)):
        tr = np.arange(len(y)) != i
        mu, sd = np.nanmean(X[tr], 0), np.nanstd(X[tr], 0) + 1e-9
        w = fit(np.nan_to_num((X[tr] - mu) / sd), y[tr])
        out[i] = 1 / (1 + np.exp(-(w[0] + np.nan_to_num((X[i] - mu) / sd) @ w[1:])))
    return out


def auc(y, s):
    pos, neg = s[y == 1], s[y == 0]
    return ((pos[:, None] > neg).sum() + 0.5 * (pos[:, None] == neg).sum()) / (len(pos) * len(neg))


def evaluate(X, y, perms, rng):
    s = loso(X, y)
    pred = s >= 0.5
    sens, spec = pred[y == 1].mean(), (~pred[y == 0]).mean()
    boot = [auc(y[b], s[b]) for b in (rng.integers(0, len(y), len(y)) for _ in range(2000)) if 0 < y[b].sum() < len(b)]
    null = [auc(p, loso(X, p)) for p in (rng.permutation(y) for _ in range(perms))]
    a = auc(y, s)
    return {"auc": a, "auc_ci": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
            "balanced_acc": (sens + spec) / 2, "sensitivity": sens, "specificity": spec,
            "perm_p": (1 + sum(n >= a for n in null)) / (1 + perms) if perms else None, "scores": s}


def hedges_g(a, b):
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return (a.mean() - b.mean()) / sp * (1 - 3 / (4 * (len(a) + len(b)) - 9))


def matrices(sub):
    """Feature matrices for a list of subjects: age, awake-only ECG, all-stage ECG."""
    age = np.array([[s["age"]] for s in sub], float)
    awake = np.array([[s["features"][c] for c in AWAKE_COLS] for s in sub], float)
    night = np.array([[s["features"][c] for c in ECG_COLS] for s in sub], float)
    return age, awake, night


def run(subjects, perms, seed=0):
    """subjects: list of dicts with name, group, age, features. Returns the results dict."""
    rng = np.random.default_rng(seed)
    res = {"experiments": []}
    for key, title, neg in (("A", "RBD vs healthy controls (age-confounded)", "healthy"),
                            ("B", "RBD vs age-similar sleep-clinic patients (primary)", "clinic")):
        sub = [s for s in subjects if s["group"] in ("rbd", neg)]
        y = np.array([s["group"] == "rbd" for s in sub], float)
        age, awake, night = matrices(sub)
        exp = {"id": key, "title": title, "n_rbd": int(y.sum()), "n_other": int((1 - y).sum()),
               "age_rbd": [float(age[y == 1].mean()), float(age[y == 1].min()), float(age[y == 1].max())],
               "age_other": [float(age[y == 0].mean()), float(age[y == 0].min()), float(age[y == 0].max())],
               "effect_g": {c: float(hedges_g(night[y == 1, ECG_COLS.index(c)], night[y == 0, ECG_COLS.index(c)]))
                            for c in ("W_ln_rmssd", "W_hr", "REM_ln_rmssd", "N2_ln_rmssd")},
               "models": {}}
        scores = {}
        for name, X in MODELS(age, awake, night):
            r = evaluate(X, y, perms, rng)
            exp["models"][name] = {k: v for k, v in r.items() if k != "scores"}
            scores[name] = r["scores"]
        exp["delta_auc"] = {}
        for name in ("awake ECG + age", "night ECG + age"):           # does ECG add anything beyond age?
            sa, se = scores["age only"], scores[name]
            d = [auc(y[b], se[b]) - auc(y[b], sa[b]) for b in (rng.integers(0, len(y), len(y)) for _ in range(2000))
                 if 0 < y[b].sum() < len(b)]
            exp["delta_auc"][name] = [auc(y, se) - auc(y, sa), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
        exp["examples"] = [{"subject": s["name"], "group": s["group"], "age": s["age"],
                            "W_ln_rmssd": s["features"]["W_ln_rmssd"], "REM_ln_rmssd": s["features"]["REM_ln_rmssd"],
                            "p_awake_age": float(scores["awake ECG + age"][i]),
                            "p_night_age": float(scores["night ECG + age"][i])} for i, s in enumerate(sub)]
        res["experiments"].append(exp)
    return res


def show(res, mock):
    if mock:
        print("\n*** MOCK DATA: synthetic subjects. Tests the pipeline only; these are NOT results. ***")
    for e in res["experiments"]:
        print(f"\n[{e['id']}] {e['title']}: {e['n_rbd']} RBD (age {e['age_rbd'][0]:.0f}, {e['age_rbd'][1]:.0f}–{e['age_rbd'][2]:.0f})"
              f" vs {e['n_other']} (age {e['age_other'][0]:.0f}, {e['age_other'][1]:.0f}–{e['age_other'][2]:.0f})")
        print(f"  {'model':<16} {'AUC':>5} {'95% CI':>13} {'bal.acc':>8} {'sens':>5} {'spec':>5} {'perm p':>7}")
        for name, m in e["models"].items():
            p = f"{m['perm_p']:.3f}" if m["perm_p"] is not None else "-"
            print(f"  {name:<16} {m['auc']:5.2f} [{m['auc_ci'][0]:.2f}, {m['auc_ci'][1]:.2f}] {m['balanced_acc']:8.2f}"
                  f" {m['sensitivity']:5.2f} {m['specificity']:5.2f} {p:>7}")
        for name, d in e["delta_auc"].items():
            print(f"  {name} vs age only: ΔAUC {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]")
        print("  effect sizes g (RBD − other): " + ", ".join(f"{k} {v:+.2f}" for k, v in e["effect_g"].items()))


# ---------- data ----------
def cohort():
    import cap
    ages = cap.ages()
    recs = {f"rbd{i}": "rbd" for i in range(1, 23)} | {f"n{i}": "healthy" for i in range(1, 17)}
    recs |= {r: "clinic" for r, (a, _) in ages.items() if r.rstrip("0123456789") in ("ins", "plm", "sdb") and a >= MIN_CLINIC_AGE}
    return recs, ages


def cmd_fetch(args):
    import cap
    CACHE.mkdir(parents=True, exist_ok=True)
    recs, ages = cohort()
    (CACHE / "cohort.json").write_text(json.dumps({r: {"group": g, "age": ages[r][0], "sex": ages[r][1]} for r, g in recs.items()}, indent=1))
    print(f"{len(recs)} recordings → {CACHE} (each EDF is streamed, only ~0.3 MB kept)")
    with ThreadPoolExecutor(args.workers) as pool:
        for msg in pool.map(lambda r: cap.fetch_one(r, CACHE), sorted(recs)):
            print(msg, flush=True)


def real_subjects():
    import cap
    meta = json.loads((CACHE / "cohort.json").read_text())
    subs, qual = [], {}
    for r, m in sorted(meta.items()):
        if not (CACHE / f"{r}.npz").exists():
            continue
        d = cap.load(r, CACHE)
        f, q = ecg_features(d)
        rr, _, ok = hrv.clean_rr(d["peaks"])
        qual[r] = {"windows": q, "rejected_beats": float(1 - ok.mean()), "ecg_fs_orig": d["ecg_fs_orig"], "hours": d["hours"]}
        subs.append({"name": r, "group": m["group"], "age": m["age"], "features": f})
    return subs, qual


def mock_subjects(seed=1):
    """Synthetic cohort shaped like CAP (ages, group sizes). Pipeline test only."""
    import ecg_sim
    rng = np.random.default_rng(seed)
    subs = []
    for group, n, age_mu, age_sd in (("rbd", 22, 71, 6), ("clinic", 21, 61, 8), ("healthy", 16, 33, 6)):
        for i in range(n):
            age = float(np.clip(rng.normal(age_mu, age_sd), 20, 85))
            base = 45 * np.exp(-0.02 * (age - 30)) * rng.lognormal(0, 0.25)     # RMSSD falls with age
            onsets, stages, peaks, t = [], [], [], 0.0
            for code, minutes, mult in ((0, 10, 0.7), (2, 15, 1.0), (3, 8, 1.1), (5, 15, 0.9)):
                mult *= rng.lognormal(0, 0.3)                                     # night-to-night / stage noise
                if group == "rbd" and code in (2, 5):
                    mult *= 0.85                                                  # built-in mock effect
                rr = ecg_sim.rr_series(int(minutes * 60 / 0.95), rng.normal(0.95, 0.08), base * mult / 1000, seed=rng.integers(1e9))
                ecg, beats = ecg_sim.ecg_from_rr(rr, 100.0, noise=0.05, seed=rng.integers(1e9))
                peaks.append(hrv.detect_r_peaks(ecg, 100.0) + t)
                onsets += list(t + 30 * np.arange(int(minutes * 2)))
                stages += [code] * int(minutes * 2)
                t += len(ecg) / 100.0
            d = {"peaks": np.concatenate(peaks), "onsets": np.array(onsets), "stages": np.array(stages)}
            subs.append({"name": f"mock_{group}{i + 1}", "group": group, "age": round(age), "features": ecg_features(d)[0]})
    return subs


def cmd_train(args):
    if args.emg:
        print("EMG: coming soon. Chin-EMG RMS is already cached per recording; emg_features() is the hook.")
    if args.mock:
        res = run(mock_subjects(), args.perms)
        show(res, mock=True)
        return
    subs, qual = real_subjects()
    if not subs:
        sys.exit("No cached recordings. Run: python3 host/rbd_model.py fetch   (or use --mock)")
    res = run(subs, args.perms) | {"quality": qual, "n_cached": len(subs)}
    show(res, mock=False)
    checks = {"clinic recorded at 512 Hz only (same rate as all RBD)": lambda r: qual[r]["ecg_fs_orig"] == 512,
              "clinic with < 5 % rejected beats": lambda r: qual[r]["rejected_beats"] < 0.05}
    res["robustness"] = {}
    print("\nRobustness of experiment B (ΔAUC over age only):")
    for name, keep in checks.items():                      # rerun B without the clinic recordings that differ
        sub = [s for s in subs if s["group"] != "clinic" or keep(s["name"])]
        e = run(sub, args.perms)["experiments"][1]
        res["robustness"][name] = {"n_other": e["n_other"], "delta_auc": e["delta_auc"]}
        print(f"  {name} (n={e['n_other']}): " + ", ".join(
            f"{k} {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]" for k, d in e["delta_auc"].items()))
    out = ROOT / "docs" / "results.json"
    out.write_text(json.dumps(res, indent=1, default=float).replace("NaN", "null"))   # missing stage → null (valid JSON)
    print(f"\nSaved {out}")


# Ratings: the awake + age score cut into three bands. The cut-offs were set on the real CAP results
# (experiment B, leave-one-out): see `ratings`, which recounts them from docs/results.json.
BANDS = ((0.30, "LOW", "pattern like the sleep-clinic patients; nothing to do"),
         (0.70, "WATCH", "mixed; record again on another day"),
         (1.01, "HIGH", "pattern like the RBD patients; if it stays HIGH, ask about dream enactment and see a doctor"))
RATINGS = ROOT / "data" / "ratings.csv"
COLS = ["when", "person", "source", "age", "minutes", "beats", "rejected_pct", "hr", "rmssd_ms", "score", "rating"]
# Synthetic people for `samples`. Their awake HRV is set to the real CAP median of a group (from `make model`
# data, 2026-11): HR bpm, RMSSD ms, LF ms², SDNN ms. "mid" lies halfway between clinic and RBD.
PROFILE = {"healthy": (69, 44, 1079, 62), "clinic": (76, 17, 372, 38), "rbd": (67, 15, 93, 30)}
PROFILE["mid"] = tuple(float(np.sqrt(a * b)) for a, b in zip(PROFILE["clinic"], PROFILE["rbd"]))
SAMPLES = [("S1", "2026-11", 31, "healthy", "healthy young adult (age outside training range)"),
           ("S2", "2026-11", 59, "clinic", "typical sleep-clinic patient"),
           ("S3", "2026-11", 72, "rbd", "typical RBD patient"),
           ("S4", "2026-11", 72, "clinic", "clinic HRV at age 72: what age alone does"),
           ("S5", "2026-11", 59, "rbd", "RBD HRV at age 59: what HRV alone does"),
           ("T1", "2026-09", 66, "clinic", "tracked person, month 1"),
           ("T1", "2026-10", 66, "mid", "tracked person, month 2"),
           ("T1", "2026-11", 66, "rbd", "tracked person, month 3")]


def rating(p):
    return next(b for b in BANDS if p < b[0])


def awake_scorer(mock=False):
    """Fit the awake + age model on all RBD and sleep-clinic subjects. Returns (score(features, age), tag, age range)."""
    if mock:
        subs, tag = mock_subjects(), "MOCK-trained model (meaningless)"
    elif (CACHE / "cohort.json").exists():
        subs, tag = real_subjects()[0], "model trained on CAP Sleep"
    else:
        sys.exit("No trained model yet: run `make cap` (or add --mock to test the chain).")
    sub = [s for s in subs if s["group"] in ("rbd", "clinic")]
    y = np.array([s["group"] == "rbd" for s in sub], float)
    age, awake, _ = matrices(sub)
    X = np.c_[awake, age]
    mu, sd = np.nanmean(X, 0), np.nanstd(X, 0) + 1e-9
    w = fit(np.nan_to_num((X - mu) / sd), y)

    def score(f, a):
        xi = np.array([f[k] for k in FEATS] + [a])
        return float(1 / (1 + np.exp(-(w[0] + np.nan_to_num((xi - mu) / sd) @ w[1:]))))
    return score, tag, (float(age.min()), float(age.max()))


def rate(x, fs, age, person, when, source, scorer):
    """One awake recording (filtered ADC counts) → HRV → score → rating; appended to data/ratings.csv."""
    score, _, (lo, hi) = scorer
    peaks = hrv.detect_r_peaks(x, fs)
    length = min(hrv.WIN_S, len(x) / fs - 1)                            # 150-s windows, like CAP wake epochs
    f, n = hrv.windowed(peaks, np.arange(0, len(x) / fs - length + 1e-9, length), length)
    ok = hrv.clean_rr(peaks)[2]
    if not f:
        print(f"  {person} {when}: not enough clean beats for HRV (need ≥ 60 beats, ≤ 5 % rejected). Record 10 min lying still.")
        return None
    p = score(f, age)
    row = {"when": when, "person": person, "source": source, "age": f"{age:g}", "minutes": f"{len(x) / fs / 60:.1f}",
           "beats": len(peaks), "rejected_pct": f"{100 * (1 - ok.mean()):.1f}", "hr": f"{f['hr']:.0f}",
           "rmssd_ms": f"{np.exp(f['ln_rmssd']):.1f}", "score": f"{p:.2f}", "rating": rating(p)[1]}
    new = not RATINGS.exists()
    with open(RATINGS, "a", newline="") as fh:
        w = csv.DictWriter(fh, COLS)
        if new:
            w.writeheader()
        w.writerow(row)
    if not lo <= age <= hi:
        row["rating"] += f"  (age outside {lo:.0f}–{hi:.0f}: extrapolated)"
    return row


def cmd_predict(args):
    """Awake device recording → the same awake HRV features → awake + age model trained on CAP (RBD vs sleep clinic).
    Demo only: the model was never validated on device recordings, and the output is not a diagnosis."""
    rows = list(csv.DictReader(open(args.csv)))
    x = np.array([float(r["adc_filtered"]) for r in rows])
    when = rows[0].get("iso_timestamp", "")[:10] if rows else ""
    scorer = awake_scorer(args.mock)
    source = "device" if "_mock" not in pathlib.Path(args.csv).name else "mock"
    r = rate(x, args.fs, args.age, args.person, when, source + ("+mockmodel" if args.mock else ""), scorer)
    if r is None:
        sys.exit(1)
    print(f"{args.csv}\n  {r['minutes']} min, {r['beats']} beats, {r['rejected_pct']} % rejected"
          f"\n  HR {r['hr']} bpm, RMSSD {r['rmssd_ms']} ms, age {r['age']}  →  {scorer[1]}"
          f"\n  RBD-like score {r['score']}  →  {r['rating']}: {rating(float(r['score']))[2]}"
          f"\n  Saved to {RATINGS.relative_to(ROOT)}. DEMO ONLY: not validated on device recordings, not a diagnosis.")
    if float(r["minutes"]) < 5:
        print("  WARNING: shorter than 5 min. CAP uses 150-s windows; record 10 min lying still for a usable rating.")


def cmd_samples(args):
    """Synthetic people through the device chain (ADC counts + 50 Hz hum → notch → beats → HRV → score → rating)."""
    import ecg_sim
    from ecg_logger import notch
    scorer = awake_scorer(mock=not (CACHE / "cohort.json").exists())
    if RATINGS.exists():                                                 # replace earlier sample rows, keep the rest
        keep = [r for r in csv.DictReader(open(RATINGS)) if r["source"] != "sample"]
        with open(RATINGS, "w", newline="") as fh:
            w = csv.DictWriter(fh, COLS)
            w.writeheader()
            w.writerows(keep)
    print(f"Synthetic people ({args.minutes:g} min awake each), scored by the {scorer[1]}. MOCK INPUTS: not findings.\n")
    print(f"  {'person':<7}{'month':<9}{'age':>4}  {'HRV like':<9}{'measured HR / RMSSD':>20}  {'score':>5}  rating   shows")
    for i, (person, when, age, like, note) in enumerate(SAMPLES):
        hr, rmssd, lf, sdnn = PROFILE[like]
        rr = ecg_sim.rr_series(int(args.minutes * hr) + 2, 60 / hr, rmssd / 1e3, seed=i, lf=lf / 1e6, sdnn=sdnn / 1e3, breath=0.75)
        ecg, _ = ecg_sim.ecg_from_rr(rr, args.fs, noise=0.03, hum=0.08, seed=i)
        adc = np.clip(np.round(512 + 300 * ecg), 0, 1023)                 # what the ESP8266 would print
        filt = notch(args.fs)
        r = rate(np.array([filt(v) for v in adc]), args.fs, age, person, when, "sample", scorer)
        if r:
            print(f"  {person:<7}{when:<9}{age:>4}  {like:<9}{r['hr'] + ' bpm / ' + r['rmssd_ms'] + ' ms':>20}"
                  f"  {r['score']:>5}  {r['rating'].split()[0]:<7}  {note}")
    print("\nAll ratings, with trends: make ratings")


def cmd_ratings(args):
    """Every saved rating, one block per person with the trend, then what each rating means."""
    if not RATINGS.exists():
        sys.exit("No ratings yet. Run `make samples` (synthetic) or `make predict CSV=… AGE=…` (a recording).")
    people = {}
    for r in csv.DictReader(open(RATINGS)):
        people.setdefault(r["person"], []).append(r)
    pw = max([8] + [len(p) + 2 for p in people])
    print(f"{'person':<{pw}}{'when':<12}{'source':<8}{'age':>4}{'HR':>5}{'RMSSD ms':>10}{'score':>7}  rating")
    for person, rows in people.items():
        rows.sort(key=lambda r: r["when"])
        for r in rows:
            print(f"{person:<{pw}}{r['when']:<12}{r['source'][:7]:<8}{r['age']:>4}{r['hr']:>5}{r['rmssd_ms']:>10}{r['score']:>7}  {r['rating']}")
        if len(rows) > 1:
            d = float(rows[-1]["score"]) - float(rows[0]["score"])
            trend = "rising" if d > 0.15 else "falling" if d < -0.15 else "stable"
            twice = len(rows) >= 2 and rows[-1]["rating"] == rows[-2]["rating"] == "HIGH"
            print(f"{'':<{pw}}trend over {len(rows)} recordings: {trend} ({d:+.2f})" + ("; HIGH twice in a row" if twice else ""))
    if any(r["source"] != "device" for rows in people.values() for r in rows):
        print("\n(source sample/mock = synthetic ECG: shows how the chain works, never a finding)")
    print("\nWhat a rating means (cut-offs checked on real CAP patients, awake + age model, leave-one-out):")
    res = ROOT / "docs" / "results.json"
    ex = json.loads(res.read_text())["experiments"][1]["examples"] if res.exists() else []
    lo = 0.0
    for hi, name, todo in BANDS:
        band = [e for e in ex if lo <= e["p_awake_age"] < hi]
        cap = f"{sum(e['group'] == 'rbd' for e in band)} of {len(band)} had RBD" if band else "run `make model`"
        print(f"  {name:<6} score {lo:.2f}–{min(hi, 1):.2f}   CAP: {cap:<16}  {todo}")
        lo = hi
    print("  About half of the CAP patients had RBD; in the general population about 1 % do, so a HIGH rating is a reason\n"
          "  to look closer, not a probability of disease. Only a sleep study (video-polysomnography) confirms RBD.")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = p.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("fetch")
    f.add_argument("--workers", type=int, default=4)
    t = sp.add_parser("train")
    t.add_argument("--mock", action="store_true", help="synthetic subjects, no download (pipeline test only)")
    t.add_argument("--perms", type=int, default=200, help="label permutations for the p-value")
    t.add_argument("--emg", action="store_true", help="add EMG features (coming soon)")
    c = sp.add_parser("predict")
    c.add_argument("--csv", required=True)
    c.add_argument("--fs", type=float, default=250.0)
    c.add_argument("--age", type=float, required=True, help="the model uses age (the data is age-confounded)")
    c.add_argument("--person", default="me", help="name or code, so repeat recordings form a trend")
    c.add_argument("--mock", action="store_true", help="train on synthetic subjects (tests the chain only)")
    s = sp.add_parser("samples")
    s.add_argument("--minutes", type=float, default=10.0)
    s.add_argument("--fs", type=float, default=250.0)
    sp.add_parser("ratings")
    args = p.parse_args()
    {"fetch": cmd_fetch, "train": cmd_train, "predict": cmd_predict, "samples": cmd_samples,
     "ratings": cmd_ratings}[args.cmd](args)


if __name__ == "__main__":
    main()
