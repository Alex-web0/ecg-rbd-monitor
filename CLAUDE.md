# ECG logger: rules for Claude Code

AD8232 → NodeMCU ESP8266 (A0, 250 Hz) → USB serial (and the same lines over an optional Bluetooth module on D4: classic HC-05/HC-06 as a paired serial port, or BLE HM-10 type read by the page with browser Bluetooth and posted to `/api/push`), one integer per line at 115200 baud → `host/ecg_logger.py` (50 Hz notch, live plot, CSV in `data/`). This is a research prototype, not a medical device. README.md explains how it works; the user writes their project report from it.

## Files
- `firmware/parkinson_band/parkinson_band.ino`: the only firmware. Settings are at the top. The folder name must match the .ino name.
- `host/ecg_logger.py`: live logger (pyserial, matplotlib). `--mock` needs no board.
- `host/monitor.py` + `host/monitor.html`: browser monitor GUI (`make gui`, `make gui-mock`): live sweep, vitals, guided lab tests, record → rating, history. Stdlib server + server-sent events; reuses `notch`, `hrv`, `lab`, `rbd_model.rate`.
- `host/lab.py`: lab-test protocols and analysis (Ewing heart-rate tests, stress test, heartbeat ID), results in `data/lab_results.csv`, `data/ids.json`, `data/id_trials.csv`.
- `host/hrv.py` (R peaks + HRV), `host/cap.py` (CAP Sleep streaming), `host/rbd_model.py` (ECG→RBD model, numpy only), `host/ecg_sim.py` (synthetic ECG for `--mock` and tests), `host/test_pipeline.py`.
- `Makefile`: every terminal command. `make test` must pass.
- `docs/lab_report.html` → `docs/lab_report.pdf`: the only report (cover page, then Ewing tests, nerve-damage class, heartbeat ID, cost, expected questions), real-data figures and app screenshots in `docs/img/`.
- `docs/results.json`: output of `make model`. `docs/`: also the evidence report, the evidence map (published artifact https://claude.ai/artifact/JjKELtxLmMMfxkiSVbgq6t) and the research notes.

## Rules
1. Keep it small. Don't add boilerplate files, frameworks or extra modules. Remove a feature only if the user asks.
2. Serial format `"<adc 0..1023>\n"`: if it changes, update the .ino, `poll()` in the logger, and README §2–3 together.
3. `SAMPLE_RATE_HZ` in the .ino must match `--fs` in the logger.
4. Run `make compile` after every firmware edit. Test without hardware with `make mock` and `make test`.
5. Never present results from fake or synthetic data (mock mode) as findings.
6. Never suggest mains-powered use while electrodes are on a person.
7. Model: CAP healthy controls are much younger than the RBD patients. Always report the age-only baseline, and use experiment B (age ≥ 50 sleep-clinic patients) as the primary test.
