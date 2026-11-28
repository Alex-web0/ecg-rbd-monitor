"""ECG monitor GUI: live sweep trace, heart rate and HRV, a timed recording → RBD-like rating, and the history.

    python3 host/monitor.py                 # the board on --port; opens http://127.0.0.1:8765 in the browser
    python3 host/monitor.py --port /dev/cu.ECG-ESP8266   # the board over Bluetooth (HC-05/HC-06 module)
    python3 host/monitor.py --mock          # synthetic ECG, no board (never a finding)

The source (USB port, Bluetooth port or mock) can also be switched in the page. The page's serial monitor shows the raw lines.

Same chain as ecg_logger.py (parse → 50 Hz notch → CSV in data/) and rbd_model.py (HRV → awake + age model →
data/ratings.csv), shown in a browser page (monitor.html). Standard library only, plus numpy and pyserial.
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
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

import hrv
import rbd_model
from ecg_logger import notch

HERE = pathlib.Path(__file__).resolve().parent
ROOT = rbd_model.ROOT
KEEP_S = 60          # seconds of signal kept for vitals and the RR tachogram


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

    # ---------- device ----------
    def open(self):
        if self.mock:
            import ecg_sim
            return ecg_sim.MockSerial(self.fs, seconds=900)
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
                for _ in range(20):
                    if self.switch:
                        break
                    time.sleep(0.1)
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass

    def use(self, source):
        """Switch to another serial port, or to "mock". Not while recording."""
        with self.lock:
            if self.rec:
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
    def start(self, person, age, minutes):
        with self.lock:
            if self.rec:
                return "already recording"
            safe = re.sub(r"[^A-Za-z0-9_-]", "", person) or "anon"
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            path = ROOT / "data" / f"ecg_{stamp}_{'mock_' if self.mock else ''}{safe}.csv"
            fh = open(path, "w", newline="")
            out = csv.writer(fh)
            out.writerow(["sample", "t_s", "iso_timestamp", "adc_raw", "adc_filtered"])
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
                "result": self.result}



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
            if self.path == "/api/ports":
                return self.send({"ports": ports(), "current": "mock" if mon.mock else mon.port})
            if self.path == "/stream":
                return self.stream()
            self.send({"error": "not found"}, code=404)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
            if self.path == "/api/record":
                try:
                    age, minutes = float(body["age"]), float(body.get("minutes", 10))
                except (KeyError, ValueError):
                    return self.send({"error": "enter the person's age"}, code=400)
                err = mon.start(str(body.get("person", "")).strip()[:40] or "anon", age, minutes)
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
            if self.path == "/api/source":
                err = mon.use(str(body.get("port", "")).strip() or "mock")
                return self.send({"error": err} if err else {"ok": True}, code=409 if err else 200)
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
    for target in (mon.read_loop, mon.vitals_loop, mon.load_model):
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
        print("\nStopped.")


if __name__ == "__main__":
    main()
