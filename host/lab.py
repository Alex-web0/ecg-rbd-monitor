"""Lab tests on the ECG: the heart-rate tests of the Ewing battery, a mental-stress test and heartbeat ID (numpy only).

Every test is a fixed protocol of timed phases. Heartbeat ID runs on every test recording (auto_id): the person is
identified against everyone enrolled, then enrolled from this recording if they were not enrolled yet. The monitor app guides the person through the phases, records the ECG and
calls analyse() on the recording. Ewing limits are the published adult ones (Ewing & Clarke 1982; Ewing et al. 1985).
The stress and heartbeat-ID thresholds are this project's pre-set rules: check them on real recordings before trusting them.
"""
import csv
import json
import pathlib

import numpy as np

import hrv

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "data" / "lab_results.csv"     # one row per Ewing / stress test
IDS = ROOT / "data" / "ids.json"                # enrolled heartbeat templates
TRIALS = ROOT / "data" / "id_trials.csv"        # every identification, scored when the true person is known

MAX_REJECTED = 10.0     # % of beats a test may reject before it is called too noisy to grade
TOL = 0.3               # beat accepted within 30 % of its local median: these tests change heart rate quickly on purpose
BREATHS = 6

# name, what it measures, unit, decimals, (normal at or above, abnormal at or below), labels, phases (name, seconds, instruction)
PROTOCOLS = {
    "breathing": dict(
        name="Deep breathing", group="Ewing", unit="bpm", decimals=1, limits=(15, 10),
        measures="Heart-rate swing with slow deep breathing (vagal, parasympathetic)",
        prep="Sit upright, feet flat, hands relaxed. Follow the circle: in for 5 s, out for 5 s, six times.",
        phases=[("settle", 30, "Sit still and breathe normally")]
        + [("in", 5, "Breathe in slowly"), ("out", 5, "Breathe out slowly")] * BREATHS
        + [("after", 10, "Breathe normally")]),
    "standing": dict(
        name="Lying to standing", group="Ewing", unit="30:15", decimals=2, limits=(1.04, 1.00),
        measures="Heart-rate overshoot and recovery after standing up (30:15 ratio)",
        prep="Lie on your back, arms by your sides. When told, stand up in one movement (about 3 s) and stay still.",
        phases=[("lying", 60, "Lie still on your back"), ("standing", 60, "Stand up now and stay still")]),
    "stress": dict(
        name="Stress test", group="Stress", unit="bpm", decimals=1, limits=(5, 2), labels=("RESPONSE", "WEAK", "NONE"),
        measures="Heart-rate rise and HRV fall during timed mental arithmetic",
        prep="Sit still. Rest 2 min, solve sums on screen for 2 min (type the answer, press Enter), then rest 2 min.",
        phases=[("rest", 120, "Sit still and relax"), ("task", 120, "Solve the sums as fast as you can"),
                ("recovery", 120, "Stop. Sit still and relax")]),
}
LABELS = ("NORMAL", "BORDERLINE", "ABNORMAL")

PRE, POST = 0.25, 0.45     # heartbeat window around the R peak, s (P wave to T wave)
MATCH_MIN = 0.90           # median correlation needed to name someone, else "unknown". First real person: self ≥ 0.90 in 33 of
                           # 34 windows of 20 s (median 0.97); a different (synthetic) heartbeat scored 0.73. Check on more people.
ADAPT_MIN, ADAPT_W = 0.85, 0.3   # a graded test of an enrolled person updates their template (30 % weight) if it matches ≥ 0.85
ENROLL_MIN, IDENTIFY_MIN = 30, 8


def phase_times(test):
    """[(name, start s, end s, instruction)] for a protocol."""
    out, t = [], 0.0
    for name, sec, text in PROTOCOLS[test]["phases"]:
        out.append((name, t, t + sec, text))
        t += sec
    return out


def seconds(test):
    return sum(sec for _, sec, _ in PROTOCOLS[test]["phases"])


def grade(test, v):
    """NORMAL / BORDERLINE / ABNORMAL (stress: RESPONSE / WEAK / NONE) from the protocol limits."""
    p = PROTOCOLS[test]
    normal, abnormal = p["limits"]
    names = p.get("labels", LABELS)
    return names[0] if v >= normal else names[2] if v <= abnormal else names[1]


# ---------- beats ----------
def beats(x, fs):
    peaks = hrv.detect_r_peaks(np.asarray(x, float), fs)
    if len(peaks) < 12:
        return peaks, None
    rr, t, ok = hrv.clean_rr(peaks, TOL)
    return peaks, (rr, t, ok)


def _hr(rr):
    return 60.0 / float(np.mean(rr))


def _rmssd(rr, ok):
    d = np.diff(rr)[ok[1:] & ok[:-1]]
    return float(np.sqrt(np.mean(d ** 2)) * 1000) if len(d) >= 10 else None


# ---------- the tests ----------
def deep_breathing(rr, t, ok, ph):
    """Mean over the six breaths of (max − min heart rate) in each 10-s cycle, plus the E:I ratio (longest / shortest RR)."""
    ins = [p for p in ph if p[0] == "in"]
    outs = [p for p in ph if p[0] == "out"]
    swings, ratios = [], []
    for (_, a, _, _), (_, _, b, _) in zip(ins, outs):
        m = ok & (t >= a) & (t < b)
        if m.sum() >= 3:
            swings.append(60 / rr[m].min() - 60 / rr[m].max())
            ratios.append(rr[m].max() / rr[m].min())
    if len(swings) < 4:
        return None, "Fewer than 4 breathing cycles had clean beats."
    return float(np.mean(swings)), {"cycles": len(swings), "swing_per_cycle_bpm": [round(s, 1) for s in swings],
                                    "ei_ratio": round(float(np.mean(ratios)), 3)}


def lying_to_standing(rr, t, ok, ph):
    """30:15 ratio: longest RR around beat 30 (beats 20–40) ÷ shortest RR around beat 15 (beats 5–25) after standing."""
    stand = ph[1][1]
    after = np.flatnonzero(t > stand)
    if len(after) < 40:
        return None, "Fewer than 40 beats after standing."
    b15, b30 = after[4:25], after[19:40]
    b15, b30 = b15[ok[b15]], b30[ok[b30]]
    if len(b15) < 5 or len(b30) < 5:
        return None, "Too many rejected beats right after standing."
    short, long_ = rr[b15].min(), rr[b30].max()
    lying = ok & (t > stand - 30) & (t <= stand)
    base = _hr(rr[lying]) if lying.sum() >= 5 else None
    return float(long_ / short), {"shortest_rr_ms": round(short * 1000), "longest_rr_ms": round(long_ * 1000),
                                  "hr_lying": base and round(base, 1), "hr_peak": round(60 / short, 1),
                                  "hr_rise": base and round(60 / short - base, 1)}


def stress(rr, t, ok, ph, task=None):
    """Heart rate during the task minus at rest (last 90 s of rest vs the task without its first 15 s), plus RMSSD change."""
    (_, r0, r1, _), (_, a0, a1, _), (_, c0, c1, _) = ph
    wins = {"rest": (r1 - 90, r1), "task": (a0 + 15, a1), "recovery": (c0 + 15, c1)}
    out = {}
    for k, (lo, hi) in wins.items():
        m = (t >= lo) & (t < hi)
        if (ok & m).sum() < 20:
            return None, f"Fewer than 20 clean beats in the {k} phase."
        out[k] = (_hr(rr[ok & m]), _rmssd(rr[m], ok[m]))
    d = out["task"][0] - out["rest"][0]
    rm = {k: v[1] and round(v[1], 1) for k, v in out.items()}
    pct = round(100 * (rm["task"] - rm["rest"]) / rm["rest"], 1) if rm["rest"] and rm["task"] else None
    m = {"hr_rest": round(out["rest"][0], 1), "hr_task": round(out["task"][0], 1), "hr_recovery": round(out["recovery"][0], 1),
         "rmssd_rest": rm["rest"], "rmssd_task": rm["task"], "rmssd_recovery": rm["recovery"], "rmssd_change_pct": pct,
         "recovered": bool(out["recovery"][0] - out["rest"][0] < 3)}
    if task:
        m["sums_correct"], m["sums_total"] = int(task.get("correct", 0)), int(task.get("total", 0))
    return float(d), m


TESTS = {"breathing": deep_breathing, "standing": lying_to_standing, "stress": stress}


def analyse(test, x, fs, task=None):
    """Grade one Ewing or stress recording. Returns a dict with state 'done' or 'failed'."""
    ph = phase_times(test)
    peaks, b = beats(x, fs)
    res = {"test": test, "name": PROTOCOLS[test]["name"], "unit": PROTOCOLS[test]["unit"], "beats": int(len(peaks)),
           "phases": [[n, a, z] for n, a, z, _ in ph], "seconds": round(len(x) / fs, 1)}
    if b is None:
        return {**res, "state": "failed", "error": "Fewer than 12 beats found. Check the electrodes and repeat."}
    rr, t, ok = b
    rej = 100 * (1 - ok.mean())
    res.update(rejected_pct=round(float(rej), 1), series=[[round(float(a), 2), round(60 / float(r), 1)] for a, r, g in zip(t, rr, ok) if g])
    if rej > MAX_REJECTED:
        return {**res, "state": "failed", "error": f"{rej:.0f} % of beats rejected (limit {MAX_REJECTED:g} %). Keep still and repeat."}
    v, m = TESTS[test](rr, t, ok, ph, task) if test == "stress" else TESTS[test](rr, t, ok, ph)
    if v is None:
        return {**res, "state": "failed", "error": m + " Repeat the test."}
    v = round(v, PROTOCOLS[test]["decimals"])
    g = grade(test, v)
    return {**res, "state": "done", "value": v, "grade": g, "metrics": m, "explain": explain(test, v, g, m, res["beats"], res["rejected_pct"])}


# ---------- explanation of a result ----------
# one-sentence clinical verdict per test and grade, shown as a coloured tag
VERDICT = {
    "breathing": {"NORMAL": "Normal vagal control of the heart.",
                  "BORDERLINE": "Reduced vagal control: repeat the test before drawing conclusions.",
                  "ABNORMAL": "Low vagal control, as in early cardiac autonomic neuropathy: repeat and confirm with a second test."},
    "standing": {"NORMAL": "Normal heart-rate reflex on standing.",
                 "BORDERLINE": "Sluggish heart-rate reflex on standing: repeat the test.",
                 "ABNORMAL": "Absent heart-rate reflex on standing, as in autonomic neuropathy: repeat and check blood pressure standing."},
    "stress": {"RESPONSE": "Normal stress reaction.",
               "WEAK": "Blunted stress reaction: common in healthy people, not a medical finding.",
               "NONE": "No measurable stress reaction: not a medical finding on its own."},
}


def explain(test, value, grade, m, beats=None, rejected=None):
    """Plain explanation of one graded result: in short, what happened (a few key numbers), why the body does this,
    what it means medically, and whether the test itself could explain it. Returns {"abstract", "sections"}."""
    good = grade in ("NORMAL", "RESPONSE")
    low = grade in ("ABNORMAL", "NONE")
    meds = " Beta-blockers and some other medicines flatten these heart-rate responses."
    if test == "breathing":
        short = {"NORMAL": "Your heart sped up and slowed down strongly with each breath: the nerve that controls your heart works well.",
                 "BORDERLINE": "Your heart rate followed your breathing, but less than expected.",
                 "ABNORMAL": "Your heart rate barely changed with your breathing."}[grade]
        happened = f"With slow, deep breaths your heart rate rose and fell by {value:.0f} bpm per breath. Healthy adults reach at least 15 bpm."
        why = ("Breathing in briefly releases the vagus nerve's brake on the heart, so it speeds up; breathing out puts the brake back "
               "on. The bigger this swing, the better the vagus nerve controls the heart.")
        med = ("Normal. This is the most sensitive bedside test of the heart's nerve supply, and yours shows no sign of damage."
               if good else
               "A small swing is the earliest sign of damage to the heart's nerves (cardiac autonomic neuropathy), seen in diabetes, "
               "Parkinson's disease and with ageing. One low result is not a diagnosis: guidelines ask for at least two abnormal "
               "heart-rate tests, repeated, before calling it neuropathy.")
        test_cause = "Shallow breaths or not following the circle give a low result. Anxiety, coffee or recent exercise lower it too." + meds
    elif test == "standing":
        short = {"NORMAL": "When you stood up your heart sped up and then settled again, as it should.",
                 "BORDERLINE": "When you stood up your heart sped up but settled back only a little.",
                 "ABNORMAL": "When you stood up your heart did not settle back after speeding up."}[grade]
        happened = (f"Your heart rate went from {m.get('hr_lying') or 0:.0f} bpm lying to {m.get('hr_peak') or 0:.0f} bpm about 15 beats after "
                    f"standing, then slowed again. Ratio {value:.2f}; healthy is 1.04 or more.")
        why = ("Standing pulls blood into the legs and blood pressure dips. The heart speeds up to compensate, then pressure sensors "
               "in the neck (the baroreflex) slow it down again. The ratio measures that slowing back.")
        med = ("Normal. Your blood-pressure reflex and the nerve control of your heart respond correctly to standing."
               if good else
               "A weak settle-back points to a slow blood-pressure reflex, as in autonomic neuropathy (diabetes, Parkinson's). "
               "People with it can feel dizzy when they stand. A doctor would also measure blood pressure lying and standing, "
               "which this device cannot.")
        med += (" A large jump in heart rate on standing is normal for a few seconds; only a rise of 30 bpm or more lasting 10 "
                "minutes suggests POTS (postural tachycardia), which this short test does not check.")
        test_cause = "Standing up slowly or late, or moving after standing, blunts the result." + meds
    else:   # stress
        r0, r1 = m.get("hr_rest"), m.get("hr_task")
        pc = m.get("rmssd_change_pct")
        short = {"RESPONSE": "Your body reacted clearly to the mental stress, as expected.",
                 "WEAK": "Your body reacted only slightly to the mental stress.",
                 "NONE": "Your body did not react measurably to the mental stress."}[grade]
        happened = (f"Your heart rate went from {r0:.0f} bpm at rest to {r1:.0f} bpm during the sums ({value:+.1f} bpm). "
                    "A clear stress response is a rise of 5 bpm or more."
                    + (" Your heart-rate variability did not drop, which it normally does under stress." if pc is not None and pc >= 0 else
                       " Your heart-rate variability dropped, as it normally does under stress." if pc is not None and pc < -10 else ""))
        why = ("Mental pressure switches on the 'fight or flight' (sympathetic) system and releases the vagus brake: the heart speeds "
               "up and its beat-to-beat variation falls. When the task ends both should return to rest.")
        med = ("This is not a diagnostic test, and one session says little about health. In research, people whose heart rate "
               "reacts very strongly to stress again and again have more high blood pressure later, and repeatedly very weak "
               "reactions have been linked with low motivation and with depression. " +
               ("Yours is in the expected range." if good else "A single weak or absent response is common in healthy people."))
        ok, n = m.get("sums_correct"), m.get("sums_total")
        test_cause = ""
        if n:
            test_cause += (f"You got {ok} of {n} sums right, so the task was probably too hard and you may have stopped trying. "
                           if ok / n < 0.4 else f"You got {ok} of {n} sums right. ")
        r2 = m.get("hr_recovery")
        if m.get("recovered") is False and r2 is not None and r0 is not None:
            test_cause += f"Two minutes after the sums your heart rate was still {r2 - r0:.0f} bpm above rest: you had not fully settled. "
        test_cause += "Feeling relaxed about the task, or being tense already at rest, both shrink the difference." + meds
    rel = f" Based on {beats} heartbeats, {rejected} % discarded." if beats is not None else ""
    if not good and not low:
        span = "a clear response and none" if test == "stress" else "normal and abnormal"
        test_cause = f"{grade.capitalize()} means between {span}; repeating the test once is the usual next step. " + test_cause
    return {"abstract": short, "verdict": VERDICT[test][grade], "sections": [("What happened", happened), ("Why the body does this", why),
                                            ("What it means medically", med), ("Could it be the test?", test_cause + rel)]}


def explain_id(info):
    """One plain sentence on the heartbeat ID run on a test."""
    if not info:
        return None
    if "predicted" in info:
        t = (f"Your heartbeat shape was recognised as {info['predicted']}." if info["predicted"] else
             "Your heartbeat shape did not match anyone enrolled closely enough.")
        t += f" Match {info['score']:.2f} (1 = identical; a name needs {MATCH_MIN:.2f})."
    else:
        t = "Nobody was enrolled yet."
    if info.get("enrolled_now"):
        t += " Your heartbeat shape is now stored, so later tests can recognise you."
    if info.get("updated"):
        t += " Your stored shape was refreshed with this test."
    return t


def parse_detail(detail):
    """The 'key=value' measurements saved in lab_results.csv, back as numbers."""
    out = {}
    for part in (detail or "").split():
        k, _, v = part.partition("=")
        if v in ("True", "False"):
            out[k] = v == "True"
        elif v == "None":
            out[k] = None
        else:
            try:
                out[k] = int(v) if v.lstrip("-").isdigit() else float(v)
            except ValueError:
                out[k] = v
    return out


# ---------- heartbeat ID ----------
def beat_shapes(x, fs, peaks):
    """One row per beat: the 1–40 Hz ECG from PRE before to POST after the R peak, centred and scaled to unit length."""
    bp = hrv.bandpass(np.asarray(x, float), fs, 1.0, 40.0)
    a, b = int(PRE * fs), int(POST * fs)
    idx = np.round(np.asarray(peaks) * fs).astype(int)
    idx = idx[(idx - a >= 0) & (idx + b < len(bp))]
    B = bp[idx[:, None] + np.arange(-a, b)] if len(idx) else np.zeros((0, a + b))
    B = B - B.mean(1, keepdims=True)
    return B / (np.linalg.norm(B, axis=1, keepdims=True) + 1e-12)


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-12)


def enroll(x, fs):
    """Average beat shape of a recording, or an error. Beats unlike the median beat (r < 0.8) are left out."""
    peaks, _ = beats(x, fs)
    B = beat_shapes(x, fs, peaks)
    if len(B) < ENROLL_MIN:
        return None, f"Only {len(B)} beats found (need {ENROLL_MIN}). Check the electrodes and repeat."
    med = _unit(np.median(B, 0))
    good = B @ med > 0.8
    if good.sum() < ENROLL_MIN:
        return None, f"Only {int(good.sum())} consistent beats (need {ENROLL_MIN}). Keep still and repeat."
    tpl = _unit(B[good].mean(0))
    return {"template": [round(float(v), 5) for v in tpl], "fs": fs, "beats": int(good.sum()),
            "consistency": round(float(np.median(B[good] @ tpl)), 3), "hr": round(60 * len(peaks) / (len(x) / fs), 1)}, None


def identify(x, fs, gallery):
    """Rank the enrolled people by the median correlation of this recording's beats with their template."""
    peaks, _ = beats(x, fs)
    B = beat_shapes(x, fs, peaks)
    if len(B) < IDENTIFY_MIN:
        return None, f"Only {len(B)} beats found (need {IDENTIFY_MIN}). Check the electrodes and repeat."
    ranking = []
    for name, g in gallery.items():
        if g["fs"] != fs or len(g["template"]) != B.shape[1]:
            continue
        ranking.append((name, round(float(np.median(B @ np.array(g["template"]))), 3)))
    if not ranking:
        return None, "Nobody is enrolled yet. Enroll at least one person first."
    ranking.sort(key=lambda r: -r[1])
    best, score = ranking[0]
    second = ranking[1][1] if len(ranking) > 1 else None
    return {"ranking": ranking, "predicted": best if score >= MATCH_MIN else None, "score": score,
            "margin": round(score - second, 3) if second is not None else None, "beats": len(B)}, None


def auto_id(x, fs, person, gallery):
    """Heartbeat ID on any test recording. Returns (info for the result card and trial row, new template or None).
    Correct = named as this person if they were enrolled, or "unknown" if they were not (no false match).
    An enrolled person whose beats still match their template (≥ ADAPT_MIN) gets the template updated, so it follows
    slow changes (electrode position, heart rate) instead of drifting away from them."""
    info, entry = {"enrolled_before": person in gallery}, None
    if gallery:
        r, err = identify(x, fs, gallery)
        if err:
            info["error"] = err
        else:
            ok = r["predicted"] == person if person in gallery else r["predicted"] is None
            info.update(predicted=r["predicted"], score=r["score"], margin=r["margin"], correct="yes" if ok else "no",
                        ranking=r["ranking"][:3])
    new, err = enroll(x, fs)
    if person not in gallery:
        if new:
            entry, info["enrolled_now"] = new, new["beats"]
        else:
            info["enroll_error"] = err
    elif new and new["fs"] == gallery[person]["fs"]:
        old = np.array(gallery[person]["template"])
        if float(old @ np.array(new["template"])) >= ADAPT_MIN:
            tpl = _unit((1 - ADAPT_W) * old + ADAPT_W * np.array(new["template"]))
            entry = {**gallery[person], "template": [round(float(v), 5) for v in tpl],
                     "beats": gallery[person]["beats"] + new["beats"], "consistency": new["consistency"]}
            info["updated"] = True
    return info, entry


# ---------- storage ----------
RESULT_COLS = ["when", "person", "age", "source", "test", "value", "unit", "grade", "detail", "file"]
TRIAL_COLS = ["when", "actual", "predicted", "score", "margin", "correct", "source", "file"]


def _append(path, cols, row):
    path.parent.mkdir(exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        if new:
            w.writeheader()
        w.writerow(row)


def read_rows(path):
    return list(csv.DictReader(open(path))) if path.exists() else []


def save_result(row):
    _append(RESULTS, RESULT_COLS, row)


def save_trial(row):
    _append(TRIALS, TRIAL_COLS, row)


def _rewrite(path, cols, old, new):
    """Replace a person's name in the given columns of a CSV file, keeping its header and order."""
    if not path or not path.exists():
        return
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        fields, rows = rd.fieldnames, list(rd)
    for r in rows:
        for c in cols:
            if r.get(c) == old:
                r[c] = new
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fields)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def rename(old, new, ratings=None):
    """Rename someone identified by heartbeat everywhere (templates, results, ID trials, RBD ratings): the same person,
    not a new one. Refused if the new name already belongs to someone else. Returns an error text or None."""
    g = load_gallery()
    if old not in g:
        return f"{old} is not enrolled"
    if new == old:
        return None
    used = new in g or any(r["person"] == new for r in read_rows(RESULTS))
    used = used or bool(ratings and any(r["person"] == new for r in read_rows(ratings)))
    if used:
        return f"{new} is already someone else"
    g[new] = g.pop(old)
    save_gallery(g)
    for path, cols in ((RESULTS, ["person"]), (TRIALS, ["actual", "predicted"]), (ratings, ["person"])):
        _rewrite(path, cols, old, new)
    return None


def load_gallery():
    return json.loads(IDS.read_text()) if IDS.exists() else {}


def save_gallery(g):
    IDS.parent.mkdir(exist_ok=True)
    IDS.write_text(json.dumps(g, indent=1))
