"""ECG monitor GUI: live sweep trace, heart rate and HRV, guided lab tests (Ewing heart-rate tests, stress test,
heartbeat ID), a timed recording → RBD-like rating, and the history.

    python3 host/monitor.py                 # the board on --port; opens http://127.0.0.1:8765 in the browser
    python3 host/monitor.py --port /dev/cu.ECG-ESP8266   # the board over Bluetooth (HC-05/HC-06 module)
    python3 host/monitor.py --mock          # synthetic ECG, no board (never a finding)

The source (USB port, Bluetooth port or mock) can also be switched in the page. A BLE module (HM-10 type) is read by
the page itself with browser Bluetooth; the page posts the lines to /api/push and the source becomes "browser". The page's serial monitor shows the raw lines.

Same chain as ecg_logger.py (parse → 50 Hz notch → CSV in data/), lab.py (protocols → graded results in
data/lab_results.csv, heartbeat templates in data/ids.json, identifications in data/id_trials.csv) and rbd_model.py
(HRV → awake + age model → data/ratings.csv), shown in a browser page (monitor.html). Standard library only, plus numpy and pyserial.
"""
import argparse
import csv
import datetime
import glob
import json
import pathlib
import re
import threading
import time
import urllib.parse
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

import hrv
import lab
import rbd_model
from ecg_logger import notch

HERE = pathlib.Path(__file__).resolve().parent
ROOT = rbd_model.ROOT
KEEP_S = 60          # seconds of signal kept for vitals and the RR tachogram
ID_EVERY_S, ID_WINDOW_S = 5, 20   # live heartbeat ID: every 5 s on the last 20 s; a change needs two checks in a row
NAME_RE = re.compile(r"^[A-Za-z0-9 _.-]{1,40}$")
AGE_RANGE = (5, 110)


def check_person(person, age, need_age=True):
    """Error text, or None. The same rules as the page, so a bad request never starts a recording."""
    if not NAME_RE.match(person or ""):
        return "enter a name or ID: letters, digits, space, _ . - (up to 40)"
    if need_age and not (isinstance(age, (int, float)) and AGE_RANGE[0] <= age <= AGE_RANGE[1]):
        return f"enter the age in years ({AGE_RANGE[0]}–{AGE_RANGE[1]})"
    return None


class Monitor:
    """Reads the device in a thread, keeps the last minute, computes vitals once a second, records and rates."""

    def __init__(self, args):
        self.args, self.fs = args, args.fs
        self.lock = threading.Lock()
        self.n = 0                                     # samples received since start
        self.filt = deque(maxlen=int(KEEP_S * self.fs))
        self.raw = deque(maxlen=int(4 * self.fs))
        self.vitals, self.device, self.rec, self.result = {}, "connecting", None, None
        self.port, self.mock, self.switch = args.port, args.mock, False   # the source can be changed from the page
        self.lines, self.nlines = deque(maxlen=400), 0   # raw text lines for the serial monitor
        self.model = None                              # (score, tag, age range), loaded in the background
        self.t_rate = deque(maxlen=50)                 # (monotonic time, n) to measure the real sample rate
        self.lab, self.lab_result = None, None         # a guided lab test in progress, and the last one's result
        self.who, self.id_last = None, None            # live heartbeat ID: who is wired up now, and the previous check
        self.pushed, self.push_t = deque(maxlen=int(10 * self.fs)), 0.0   # lines the page sends from browser Bluetooth

    # ---------- device ----------
    def open(self):
        if self.mock:
            import ecg_sim
            return ecg_sim.MockSerial(self.fs, seconds=900)
        if self.port == BROWSER:
            return Pushed(self)
        import serial
        return serial.Serial(self.port, self.args.baud, timeout=0.05)

    def read_loop(self):
        while True:
            self.switch, ser = False, None
            f = notch(self.fs)
            try:
                ser = self.open()
                time.sleep(0.5)                        # the board resets when the USB port opens
                ser.reset_input_buffer()
                self.device = "mock" if self.mock else "live"
                while not self.switch:
                    if not ser.in_waiting:
                        time.sleep(0.01)
                        continue
                    text = ser.readline().decode("ascii", "replace").strip()
                    if text:
                        self.lines.append((round(time.time(), 3), text))
                        self.nlines += 1
                    try:
                        raw = min(1023, max(0, int(text)))
                    except ValueError:
                        continue                       # partial line, boot text or Bluetooth setup commands
                    self.sample(raw, f(raw))
            except Exception as exc:                   # unplugged, port busy, Bluetooth out of range: show it and retry
                self.device = f"no device on {self.port}: {str(exc).split(':')[0][:60]}"
                if not self.mock and self.port != BROWSER and not pathlib.Path(self.port).exists():
                    other = fallback_port(self.port)   # the chosen port is gone: try USB, then the ECG Bluetooth module
                    if other:
                        self.port = other
                for _ in range(20):
                    if self.switch:
                        break
                    time.sleep(0.1)
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass

    def push(self, text):
        """Lines from the page's browser-Bluetooth link."""
        self.pushed.extend(text.splitlines())
        self.push_t = time.monotonic()

    def use(self, source):
        """Switch to another serial port, or to "mock". Not while recording."""
        with self.lock:
            if self.rec or self.lab:
                return "stop the recording first"
            self.filt.clear()
            self.raw.clear()
        self.mock = source == "mock"
        if not self.mock:
            self.port = source
        self.device, self.switch = "connecting", True
        return None

    def sample(self, raw, y):
        with self.lock:
            self.filt.append(y)
            self.raw.append(raw)
            self.n += 1
            r = self.rec
            if r:
                r["out"].writerow([r["k"], f"{r['k'] / self.fs:.4f}", datetime.datetime.now().isoformat(timespec="milliseconds"), raw, f"{y:.2f}"])
                r["x"].append(y)
                r["k"] += 1
                if r["k"] >= r["limit"]:
                    self.finish()
            L = self.lab
            if L:
                L["out"].writerow([L["k"], f"{L['k'] / self.fs:.4f}", datetime.datetime.now().isoformat(timespec="milliseconds"), raw, f"{y:.2f}"])
                L["x"].append(y)
                L["k"] += 1
                if L["k"] >= L["limit"]:
                    self.lab_finish()

    # ---------- vitals, once a second ----------
    def vitals_loop(self):
        while True:
            time.sleep(1)
            self.t_rate.append((time.monotonic(), self.n))
            with self.lock:
                x, raw = np.array(self.filt), np.array(self.raw)
            v = {"rate": 0.0, "hr": None, "rmssd": None, "sdnn": None, "rr": [], "quality": "NO SIGNAL", "seconds": len(x) / self.fs}
            (t0, n0), (t1, n1) = self.t_rate[0], self.t_rate[-1]
            v["rate"] = (n1 - n0) / (t1 - t0) if t1 > t0 else 0.0
            rail = float(np.mean((raw <= 2) | (raw >= 1021))) if len(raw) else 0.0
            if len(x) >= 8 * self.fs:
                peaks = hrv.detect_r_peaks(x, self.fs)
                if len(peaks) >= 6:
                    rr, t, ok = hrv.clean_rr(peaks)
                    good = rr[ok] if ok.any() else rr
                    v["hr"] = 60 / float(np.median(good[-8:]))
                    d = np.diff(rr)[ok[1:] & ok[:-1]]
                    if len(d) >= 20:
                        v["rmssd"] = float(np.sqrt(np.mean(d ** 2)) * 1000)
                        v["sdnn"] = float(good.std() * 1000)
                    v["rr"] = [[round(float(a - t[-1]), 2), round(float(b) * 1000), bool(c)] for a, b, c in zip(t, rr, ok)]
                    v["rejected"] = float(100 * (1 - ok.mean())) if len(ok) >= 11 else 0.0
                    v["quality"] = "GOOD" if v["rejected"] <= 5 else "NOISY"
            if rail > 0.02:
                v["quality"] = "LEADS OFF / CLIPPING"
            self.vitals = v

    # ---------- recording and rating ----------
    def busy(self):
        if self.device not in ("live", "mock"):
            return "no device: connect the board or pick a source"
        if self.rec or self.lab:
            return "a recording is already running"
        return None

    def open_csv(self, kind, person):
        safe = re.sub(r"[^A-Za-z0-9_-]", "", person) or "anon"
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = ROOT / "data" / f"{kind}_{stamp}_{'mock_' if self.mock else ''}{safe}.csv"
        path.parent.mkdir(exist_ok=True)
        fh = open(path, "w", newline="")
        out = csv.writer(fh)
        out.writerow(["sample", "t_s", "iso_timestamp", "adc_raw", "adc_filtered"])
        return path, fh, out

    def start(self, person, age, minutes):
        with self.lock:
            err = self.busy()
            if err:
                return err
            path, fh, out = self.open_csv("ecg", person)
            self.rec = {"person": person, "age": age, "path": path, "fh": fh, "out": out, "x": [], "k": 0, "mock": self.mock,
                        "limit": int(minutes * 60 * self.fs), "started": time.time()}
            self.result = None
        return None

    def finish(self):
        """Close the file and rate the recording in a thread (called with the lock held)."""
        r, self.rec = self.rec, None
        r["fh"].close()
        self.result = {"state": "rating", "file": str(r["path"].relative_to(ROOT))}
        threading.Thread(target=self.rate, args=(r,), daemon=True).start()

    def stop(self):
        with self.lock:
            if self.rec:
                self.finish()

    def rate(self, r):
        while self.model is None:
            time.sleep(0.2)
        x = np.array(r["x"])
        when = datetime.date.today().isoformat()
        row = rbd_model.rate(x, self.fs, r["age"], r["person"], when, "mock" if r["mock"] else "device", self.model)
        res = {"state": "done", "file": str(r["path"].relative_to(ROOT)), "minutes": len(x) / self.fs / 60, "model": self.model[1]}
        if row is None:
            res.update(state="failed", error="Not enough clean beats for HRV (need at least 60 beats and no more than 5 % rejected). "
                                              "Check the electrodes and record again, lying still.")
        else:
            band = rbd_model.rating(float(row["score"]))
            res.update(row=row, meaning=band[2], extrapolated="extrapolated" in row["rating"], rating=band[1])
        self.result = res

    # ---------- live heartbeat ID ----------
    def id_loop(self):
        """Who is wired up? Identify the last 20 s against everyone enrolled; publish only answers seen twice in a row."""
        while True:
            time.sleep(ID_EVERY_S)
            try:
                if self.lab or self.rec:
                    continue                           # a test identifies its own recording
                g = lab.load_gallery()
                q = self.vitals.get("quality")
                with self.lock:
                    x = np.array(list(self.filt)[-int(ID_WINDOW_S * self.fs):])
                if not g or q not in ("GOOD", "NOISY") or len(x) < ID_WINDOW_S * self.fs:
                    self.who, self.id_last = None, None
                    continue
                r, err = lab.identify(x, self.fs, g)
                if err:
                    continue
                answer = r["predicted"]
                if self.id_last is not None and self.id_last == (answer,):
                    self.who = {"person": answer, "score": r["score"], "best": r["ranking"][0][0]}
                self.id_last = (answer,)
            except Exception:                          # live ID is a convenience: never let it stop the monitor
                pass

    def id_info(self, person):
        """The person's template, their logged scores, and the last 20 s of signal compared with it (for the ID dialog)."""
        g = lab.load_gallery()
        if person not in g:
            return None
        e = g[person]
        tpl = np.array(e["template"])
        out = {k: e[k] for k in ("template", "fs", "beats", "consistency", "hr", "when") if k in e}
        out.update(person=person, pre=lab.PRE, post=lab.POST, match_min=lab.MATCH_MIN,
                   trials=[r for r in lab.read_rows(lab.TRIALS) if r["actual"] == person or r["predicted"] == person],
                   others={n: round(float(tpl @ np.array(v["template"])), 3) for n, v in g.items() if n != person and len(v["template"]) == len(tpl)})
        with self.lock:
            x = np.array(list(self.filt)[-int(ID_WINDOW_S * self.fs):])
        if len(x) >= 5 * self.fs and not self.lab and self.vitals.get("quality") in ("GOOD", "NOISY"):
            peaks, _ = lab.beats(x, self.fs)
            B = lab.beat_shapes(x, self.fs, peaks)
            if len(B) >= lab.IDENTIFY_MIN and B.shape[1] == len(tpl):
                c = B @ tpl
                out["live"] = {"beat": [round(float(v), 4) for v in lab._unit(np.median(B, 0))], "beats": len(B),
                               "score": round(float(np.median(c)), 3), "spread": [round(float(v), 3) for v in np.percentile(c, [10, 90])]}
        return out

    def rename(self, old, new):
        if not NAME_RE.match(new or ""):
            return "enter a name or ID: letters, digits, space, _ . - (up to 40)"
        if self.lab and self.lab["person"] == old:
            return "wait until the test has finished"
        err = lab.rename(old, new, rbd_model.RATINGS)
        if not err and self.who and self.who["person"] == old:
            self.who = {**self.who, "person": new, "best": new}
        return err

    # ---------- guided lab tests ----------
    def lab_start(self, test, person, age):
        """Start a lab protocol for a named person (heartbeat ID runs on it automatically afterwards)."""
        if test not in lab.PROTOCOLS:
            return "unknown test"
        err = check_person(person, age)
        if err:
            return err
        with self.lock:
            err = self.busy()
            if err:
                return err
            path, fh, out = self.open_csv(f"lab_{test}", person)
            self.lab = {"test": test, "person": person, "age": age, "path": path, "fh": fh, "out": out, "x": [], "k": 0,
                        "limit": int(lab.seconds(test) * self.fs), "mock": self.mock, "task": None}
            self.lab_result = None
        return None

    def lab_stop(self):
        """Abort: the partial file is deleted and nothing is graded."""
        with self.lock:
            L, self.lab = self.lab, None
        if L:
            L["fh"].close()
            L["path"].unlink(missing_ok=True)
            self.lab_result = {"state": "aborted", "test": L["test"], "person": L["person"]}

    def lab_finish(self):
        """Close the file and analyse in a thread (called with the lock held)."""
        L, self.lab = self.lab, None
        L["fh"].close()
        self.lab_result = {"state": "analysing", "test": L["test"], "person": L["person"], "file": str(L["path"].relative_to(ROOT))}
        threading.Thread(target=self.lab_analyse, args=(L,), daemon=True).start()

    def lab_analyse(self, L):
        test, x, file = L["test"], np.array(L["x"]), str(L["path"].relative_to(ROOT))
        source = "mock" if L["mock"] else "device"
        when = datetime.datetime.now().isoformat(timespec="minutes")
        base = {"test": test, "person": L["person"], "age": L["age"], "file": file, "mock": L["mock"], "when": when}
        try:
            res = {**base, **lab.analyse(test, x, self.fs, L["task"])}
            if res["state"] == "done":
                m = res["metrics"]
                detail = " ".join(f"{k}={v}" for k, v in m.items() if not isinstance(v, list))
                lab.save_result({"when": when, "person": L["person"], "age": f"{L['age']:g}", "source": source, "test": test,
                                 "value": res["value"], "unit": res["unit"], "grade": res["grade"], "detail": detail, "file": file})
                res["id"] = self.heartbeat_id(x, L["person"], source, when, file)   # only clean, graded recordings
                res["explain"]["id"] = lab.explain_id(res["id"])
        except Exception as exc:                       # an analysis bug must never kill the monitor
            res = {**base, "state": "failed", "error": f"analysis error: {exc}"}
        self.lab_result = res

    def heartbeat_id(self, x, person, source, when, file):
        """Identify the person from this test's beats, log the trial, and enroll them if they are new."""
        g = lab.load_gallery()
        info, entry = lab.auto_id(x, self.fs, person, g)
        if "correct" in info:
            lab.save_trial({"when": when, "actual": person, "predicted": info["predicted"] or "unknown", "score": info["score"],
                            "margin": "" if info["margin"] is None else info["margin"], "correct": info["correct"],
                            "source": source, "file": file})
        if entry:
            g[person] = {**entry, "when": when, "source": source, "file": file}
            lab.save_gallery(g)
        return info

    def lab_task(self, correct, total):
        with self.lock:
            if self.lab and self.lab["test"] == "stress":
                self.lab["task"] = {"correct": int(correct), "total": int(total)}

    def load_model(self):
        mock = self.args.mock_model or not (rbd_model.CACHE / "cohort.json").exists()
        self.model = rbd_model.awake_scorer(mock=mock)

    # ---------- state for the page ----------
    def state(self):
        rec = self.rec
        return {"device": self.device, "mock": self.mock, "port": self.port, "baud": self.args.baud, "fs": self.fs, "vitals": self.vitals,
                "model": self.model[1] if self.model else "loading model…",
                "ages": list(self.model[2]) if self.model else None,
                "rec": rec and {"person": rec["person"], "age": rec["age"], "done": rec["k"], "limit": rec["limit"], "file": rec["path"].name},
                "result": self.result, "lab": self.lab_state(), "lab_result": self.lab_result, "who": self.who}

    def lab_state(self):
        L = self.lab
        return L and {"test": L["test"], "person": L["person"], "age": L["age"], "k": L["k"], "limit": L["limit"], "file": L["path"].name}



def bands():
    """Rating bands with how many real CAP patients in each band had RBD (experiment B, awake + age, leave-one-out)."""
    res = ROOT / "docs" / "results.json"
    ex = json.loads(res.read_text())["experiments"][1]["examples"] if res.exists() else []
    out, lo = [], 0.0
    for hi, name, todo in rbd_model.BANDS:
        b = [e for e in ex if lo <= e["p_awake_age"] < hi]
        out.append({"name": name, "lo": lo, "hi": min(hi, 1.0), "todo": todo, "rbd": sum(e["group"] == "rbd" for e in b), "n": len(b)})
        lo = hi
    return out


BROWSER = "browser"     # source name for lines pushed by the page (browser Bluetooth)


class Pushed:
    """Stands in for serial.Serial on the lines the page pushes. No lines for 3 s → OSError, like an unplugged port."""

    def __init__(self, mon):
        self.mon = mon
        mon.push_t = max(mon.push_t, time.monotonic())   # a grace period after switching

    @property
    def in_waiting(self):
        if self.mon.pushed:
            return len(self.mon.pushed)
        if time.monotonic() - self.mon.push_t > 3:
            raise OSError("no data from browser Bluetooth")
        return 0

    def readline(self):
        return (self.mon.pushed.popleft() + "\n").encode()

    def reset_input_buffer(self):
        self.mon.pushed.clear()

    def close(self):
        pass


def ports():
    """Serial ports a board can be on: USB adapters and paired Bluetooth serial modules (HC-05/HC-06)."""
    skip = ("Bluetooth-Incoming-Port", "debug-console", "wlan-debug")
    try:
        from serial.tools import list_ports
        found = [(p.device, p.vid is not None) for p in list_ports.comports()]
    except ImportError:
        found = [(d, False) for d in glob.glob("/dev/cu.*")]
    usb = ("usbserial", "usbmodem", "wchusbserial", "SLAB", "ttyUSB", "ttyACM")
    return [{"device": d, "kind": "USB" if is_usb or any(k in d for k in usb) else "Bluetooth"}
            for d, is_usb in sorted(found) if not any(k in d for k in skip)]


def fallback_port(current):
    """Another port the board may be on: a USB serial adapter first, then a Bluetooth module named ECG-… or HC-0…"""
    found = [p for p in ports() if p["device"] != current]
    usb = [p["device"] for p in found if p["kind"] == "USB"]
    bt = [p["device"] for p in found if re.search(r"ECG|HC-?0[56]", p["device"], re.I)]
    return (usb + bt or [None])[0]


def handler(mon):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body, ctype="application/json", code=200):
            body = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                return self.send((HERE / "monitor.html").read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/ratings":
                rows = list(csv.DictReader(open(rbd_model.RATINGS))) if rbd_model.RATINGS.exists() else []
                return self.send({"rows": rows, "bands": bands()})
            if self.path == "/api/lab":
                g = lab.load_gallery()
                return self.send({"protocols": {k: {**{f: v for f, v in p.items() if f != "phases"},
                                                    "phases": [[n, a, z, t] for n, a, z, t in lab.phase_times(k)]}
                                                for k, p in lab.PROTOCOLS.items()},
                                  "rows": [{**r, "explain": lab.explain(r["test"], float(r["value"]), r["grade"], lab.parse_detail(r["detail"]))}
                                           for r in lab.read_rows(lab.RESULTS) if r["test"] in lab.PROTOCOLS], "trials": lab.read_rows(lab.TRIALS), "match_min": lab.MATCH_MIN,
                                  "ids": [{"person": n, "beats": v["beats"], "consistency": v["consistency"], "when": v["when"],
                                           "source": v["source"]} for n, v in g.items()]})
            if self.path.startswith("/api/lab/series?file="):   # the heart-rate curve of a saved test, from its recording
                file = urllib.parse.unquote(self.path.split("=", 1)[1])
                row = next((r for r in lab.read_rows(lab.RESULTS) if r["file"] == file), None)   # only files in the results table
                if not row or not (ROOT / file).exists():
                    return self.send({"error": "recording not found"}, code=404)
                x = np.loadtxt(ROOT / file, delimiter=",", skiprows=1, usecols=4, ndmin=1)
                res = lab.analyse(row["test"], x, mon.fs)
                return self.send({k: res.get(k) for k in ("series", "phases", "beats", "rejected_pct")})
            if self.path.startswith("/api/lab/idinfo?person="):   # one person's heartbeat template, and how the live beats match it
                person = urllib.parse.unquote(self.path.split("=", 1)[1])
                info = mon.id_info(person)
                return self.send(info or {"error": "not enrolled"}, code=200 if info else 404)
            if self.path == "/api/ports":
                return self.send({"ports": ports(), "current": "mock" if mon.mock else mon.port})
            if self.path == "/stream":
                return self.stream()
            self.send({"error": "not found"}, code=404)

        def do_POST(self):
            data = self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0)
            if self.path == "/api/push":               # text lines from browser Bluetooth, not JSON
                mon.push(data.decode("ascii", "replace"))
                return self.send({"ok": True})
            body = json.loads(data or b"{}")
            if self.path == "/api/record":
                try:
                    age, minutes = float(body["age"]), float(body.get("minutes", 10))
                except (KeyError, ValueError):
                    return self.send({"error": "enter the person's age"}, code=400)
                person = str(body.get("person", "")).strip()
                err = check_person(person, age) or mon.start(person, age, minutes)
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
            if self.path == "/api/source":
                err = mon.use(str(body.get("port", "")).strip() or "mock")
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
            if self.path == "/api/lab/start":
                age = body.get("age")
                try:
                    age = float(age) if age not in (None, "") else None
                except (TypeError, ValueError):
                    age = None
                err = mon.lab_start(str(body.get("test", "")), str(body.get("person", "")).strip(), age)
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
            if self.path == "/api/lab/stop":
                mon.lab_stop()
                return self.send({"ok": True})
            if self.path == "/api/lab/task":
                mon.lab_task(body.get("correct", 0), body.get("total", 0))
                return self.send({"ok": True})
            if self.path == "/api/lab/rename":
                err = mon.rename(str(body.get("old", "")), str(body.get("new", "")).strip())
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
            if self.path == "/api/lab/forget":
                g = lab.load_gallery()
                g.pop(str(body.get("person", "")), None)
                lab.save_gallery(g)
                return self.send({"ok": True})
            if self.path == "/api/lab/redetect":       # the page cleared the person: start live ID afresh
                mon.who, mon.id_last = None, None
                return self.send({"ok": True})
            if self.path == "/api/stop":
                mon.stop()
                return self.send({"ok": True})
            self.send({"error": "not found"}, code=404)

        def stream(self):
            """Server-sent events: new filtered samples and raw serial lines every 40 ms, the full state every second."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            sent, sent_lines, last_state = mon.n, mon.nlines, 0.0
            try:
                while True:
                    with mon.lock:
                        new = min(mon.n - sent, len(mon.filt))
                        ys = list(mon.filt)[-new:] if new > 0 else []
                        sent = mon.n
                    new_lines = min(mon.nlines - sent_lines, len(mon.lines))
                    sent_lines = mon.nlines
                    msg = {"s": [round(y, 1) for y in ys], "l": list(mon.lines)[-new_lines:] if new_lines > 0 else []}
                    if mon.lab:
                        msg["lk"] = mon.lab["k"]               # lab samples so far: the page's pacer follows the recording itself
                    if time.monotonic() - last_state > 1:
                        msg["state"], last_state = mon.state(), time.monotonic()
                    self.wfile.write(f"data: {json.dumps(msg)}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(0.04)
            except (BrokenPipeError, ConnectionResetError):
                pass

    return H


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--port", default="/dev/cu.usbserial-110", help="serial port of the board: USB, or Bluetooth (/dev/cu.ECG-ESP8266)")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--fs", type=float, default=250.0, help="must match SAMPLE_RATE_HZ in the .ino")
    p.add_argument("--mock", action="store_true", help="synthetic ECG instead of the board")
    p.add_argument("--mock-model", action="store_true", help="score with the synthetic-trained model (no CAP download)")
    p.add_argument("--http", type=int, default=8765, help="web page port")
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()

    mon = Monitor(args)
    for target in (mon.read_loop, mon.vitals_loop, mon.load_model, mon.id_loop):
        threading.Thread(target=target, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", args.http), handler(mon))
    srv.daemon_threads = True
    url = f"http://127.0.0.1:{args.http}"
    print(f"ECG monitor at {url}  ({'MOCK: synthetic ECG' if args.mock else args.port})   Ctrl+C to stop", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, (url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        mon.stop()
        mon.lab_stop()
        print("\nStopped.")


if __name__ == "__main__":
    main()
