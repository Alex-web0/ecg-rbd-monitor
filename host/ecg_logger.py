"""Live AD8232 ECG logger: read the ESP8266 serial stream, remove 50 Hz hum, plot, save CSV.

    python3 host/ecg_logger.py                          # live plot until the window is closed
    python3 host/ecg_logger.py --seconds 60 --label rest
    python3 host/ecg_logger.py --no-plot --seconds 120  # record only
    python3 host/ecg_logger.py --mock                   # no board: synthetic ECG with 50 Hz hum

CSV columns: sample, t_s (= sample / fs), iso_timestamp, adc_raw, adc_filtered
"""
import argparse
import csv
import datetime
import math
import pathlib
import sys
import time
from collections import deque

import serial

MID = 512.0  # mid-scale of the 10-bit ADC; filter and plot start here to avoid a start-up spike


def notch(fs, f0=50.0, q=15.0):
    """Second-order IIR notch at f0 (RBJ cookbook). Returns a stateful function x -> y."""
    w0 = 2 * math.pi * f0 / fs
    alpha, cos_w0 = math.sin(w0) / (2 * q), math.cos(w0)
    a0 = 1 + alpha
    b0, b1 = 1 / a0, -2 * cos_w0 / a0          # b2 == b0
    a1, a2 = -2 * cos_w0 / a0, (1 - alpha) / a0
    x1 = x2 = y1 = y2 = MID

    def step(x):
        nonlocal x1, x2, y1, y2
        y = b0 * x + b1 * x1 + b0 * x2 - a1 * y1 - a2 * y2
        x1, x2, y1, y2 = x, x1, y, y1
        return y

    return step


def live_plot(poll, buf, args, name, status):
    """Scrolling plot; calls poll() every 25 ms and closes itself when recording is done."""
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(11, 4.8))
    fig.canvas.manager.set_window_title(f"Live ECG Logger: {name}")
    (line,) = ax.plot([i / args.fs for i in range(len(buf))], list(buf), color="#00f5a0", lw=1.5)
    ax.set(title=f"AD8232 ECG ({args.window:g} s window, 50 Hz notch)", xlabel="Time (s)",
           ylabel="ADC counts", xlim=(0, args.window))
    ax.grid(True, alpha=0.25)
    text = ax.text(0.015, 0.92, "Waiting for signal...", transform=ax.transAxes, fontsize=9.5,
                   color="#a0e7e5", bbox=dict(boxstyle="round,pad=0.3", facecolor="#141821", alpha=0.85))

    def update(_):
        done = poll()
        data = list(buf)
        line.set_ydata(data)
        lo, hi = min(data), max(data)
        pad = max(80.0, hi - lo) * 0.2                      # auto-scale around the visible window
        ax.set_ylim(max(0, lo - pad), min(1024, hi + pad))
        text.set_text(f"Value: {data[-1]:6.1f} | Span: {hi - lo:5.1f} | {status()} | {name}")
        if done and not hasattr(fig, "closer"):
            ani.pause()                                     # stop the animation first, then close the
            fig.closer = fig.canvas.new_timer(interval=100) # window once this callback has returned
            fig.closer.single_shot = True
            fig.closer.add_callback(plt.close, fig)
            fig.closer.start()

    ani = FuncAnimation(fig, update, interval=25, cache_frame_data=False)
    plt.tight_layout()
    plt.show()


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--port", default="/dev/cu.usbserial-110")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--fs", type=float, default=250.0, help="must match SAMPLE_RATE_HZ in the .ino")
    p.add_argument("--window", type=float, default=4.0, help="plot window in seconds")
    p.add_argument("--seconds", type=float, default=0, help="stop after N seconds (0 = until closed)")
    p.add_argument("--label", default="", help="added to the file name, e.g. rest, stand")
    p.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent.parent / "data"))
    p.add_argument("--no-plot", action="store_true")
    p.add_argument("--mock", action="store_true", help="synthetic ECG instead of the board (no hardware needed)")
    args = p.parse_args()

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    label = "_".join(x for x in ("mock" if args.mock else "", args.label) if x)
    path = pathlib.Path(args.out) / f"ecg_{stamp}{'_' + label if label else ''}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)

    if args.mock:
        import ecg_sim                       # synthetic ECG + 50 Hz hum at fs, in real time
        ser = ecg_sim.MockSerial(args.fs)
    else:
        try:
            ser = serial.Serial(args.port, args.baud, timeout=0.05)
        except serial.SerialException as exc:
            sys.exit(f"Cannot open {args.port}: {exc}\nSerial Monitor still open? Board unplugged? Try: make ports")
    time.sleep(0.5)            # the board resets when the port opens; skip its boot output
    ser.reset_input_buffer()

    filt = notch(args.fs)
    buf = deque([MID] * int(args.fs * args.window), maxlen=int(args.fs * args.window))
    limit = args.seconds * args.fs or math.inf
    f = open(path, "w", newline="")
    out = csv.writer(f)
    out.writerow(["sample", "t_s", "iso_timestamp", "adc_raw", "adc_filtered"])
    n, t0 = 0, time.monotonic()

    def poll():
        """Read every waiting line: parse, filter, log. Returns True once `limit` samples are in."""
        nonlocal n
        while ser.in_waiting and n < limit:
            try:
                raw = min(1023, max(0, int(ser.readline())))
            except ValueError:
                continue       # partial line or boot text
            y = filt(raw)
            now = datetime.datetime.now().isoformat(timespec="milliseconds")
            out.writerow([n, f"{n / args.fs:.4f}", now, raw, f"{y:.2f}"])
            buf.append(y)
            n += 1
        f.flush()
        return n >= limit

    def status():
        return f"{n / args.fs:6.1f} s  rate {n / max(time.monotonic() - t0, 1e-9):5.1f} Hz"

    try:
        if args.no_plot:
            print("Recording... Ctrl+C to stop")
            while not poll():
                print("\r" + status(), end="", flush=True)
                time.sleep(0.2)
        else:
            live_plot(poll, buf, args, path.name, status)
    except KeyboardInterrupt:
        pass
    finally:
        f.close()
        ser.close()
        print(f"\nSaved {n} samples ({n / args.fs:.1f} s) to {path}")


if __name__ == "__main__":
    main()
