# ECG · RBD monitor

A low-cost single-lead ECG (AD8232 + ESP8266) and a browser monitor app that screens for a heart-rate pattern linked to **REM sleep behaviour disorder (RBD)**, the strongest early warning sign of Parkinson's disease. The model is trained and tested on the open CAP Sleep Database.

University of Mosul, College of Engineering, Department of Computer Engineering · Saleh Waleed and Othman Mahmood · real-time systems project, 2026.

> [!WARNING]
> **Research prototype, not a medical device.** It does not diagnose anything; only a sleep study (video-polysomnography) confirms RBD. The AD8232 is not isolated: never use it with a laptop on mains power while electrodes are on a person (see [Safety](#safety)).

![The monitor app in mock mode: a 6-second ECG sweep, the beat-to-beat (RR) chart, heart rate, RMSSD, SDNN and signal quality](docs/img/monitor.png)
<sub>The monitor app (`make gui-mock`). The trace here is synthetic, as the banner says.</sub>

## Contents
- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [Hardware](#hardware)
- [How it works](#how-it-works)
- [Monitor app](#monitor-app)
- [Lab tests](#lab-tests)
- [Results](#results)
- [Ratings: tracking possible early Parkinson's](#ratings-tracking-possible-early-parkinsons)
- [Safety](#safety)
- [Repository layout](#repository-layout)
- [Next steps](#next-steps) · [References](#references) · [License](#license)

## What it does
- **Records an ECG** at 250 Hz from three electrodes and streams it over USB, and optionally over Bluetooth.
- **Shows it live** in a browser app styled like a clinical monitor: ECG sweep, heart rate, heart-rate variability (RMSSD, SDNN), signal quality, alarms with tones and short spoken prompts, and a built-in serial monitor.
- **Runs guided lab tests** that can be checked on healthy people: two heart-rate tests of the Ewing battery (deep breathing, lying to standing), a mental-stress test, and heartbeat ID (every test also recognises who is wired up).
- **Rates a 10-minute awake recording** as LOW, WATCH or HIGH for an RBD-like heart-rate pattern, and tracks each person's ratings over time.
- **Costs about US$18** in parts sold almost anywhere (two mass-market modules), with free, MIT-licensed software. That simplicity is the point: in the places that need these tests most, the limit is the price and upkeep of equipment. [`docs/affordability_report.md`](docs/affordability_report.md) compares it with commercial options and sets it against health budgets in low-income countries, with sources.
- **Tests the idea honestly** on 43 real overnight recordings from the CAP Sleep Database, against an age-only baseline (see [Results](#results)).

## Quick start
**Build guide:** [ecg-rbd-guide.web.app](https://ecg-rbd-guide.web.app) walks through the wiring as a 3D model that assembles itself as you scroll, then offers this whole software package as one download.

Needs macOS or Linux with Python 3, `make`, and (for the board) the Arduino CLI or Arduino IDE.

```bash
git clone https://github.com/Alex-web0/ecg-rbd-monitor.git
cd ecg-rbd-monitor
make setup        # ESP8266 board support + Python packages (pyserial, numpy, matplotlib)

# no hardware needed
make gui-mock     # the monitor app with a synthetic ECG → http://127.0.0.1:8765
make test         # 20 hardware-free tests
make samples      # synthetic people through the device chain → example ratings

# with the board
make ports        # find the board's serial port
make flash        # compile and upload the firmware
make gui          # the monitor app on the board (add PORT=/dev/cu.usbserial-XXX if needed)
```

The rating model needs the CAP Sleep cache. Without it, the app falls back to a model trained on synthetic data and labels it "MOCK-trained model (meaningless)". To build the real one, run `make cap` (streams 59 recordings from PhysioNet, about 3 h, resumable), then `make model`.

All commands:

```bash
make gui                                    # monitor app in the browser (live ECG, vitals, record → rating, history)
make log                                    # live plot, Ctrl+C or close the window to stop
make log ARGS="--seconds 60 --label rest"   # timed, labelled recording
make log ARGS="--no-plot --seconds 300"     # record without the plot
make monitor                                # raw numbers (Arduino CLI serial monitor)

make gui-mock                               # the monitor app fed by a synthetic ECG
make mock                                   # live logger fed by a synthetic ECG
make test                                   # 20 hardware-free tests
make samples                                # synthetic people through the device chain → ratings
make site                                   # build the guide website in site/ (software package zip, report)
make deploy                                 # build it and publish it with Firebase Hosting
make ratings                                # table of every rating, with a trend per person
make predict CSV=data/ecg_….csv AGE=60 PERSON=me   # a recording → score + rating (add ARGS=--mock without CAP)

make model-mock                             # whole model pipeline on synthetic subjects (not results)
make cap                                    # stream 59 CAP Sleep recordings (~3 h, resumable)
make model                                  # leave-one-subject-out evaluation → docs/results.json
```

If the board is on another port, add `PORT=/dev/cu.usbserial-XXX` to any command, or `PORT=/dev/cu.ECG-ESP8266` for a classic Bluetooth module (a BLE module connects from the page's Bluetooth button). Only one program can open a port at a time, so close the Arduino IDE Serial Monitor before using the same port here. If you change `SAMPLE_RATE_HZ` in the `.ino`, pass the same rate with `ARGS="--fs …"`.

## Hardware

| Part | Notes |
|---|---|
| AD8232 ECG module | with the 3-lead cable (red RA, yellow LA, green RL) |
| Disposable gel electrodes | three per recording |
| NodeMCU V3 (ESP8266) | LoLin or similar; USB-serial chip CH340 or CP2102 |
| Micro-USB cable | data, not charge-only |
| Bluetooth module: HC-05/HC-06 (classic) or HM-10/AT-09/BT05 (BLE) | optional, for wireless streaming; BLE connects straight from the browser |
| USB power bank | optional, powers the board with no cable to the laptop |

### Wiring
The AD8232 is an instrumentation amplifier made for ECG. It measures the small voltage between the right-arm (RA) and left-arm (LA) electrodes, which is about 1 mV. It uses the third electrode (RL) to cancel common-mode noise, amplifies the result about 1,100 times, and band-pass filters it. Its output is centred at half the supply voltage.

| AD8232 | NodeMCU | Note |
|---|---|---|
| 3.3V | 3V | not 5V/VIN |
| GND | G | shared ground |
| OUTPUT | A0 | the only analog input |
| LO+ / LO− | D1 / D2 | optional leads-off detection, enable `USE_LEADS_OFF` |

Electrodes go red RA on the right wrist or chest, yellow LA on the left, and green RL on the right ankle or lower ribs. Chest placement (Lead II) gives a cleaner signal than the hands.

### Bluetooth (optional)
The ESP8266 has Wi-Fi but no Bluetooth, so a small serial Bluetooth module adds it. The board sends every line to USB and to the module at the same time. Two kinds of module work, with the same wiring and the same firmware:

| Module | Bluetooth type | How the app reads it |
|---|---|---|
| HC-05, HC-06 | Classic (SPP) | Pair it in the computer's settings; it becomes a serial port such as `/dev/cu.ECG-ESP8266`. Pick it in the source menu. |
| HM-10, AT-09, BT05 (CC41-A, MLT-BT05) | BLE (Bluetooth Low Energy) | No pairing. Press **Bluetooth** in the page's header (Chrome or Edge) and pick the module. |

Browsers can only reach BLE modules (Web Bluetooth), so an HC-05/HC-06 cannot use the Bluetooth button. Neither can a BLE module appear as a serial port on macOS.

| Module pin | NodeMCU | Note |
|---|---|---|
| VCC | VIN | 5 V from USB or a power bank; the module boards have their own regulator |
| GND | G | |
| RXD | D4 | GPIO2, the ESP8266's second serial output (transmit only) |
| TXD | — | not needed |

1. **Set the module to 115,200 baud once.** A new module runs at 9,600 baud, too slow for 250 lines/s. At every start the firmware sends the setup commands (name `ECG-ESP8266`, 115,200 baud) for all four kinds, in an order where each kind ends at 115,200 (the command sets clash, see `setupBluetooth()` in the .ino). HC-06 and HM-10 take them by themselves. For an HC-05, hold its button while powering the board on (its LED then blinks slowly), wait 3 s, and power-cycle. For an AT-09/BT05 clone, power-cycle the board once after the first start.
2. **Connect.**
   - Classic: pair it (PIN `1234` or `0000`), then pick it in the source menu or run `make gui PORT=/dev/cu.ECG-ESP8266`.
   - BLE: run `make gui`, open the page in Chrome or Edge, press **Bluetooth**, choose `ECG-ESP8266` (or the module's own name, e.g. `HMSoft`, `BT05`). The page reads the module's serial characteristic (FFE0/FFE1, or Nordic UART) and passes the lines to the app, whose source becomes *Bluetooth LE*. If the link drops, the page reconnects for about a minute; the NO DEVICE alarm shows meanwhile. Reloading the page drops the link: press Bluetooth again.
3. Everything else works as over USB.

With Bluetooth, the board can run from a USB power bank with no cable to the laptop, which isolates the person from the laptop completely. You can also read Bluetooth in the app while the Arduino Serial Monitor or Serial Plotter reads the USB cable, because each link can only be opened by one program. Some recent macOS versions handle classic Bluetooth serial modules poorly; a BLE module avoids that. The Bluetooth paths have not yet been tested with a module (the browser path was tested with synthetic lines only).

## How it works

```mermaid
flowchart LR
  E[3 electrodes<br>RA · LA · RL] --> A[AD8232<br>amplify ≈1100×<br>band-pass ≈0.5–40 Hz]
  A -->|analog 0–3.3 V| M[ESP8266 A0<br>10-bit ADC<br>250 Hz]
  M -->|USB serial<br>&quot;512\n&quot; per sample| H[monitor.py / ecg_logger.py<br>parse → 50 Hz notch]
  M -.->|optional HC-05/HC-06<br>Bluetooth, same lines| H
  H --> C[data/*.csv]
  H --> V[vitals<br>HR · RMSSD · SDNN]
  H --> G[browser app<br>sweep · alarms · history]
  C --> R[hrv.py + rbd_model.py<br>score → LOW / WATCH / HIGH]
```

![A real recording from the prototype: a clean stretch with every R peak detected, a clipped stretch, and 390 s of beat-to-beat intervals](docs/img/recording.png)
<sub>A real recording from the prototype (23 Nov 2026). (a) Clean stretch with P, QRS and T waves; every R peak is detected (▼). (b) The main failure: the signal stuck at the ADC limit from a loose lead or mains interference. (c) Beat-to-beat intervals over the clean 390 s: HR 80 bpm, RMSSD 44 ms, SDNN 66 ms.</sub>

### 1. Firmware (`firmware/parkinson_band/parkinson_band.ino`)
- Wi-Fi is switched off at boot, because the ESP8266's ADC is noisier while the radio is on.
- `loop()` samples A0 every 4000 µs (250 Hz). It schedules the next sample from the previous scheduled time, not from "now", so timing errors don't accumulate.
- Each sample is printed as text (`512\n`) at 115,200 baud. One line is about 5 bytes, so 250 Hz needs about 1.3 kB/s of the roughly 11.5 kB/s link, leaving about 8× headroom.
- The ADC is 10-bit: 0–1023 over about 0–3.2 V at the pin, or about 3.1 mV per step. A value of 0 means leads off, when that option is enabled.
- With `USE_BLUETOOTH` (on by default) the same line also goes out on D4 to an HC-05/HC-06 module. At start-up the board first sends the module's setup commands, which the host skips like boot text.

### 2. Host (`host/ecg_logger.py`, shared by the app)
1. **Parse.** It reads every waiting line, converts it to an integer, clamps it to 0–1023, and skips boot text or partial lines.
2. **Filter.** A second-order IIR notch at $f_0 = 50$ Hz removes mains hum.

   $$H(z)=\frac{1-2\cos\omega_0\,z^{-1}+z^{-2}}{(1+\alpha)-2\cos\omega_0\,z^{-1}+(1-\alpha)\,z^{-2}},\qquad \omega_0=\frac{2\pi f_0}{f_s},\quad \alpha=\frac{\sin\omega_0}{2Q}$$

   With $f_s = 250$ Hz and $Q = 15$, the notch is about 3.3 Hz wide, so the ECG content in 0.5–40 Hz is untouched. In a test, a pure 50 Hz input of 571 counts peak-to-peak came out at 1.1 counts.
3. **Log.** Each row is `sample, t_s, iso_timestamp, adc_raw, adc_filtered`.
   - `t_s = sample / 250` is the exact sample time.
   - `iso_timestamp` is when the laptop received the line. USB delivers lines in bursts, so it is not used for timing.
4. **Plot** (`make log`). Every 25 ms it redraws the last 4 s, auto-scales the y-axis, and shows the current value, the signal span and the measured sample rate.

The file name is `data/ecg_YYYYMMDD_HHMMSS[_label].csv`. Recordings stay on your computer: `data/` is not part of this repository.

### 3. Heart-rate variability (`host/hrv.py`)
R peaks are found with parabolic (sub-sample) interpolation; tests show it recovers RMSSD within 6 % down to 5 ms. Implausible intervals are rejected before computing HR, RMSSD, SDNN, and LF and HF power. The device and the CAP model use exactly the same code.

## Monitor app
`host/monitor.py` (standard library, numpy and pyserial) serves `host/monitor.html` at http://127.0.0.1:8765. It runs the same chain as the logger and the model.

- **Waveform.** A 6-s sweep on an ECG grid, redrawn every frame: older trace fades and a dot marks the newest sample. For display only, a 0.5–40 Hz band-pass keeps the trace centred and smooth; the CSV and the vitals use the notch-filtered signal. Below it is the RR tachogram for the last 60 s, with rejected beats in red.
- **Vitals, once a second.** HR is the median of the last 8 beats. RMSSD and SDNN come from the last 60 s.
- **Signal quality.** GOOD, NOISY (more than 5 % of beats rejected), or LEADS OFF / CLIPPING (samples stuck at 0 or 1023), plus the measured sample rate.
- **Screening recording.** Enter a name, age and duration (10 min recommended), then press Start. The app writes `data/ecg_…_<person>.csv` and rates it with the CAP-trained awake + age model, exactly like `make predict`. The rating goes to `data/ratings.csv`.
- **History.** Each person's scores over time on the LOW/WATCH/HIGH bands, the trend, and an alert for HIGH twice in a row.
- **Alarms and sound.** Three switches in the header, all off by default: *Beep* (one beep per heartbeat), *Tones* and *Voice*. Alarms show in a coloured bar and sound with tone patterns by priority (5 pulses for NO DEVICE, 3 for LEADS OFF and heart rate outside 40–120 bpm, 2 for a noisy signal), then a short spoken message such as "Leads off."; they repeat until fixed or until *Silence 2 min* is pressed. The app also says a few words when the device connects, when a recording starts, at halfway and one minute left, when it finishes, and the rating ("Rating low."). Speech uses only the computer's built-in voices. Browsers allow sound only after the page has been clicked once.
- **Tabs.** *Lab tests* (below) and *RBD screening* (the recording, rating and history above). The waveform, vitals and serial monitor stay on screen in both.
- **Source menu.** Any USB or Bluetooth serial port that is present, or Mock. Switching is blocked during a recording. If the chosen port disappears (cable unplugged, module unpaired), the app switches to another ECG port it finds: a USB serial adapter first, then a Bluetooth module named `ECG-…` or `HC-05/06`.
- **Split screen during a test.** On a desktop-width window (1100 px or more) a running lab test puts the live ECG, RR chart and vitals on the left and the guided test on the right; the tabs, results and serial monitor come back when the test ends.
- **Serial monitor.** A panel at the bottom (press *Show*) lists the raw lines as received, with timestamps, like the Arduino Serial Monitor. Lines that are not numbers (boot text, Bluetooth setup) are shown in amber.
- **Mock mode** shows a permanent "synthetic signal" banner. If the board is missing or Bluetooth is out of range, the app shows NO DEVICE and retries every 2 s.

![A finished rating (LOW, 0.08) and the rating history of a synthetic person whose score rises from LOW to WATCH to HIGH](docs/img/rating.png)
<sub>A rating in the app, mock mode. Left: a 10-minute recording rated LOW (0.08). Right: the history of the synthetic person T1, whose heart-rate pattern was moved from the clinic pattern to the RBD pattern over three months. All inputs are synthetic: this shows how tracking works, not a finding.</sub>

## Lab tests
The *Lab tests* tab runs short, guided tests whose expected result is known, so they can be checked on healthy classmates. They also check the device indirectly: a normal deep-breathing result needs accurate beat timing. The protocols and analysis are in `host/lab.py`; every test is a fixed list of timed phases, and the on-screen prompts follow the number of samples actually recorded, so the phases in the analysis match what the person was told to do.

**Before any test** the bench shows a checklist, and each *Run* button stays disabled until its own needs are met: device connected, a person's name, and an age of 5–110. Signal quality (good, noisy, leads off) is shown as a warning but does not block; a recording that is too noisy is caught afterwards by the quality rule and not graded. The server checks the same rules again. The next core test not yet done for that person is highlighted, so every subject goes through the same set: deep breathing → lying to standing → stress. (The Ewing battery's third heart-rate test, Valsalva, needs a pressure gauge and is not included.)

| Test | Duration | What the person does | Result | Grade |
|---|---|---|---|---|
| Deep breathing (Ewing) | 1:40 | 30 s settle, then 6 breaths following an on-screen circle: 5 s in, 5 s out | Mean over the 6 breaths of (max − min heart rate); also the E:I ratio | ≥ 15 bpm normal, 11–14 borderline, ≤ 10 abnormal |
| Lying to standing (Ewing) | 2:00 | 60 s lying still, a "get ready" countdown, then stand up and stay still for 60 s | 30:15 ratio: longest RR around beat 30 (beats 20–40) ÷ shortest RR around beat 15 (beats 5–25) after standing | ≥ 1.04 normal, 1.01–1.03 borderline, ≤ 1.00 abnormal |
| Stress test | 6:00 | 2 min rest, 2 min of timed sums on screen (type the answer, Enter; the time per sum shrinks after right answers), 2 min recovery | Heart rate during the sums minus at rest (last 90 s of rest vs the sums without their first 15 s); RMSSD change; recovery; sums correct | ≥ 5 bpm RESPONSE, 2–5 WEAK, ≤ 2 NONE (project rule) |

**Heartbeat ID runs on every test**; there is no separate ID step. After a test passes the quality rule, its beats are compared with everyone enrolled: the beat shape is the 1–40 Hz ECG from 0.25 s before to 0.45 s after each R peak, and the match is the median correlation of the beats with each person's average shape. The best match is named if it reaches 0.90, otherwise the answer is "unknown". The answer is logged as correct if it names the person on the bench, or, for someone not yet enrolled, if it says "unknown" (no false match). A person not yet enrolled is then enrolled from that test (needs 30 beats that agree with the median beat). The 0.90 threshold comes from the first real person: they matched their own template at 0.90 or more in 33 of 34 windows of 20 s (median 0.97), while a clearly different heartbeat scored 0.73. Beats that look alike can still be confused, so check it on more people. After each graded test that still matches (≥ 0.85), the person's template is updated (30 % weight), so it follows slow changes in electrode position and heart rate. Deleting someone in the *Heartbeat ID* view makes their next test enroll them again.

**Live ID.** While no test is running, the app also identifies whoever is wired up from the last 20 s of signal, every 5 s, and changes its answer only after two checks in a row agree. The name field stays editable and follows the heartbeat loosely: if it is empty (or was filled by the heartbeat), the name and last age are filled in and a tag shows "identified" with the match. While the field is linked this way, editing the name **renames that person everywhere** (heartbeat template, lab results, ID trials, RBD ratings) instead of creating a new person; a name that already belongs to someone else is refused. The × on the tag unlinks the field when the match is wrong. If a different, unenrolled heartbeat appears, a linked field is cleared and the tag says "new heartbeat". If someone typed another name, the tag only offers the match ("use"). Recording file names keep the old name. **Clear · detect again** (above the name field) takes the person off the bench without deleting anything: the name, age and person view are emptied, the server's live ID restarts (`/api/lab/redetect`), and the tag shows "detecting heartbeat…" until the next two checks agree; type another name to switch person instead. The **ID** button on the tag, and **View** next to each enrolled person in the *Heartbeat ID* view, open a dialog (`/api/lab/idinfo`) with the person's template beat (P, QRS, T labelled), the median of the live beats over it, the live match on a 0.5–1.0 gauge with the 0.90 threshold, the template size and consistency, their match range over past tests, and the closest other enrolled person; it refreshes every 2 s.

**Quality rule.** A test is not graded if fewer than 12 beats are found or more than 10 % are rejected (a beat is kept within 30 % of its local median, looser than the 20 % used for resting HRV, because these tests change heart rate quickly on purpose).

**Results.** During a test the stage shows the instruction, a countdown, the breathing pacer or the sums, and a timeline of the phases; *Abort* deletes the partial recording. Afterwards the result card shows the grade, the value on the normal/borderline/abnormal scale, the heart rate across the phases, and a plain-language explanation (`lab.explain`): one sentence in short; *What happened* (two or three key numbers, e.g. "74 bpm at rest to 77 bpm during the sums"); *Why the body does this* (the nerve or reflex behind it); *What it means medically* (what a normal or low result indicates, e.g. a small breathing swing is the earliest sign of cardiac autonomic neuropathy, and one low result is not a diagnosis); *Could it be the test?* (non-medical causes for this result, such as shallow breathing, a task that was too hard, or beta-blockers); and the heartbeat ID result. Last come two coloured **nerve-damage scales**: this test's value on its own (normal nerves / possible early damage / likely nerve damage), and the person's **Ewing class** from their latest heart-rate tests (Ewing et al. 1985: *normal*; *early damage* = one test abnormal or two borderline; *definite damage* = two or more abnormal; *severe* = definite plus a blood-pressure drop on standing, which needs a cuff and is shown as not measurable). Clicking any row in the *Person* view opens the same card for an earlier result, with its heart-rate curve rebuilt from the saved recording (`/api/lab/series`). The results panel has three views: *Person* (all tests for the person on the bench), *All subjects* (latest result per person and test, with a count of normal results from real device recordings only), and *Heartbeat ID* (enrolled people, accuracy over scored device trials, every identification).

**Files.** Each test's ECG is `data/lab_<test>_<time>_<person>.csv` (same columns as the other recordings); graded results go to `data/lab_results.csv`, heartbeat templates to `data/ids.json`, identifications to `data/id_trials.csv`. Mock runs are marked `mock` and are left out of every count.

**What they can and cannot show.** These are two of the three heart-rate (parasympathetic) tests of the Ewing battery, without Valsalva; the two blood-pressure tests need a cuff and are not done, so nothing can be said about blood-pressure control. The Ewing limits are published adult values (Ewing et al. 1985) and fall with age. Caffeine, nicotine, recent exercise and nerves change the results. The stress and heartbeat-ID thresholds are this project's pre-set rules; heartbeat-ID accuracy depends on placing the electrodes the same way each time. `make test` checks every analysis on synthetic people with a known response (it recovers the set breathing swing, 30:15 ratio, Valsalva ratio and stress rise, refuses a noisy recording, recognises three different beat shapes, calls a stranger unknown, and enrolls a new person on their first test without mistaking them for someone already enrolled); those checks test the code and are not findings.

How to test systematically:
1. For each subject: enter name and age, tick the battery box, and run the highlighted tests in order. Note caffeine, smoking and exercise in the last 2 h.
2. Repeat a test once if it says "not graded"; never pick the better of two graded runs.
3. Heartbeat ID needs nothing extra: each graded test is an identification. Its accuracy is only meaningful across sessions, so run some tests on another day with the electrodes re-attached, then report the accuracy and the number of "unknown" answers from the *Heartbeat ID* view.
4. Report the *All subjects* table (device rows only), for example "deep breathing normal in 11 of 12".

## Results
The numbers come from [`docs/results.json`](docs/results.json) (`make model`). The project report is [`docs/lab_report.pdf`](docs/lab_report.pdf).

**The trap: age.** CAP's healthy controls are 23–42 years old and its RBD patients 58–82. In that comparison (experiment A), age alone separates the groups perfectly (AUC 1.0), so it says nothing about the heart. The primary test is therefore **experiment B: 22 RBD patients vs 21 sleep-clinic patients aged 50+**, and every model must beat an age-only model.

**Method.** Each ECG is brought down to about 100 Hz (CAP recordings use different rates), HRV is measured separately in each sleep stage, and models are evaluated leave-one-subject-out, with a bootstrap 95 % confidence interval and a permutation p-value.

| Experiment B model | AUC (95 % CI) | Gain over age only (95 % CI) |
|---|---|---|
| Age only (baseline) | 0.76 (0.60–0.91) | — |
| Awake ECG + age | 0.87 (0.75–0.96) | +0.11 (−0.004 to +0.23): borderline |
| Night ECG + age | 0.92 (0.83–0.99) | +0.16 (+0.03 to +0.31) |

<p align="center"><img src="docs/img/roc.png" width="420" alt="ROC curves for experiment B: age only AUC 0.76, awake ECG plus age 0.87, night ECG plus age 0.92"></p>

What this means:
- Heart-rate variability measured **over a night of sleep** adds real information beyond age.
- The **awake** model, which is what a 10-minute recording with this device can use, is only borderline better than age alone.
- 43 people is a small sample, and the device itself has not yet been compared with a reference ECG. These are results on CAP recordings, not on this device.

## Ratings: tracking possible early Parkinson's
Parkinson's disease often starts years before the tremor, and RBD (acting out dreams) is its strongest early sign. RBD also shows in heart-rate variability. The project turns one awake ECG recording into a rating for that heart-rate pattern:

1. **Record** 10 minutes lying down, awake and still, with the laptop on battery (in the app, or `make log ARGS="--seconds 600"`).
2. **Measure** the beats, then HR, RMSSD, SDNN, LF and HF power (`hrv.py`, the same code used on CAP).
3. **Score** with the awake + age model trained on CAP: RBD patients vs sleep-clinic patients aged 50+. The output is an RBD-like score from 0 to 1.
4. **Rate** the score as LOW, WATCH or HIGH. Every rating is added to `data/ratings.csv` under the person's name.
5. **Track** by recording the same person again, for example monthly. `make ratings` and the app's history show the trend and flag two HIGH ratings in a row.
6. **Act.** A rating that stays HIGH is a reason to ask about dream enactment and see a doctor. Only a sleep study (video-polysomnography) confirms RBD. The device never diagnoses anything.

**What each rating means.** The cut-offs were checked on real CAP patients (experiment B, leave-one-out):

| Rating | Score | CAP patients in this band who had RBD | What to do |
|---|---|---|---|
| LOW | < 0.30 | 2 of 14 | nothing |
| WATCH | 0.30–0.70 | 7 of 14 | record again on another day |
| HIGH | ≥ 0.70 | 13 of 15 | if it stays HIGH: ask about dream enactment, see a doctor |

![Leave-one-out scores of the 43 experiment-B subjects on the LOW, WATCH and HIGH bands](docs/img/scores.png)

About half of the CAP patients had RBD, while in the general population about 1 % do. So HIGH means "looks like the RBD patients", not "87 % chance of disease". The cut-offs were counted on the same 43 people, so these counts are optimistic.

**Example ratings (`make samples`, synthetic ECG only, not findings).** Each synthetic person gets the real CAP median HRV of one group, goes through the full device chain (ADC counts + 50 Hz hum → notch → beats → HRV), and is scored by the CAP-trained model:

| Person | Month | Age | HRV like | Measured HR / RMSSD | Score | Rating | Shows |
|---|---|---|---|---|---|---|---|
| S1 | 2026-11 | 31 | healthy | 69 bpm / 44 ms | 0.01 | LOW | young adult (age outside the training range) |
| S2 | 2026-11 | 59 | sleep clinic | 76 bpm / 18 ms | 0.11 | LOW | typical sleep-clinic patient |
| S3 | 2026-11 | 72 | RBD | 67 bpm / 15 ms | 0.74 | HIGH | typical RBD patient |
| S4 | 2026-11 | 72 | sleep clinic | 76 bpm / 17 ms | 0.16 | LOW | same as S2 but 13 years older: age alone moves it little |
| S5 | 2026-11 | 59 | RBD | 67 bpm / 15 ms | 0.67 | WATCH | same age as S2 with RBD-like HRV: HRV moves it a lot |
| T1 | 2026-09 | 66 | sleep clinic | 76 bpm / 17 ms | 0.14 | LOW | one person tracked over 3 months… |
| T1 | 2026-10 | 66 | halfway | 71 bpm / 16 ms | 0.38 | WATCH | |
| T1 | 2026-11 | 66 | RBD | 67 bpm / 16 ms | 0.71 | HIGH | …trend: rising (+0.57) |

What the samples show: the chain measures the HRV it was given (the set and measured values match), and the score responds to the heart-rate pattern far more than to age. They say nothing about real people. Tracking over months is also untested, because no repeat recordings exist yet, and HRV changes from day to day.

## Safety
- **Run the laptop on battery, with the charger unplugged, whenever electrodes are on a person.** The AD8232 is not isolated. This is for safety, and it also removes most of the 50 Hz hum. Over Bluetooth, power the board from a USB power bank.
- Readings stuck at 1023 or 0, or a 50 Hz wave filling the whole range, mean a lead is loose or floating, RA and RL are too close together, or the charger is plugged in.
- A good recording shows sharp R peaks about every 0.8 s, sitting around 500 counts.

## Repository layout
| Path | Role |
|---|---|
| `firmware/parkinson_band/parkinson_band.ino` | Samples A0 at 250 Hz and prints one number per line, to USB and to an optional Bluetooth module |
| `host/monitor.py` + `host/monitor.html` | Monitor app in the browser: live ECG sweep, vitals, alarms and voice prompts, source menu, serial monitor, recording → rating, history |
| `host/lab.py` | Lab-test protocols and their analysis: Ewing heart-rate tests, stress test, heartbeat ID; result files |
| `host/ecg_logger.py` | Reads the serial stream (or `--mock`), applies a 50 Hz notch, plots live, writes CSV |
| `host/hrv.py` | R-peak detection with sub-sample interpolation, HRV features; shared by the device and the model |
| `host/cap.py` | Streams CAP Sleep recordings from PhysioNet and caches beats, sleep stages and chin EMG |
| `host/rbd_model.py` | ECG model for RBD: fetch, train (or `--mock`), score device recordings, ratings |
| `host/ecg_sim.py` | Synthetic ECG for mock mode and tests (never used as results) |
| `host/test_pipeline.py` | 20 hardware-free tests |
| `Makefile` | Every terminal command |
| `data/` | Your recordings, ratings and the CAP cache (created locally, not in the repository) |
| `docs/lab_report.html` → `docs/lab_report.pdf` | The project report (the only one), laid out as a project thesis: abstract, contents, Introduction, Theoretical Background, System Design and Methodology, Results, Discussion, Conclusion and Future Work, References, Appendix A; real-data figures, app screenshots and openly licensed figures in `docs/img/` |
| `site/index.html` | The build guide website: scroll-driven 3D assembly (Three.js), ending with the software package download. `make site` adds the zip, its SHA-256 and the report; `make deploy` publishes it (`firebase.json`, `.firebaserc`) |
| `docs/results.json` | Output of `make model` |
| `docs/affordability_report.md` | Cost of the device against commercial ECG and Ewing systems, and the need in low-resource settings, with sources |
| `docs/evidence_report.md`, `docs/evidence_map.html` | Literature review of what an ECG can show about early Parkinson's, and a visual map of its 68 sources |
| `docs/research_notes/` | The cited notes behind the report |
| `docs/img/` | Images used in this README |

## Next steps
1. Add a sample counter to each serial line so the logger can detect dropped samples.
2. Compare the device against a reference recorded at the same time (Polar H10), using Bland–Altman analysis.
3. Build the chin-EMG REM-atonia feature and add the ECG + EMG model. Chin EMG is already cached by `make cap`; `emg_features()` in `rbd_model.py` is where it plugs in.
4. Test the Bluetooth paths with a module: HC-05/HC-06 over a paired port, HM-10-type BLE from the browser.
5. Add the two blood-pressure Ewing tests with an automatic arm cuff (readings typed into the app).

## References
- Terzano MG, et al. Atlas, rules, and recording techniques for the scoring of cyclic alternating pattern (CAP) in human sleep. *Sleep Medicine* 2001; 2(6): 537–553.
- Goldberger AL, et al. PhysioBank, PhysioToolkit, and PhysioNet. *Circulation* 2000; 101(23): e215–e220. CAP Sleep Database: https://physionet.org/content/capslpdb/
- References are in [`docs/lab_report.pdf`](docs/lab_report.pdf) and [`docs/evidence_report.md`](docs/evidence_report.md).

## License
[MIT](LICENSE) © 2026 Saleh Waleed and Othman Mahmood. The CAP Sleep Database is not included; `make cap` downloads it from PhysioNet under its own license.
