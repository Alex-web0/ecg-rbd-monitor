# Measurement validity and recording protocol for HRV/ECG features from a low-cost single-lead ECG (AD8232 + ESP8266 at 250 Hz, 50 Hz mains region)

Scope note: these notes cover acquisition, R-peak timing, artifact handling, recording protocol, device validation and safety. They do not cover the Parkinson's-specific HRV literature (other researchers cover that). Sourcing level is marked: items marked **[fetched]** were confirmed against the fetched page or the search snippet in this session. Items marked **[canonical]** are standard, widely cited facts given with their DOI, but the full text was not re-read in this session (PMC pages blocked automated fetch with a CAPTCHA). The report writer should spot-check [canonical] numbers before printing them as quotes.

---

## 1. Sampling rate, R-peak timing precision and ADC resolution

### Takeaway
At 250 Hz, each R-peak time is quantized to 4 ms. That is enough for time-domain HRV and acceptable for frequency-domain HRV in healthy resting adults, particularly if the R-peak time is refined by parabolic (or similar) interpolation. The error grows in relative terms when RMSSD is very low (< ~10 ms), as in older adults and in autonomic failure such as PD. So interpolation should be treated as mandatory, not optional. The 10-bit ADC is a smaller problem for timing than the sampling rate is, as long as the QRS spans a good fraction of the ADC range.

### Cited Findings
- The Task Force of ESC/NASPE (1996) states that the optimal ECG sampling rate for HRV is 250–500 Hz "or perhaps even higher". A lower rate (≥ 100 Hz) may behave satisfactorily if an interpolation algorithm (e.g. parabolic) refines the R-wave fiducial point. It defines short-term recordings as 5 min, with frequency bands VLF ≤ 0.04 Hz, LF 0.04–0.15 Hz and HF 0.15–0.40 Hz. **[canonical]** Task Force, *Circulation* 1996;93(5):1043–1065, [doi:10.1161/01.CIR.93.5.1043](https://doi.org/10.1161/01.CIR.93.5.1043)
- Laborde, Mosley & Thayer (2017) summarise the Task Force minimum as 200 Hz and "more conservative guidance" as 500–1000 Hz. They advise at least 125 Hz, or 500 Hz as a conservative lower bound if low-amplitude RSA is expected. **[fetched]** [Laborde et al., Front Psychol 2017;8:213, doi:10.3389/fpsyg.2017.00213](https://www.frontiersin.org/articles/10.3389/fpsyg.2017.00213/full)
  - Note the discrepancy: Laborde paraphrases the Task Force minimum as 200 Hz, while the Task Force text is usually quoted as "250–500 Hz optimal". Both point the same way: 250 Hz is at the lower end of the acceptable range.
- Kwon et al. (2018) down-sampled 1000 Hz ECG and found excellent concordance at 500 Hz and 250 Hz. 100 Hz was acceptable for time-domain and Poincaré measures but not for frequency-domain measures. 50 Hz was unacceptable, with RMSSD and HF power "tend[ing] to have high values and random errors". Their down-sampling used linear interpolation of the waveform, not R-peak interpolation. **[fetched – search snippet]** [Kwon O. et al., Healthc Inform Res 2018;24(3):198–206 (PMC6085204)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6085204); [e-hir.org](https://e-hir.org/journal/view.php?number=936)
- Ellis et al. (2015, *Physiological Measurement*): with R-peak interpolation applied before HRV calculation, false-positive rates for all HRV measures stayed near the nominal 0.05 even when the sampling frequency was well below 100 Hz. Without interpolation, measures held their nominal rate only down to about 125 Hz. **[fetched – search snippet]** [Ellis RJ, Zhu B, Koenig J, Thayer JF, Wang Y, Physiol Meas 2015;36(9):1827 (author PDF)](https://smcnus.comp.nus.edu.sg/archive/pdf/2014-2016/2015_HRV.pdf)
- A 2018 review argued that 1 kHz is optimal for time-domain HRV without interpolation. **[fetched – search snippet, review not identified by name]** (see same search; treat as a minority view)
- Quigley et al. (2024), the SPR Committee Report on HR and HRV (Part 1), calls for "elevated technical rigor" in signal acquisition and for reporting of beat-rejection criteria, interpolation methods and the percentage of excluded data. **[fetched – abstract/secondary summary]** [Quigley KS et al., Psychophysiology 2024;61(9):e14604, doi:10.1111/psyp.14604](https://pmc.ncbi.nlm.nih.gov/articles/PMC11539922/); [BioSource summary](https://www.biosourcesoftware.com/post/the-quigley-report-revised-hr-and-hrv-measurement-standards)

### Inferences (computed, not sourced)
- **Quantization error at 250 Hz.** T = 4 ms. With uniform rounding, the per-peak timing error SD is T/√12 ≈ 1.15 ms. An RR interval is the difference of two peaks, so its error SD is ≈ 1.63 ms. A successive difference ΔRR = R(i+1) − 2R(i) + R(i−1) has error variance 6σ², giving SD ≈ 2.83 ms.
  - Because the errors are independent, RMSSD_obs² ≈ RMSSD_true² + 8 ms². For RMSSD = 40 ms the bias is +0.1 ms (negligible). For 20 ms it is +0.2 ms. For **10 ms** (common in older adults and in autonomic failure) it is about +0.4 ms (+4 %). For 5 ms it is about +0.8 ms (+15 %).
  - This upward bias pushes PD and control groups toward each other at the low end. It also inflates HF power and pNN50 near the 50 ms threshold.
  - Parabolic interpolation over the three samples around the peak usually reduces timing error to well under 1 ms when SNR is good.
- **ADC resolution.** The ESP8266 has 10 bits (1024 codes). On NodeMCU or Wemos boards, the on-board divider maps roughly 0–3.2 V to 0–1 V at the pin, so the LSB is ≈ 3.1 mV at the board pin. The AD8232 output with total gain ≈ 1100 (SparkFun breakout) gives an R wave of about 1 V from a 1 mV ECG, which is ~300 LSB.
  - Resolution is therefore adequate for R-peak detection. With hand electrodes, however, the R amplitude may be only 0.3–0.5 mV, giving ~100–150 LSB, and P and T morphology will be coarse.
  - Amplitude-based features (T-wave, QRS morphology) are much less trustworthy than timing features.
- **Practical recommendations.** If possible, sample at 500 Hz, which the ESP8266 can do if Wi-Fi is off. Always refine R peaks by parabolic interpolation or by upsampling the QRS neighbourhood. Report fs and the refinement method. Compute HRV on RR series resampled at 4 Hz (cubic spline) for spectral analysis.

### Gaps
- The full text of Kwon 2018 (exact ICC and Bland–Altman values per rate) could not be retrieved because PMC blocks automated fetches.
- No study was found that quantifies HRV error specifically at 250 Hz *combined with* a 10-bit ADC and a low-SNR hand-lead signal.

---

## 2. AD8232 characteristics and evidence of validity

### Takeaway
The AD8232 is a single-lead "heart rate monitor front end". Its noise and CMRR are adequate for R-peak timing, but it is designed as a fitness/monitor-grade part. Its filter corners are set by external components on each breakout board, so the student must check the actual board's corners. **No peer-reviewed Bland–Altman validation of an AD8232-based device for HRV against a clinical reference was found.** The student's own validation (Section 7) is therefore the only evidence of validity they can claim.

### Cited Findings
- Datasheet figures differ by revision. One revision gives input-referred noise of ~14 µV p-p (0.5–40 Hz) and CMRR of 100 dB. An older revision gives 20 µV p-p (0.5–40 Hz) and CMRR of 80 dB (DC–60 Hz). The current revision is Rev. D. **[fetched – search snippet of datasheet mirrors]** [AD8232 datasheet (ADI mirror)](https://www-cce.cldnet.analog.com/media/en/technical-documentation/data-sheets/ad8232.pdf); [alldatasheet mirror](https://www.alldatasheet.com/html-pdf/527943/AD/AD8232ACPZ-R7/714/20/AD8232ACPZ-R7.html); [ADI product page](https://www.analog.com/en/products/ad8232.html)
- Architecture: an instrumentation amplifier with a two-pole high-pass filter, plus an uncommitted op-amp that can build a three-pole low-pass filter. The user sets all cutoffs with external components. One application circuit for **hand-held measurement** uses a 7 Hz two-pole high-pass and a 24 Hz two-pole low-pass, which heavily distorts the waveform and is intended for heart rate only. The cardiac-monitor example uses roughly 0.5 Hz / 40 Hz. The part also includes fast restore, AC/DC leads-off detection and a right-leg-drive amplifier. **[fetched – search snippet]** (same datasheet sources)
- Hobbyist evaluation of an AD8232 board showed a flattened P wave and distortion during fast movement. The author used it for heart rate only, not for diagnosis. **[fetched]** [element14 "Vital Care 04 – ECG AD8232 single lead", 2021](https://community.element14.com/challenges-projects/design-challenges/design-for-a-cause-2021/b/blog/posts/vital-care---04-ecg-ad8232-single-lead)
- An AD8232 arrhythmia-detection paper reports "96% for QRS interval and 90% for RR interval" matching against hospital equipment. No methods or statistics were visible, so this is low-rigor. **[fetched – snippet]** [ResearchGate: Arrhythmia Detection using AD8232](https://www.researchgate.net/publication/395336619_Arrhythmia_Detection_using_AD8232_ECG_Sensor)
- A rigorous single-channel validation template from a different device: the Movesense Medical chest belt was compared against a 12-channel ECG for RR detection and HRV during rest and incremental exercise. **[fetched]** [Rogers B. et al., Sensors 2022 (PMC8914935)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8914935/)

### Inferences
- The SparkFun-style breakout sets the analog corners at roughly 0.5 Hz HP and ~40 Hz LP. With these corners the R-peak *timing* is preserved, which is what HRV needs.
  - Check the corners on the student's specific board (read the resistor and capacitor values).
  - A 7 Hz HP "fitness" configuration shifts the apparent peak and distorts the QRS. The shift is consistent from beat to beat, so it largely cancels in RR intervals, but it lowers SNR.
- A ~40 Hz analog LP plus 250 Hz sampling gives a sufficient anti-aliasing margin. 50 Hz mains interference is partly attenuated by the LP filter but will still appear with hand electrodes. Add a digital 50 Hz notch filter (or 0.5–40 Hz band-pass) before detection.
- The student must not claim "clinical-grade" or "validated" status from the AD8232 literature, because none exists for HRV.

### Gaps
- The Rev. D datasheet PDF timed out, so the exact current noise and CMRR figures are unconfirmed.
- No peer-reviewed AD8232-vs-Holter Bland–Altman HRV study was found despite two targeted searches. Report this as an absence of evidence.

---

## 3. ESP8266 ADC limitations, timing jitter and transport

### Takeaway
The ESP8266 ADC is a single 10-bit SAR with poor absolute accuracy and non-linearity near the bottom of its range. Its readings are corrupted when Wi-Fi is active, because the ADC and the RF circuitry share hardware. For HRV, the main threat is not amplitude error but **sample-timing jitter and dropped samples**. Use Wi-Fi off, timer-driven sampling, on-MCU timestamps or a sample counter, and gap detection on the host.

### Cited Findings
- Espressif FAQ: the ADC reference drifts in modem-sleep while associated to an AP. For precise measurement, use `system_adc_fast_read`/`adc_read_fast()`, which requires Wi-Fi and interrupts to be off because the ADC and Wi-Fi RF are coupled. With Wi-Fi on, disable modem sleep (`WIFI_PS_NONE`). **[fetched – snippet]** [Espressif ESP-FAQ: ADC](https://docs.espressif.com/projects/esp-faq/en/latest/software-framework/peripherals/adc.html) ([zh_CN version](https://docs.espressif.com/projects/esp-faq/zh_CN/latest/software-framework/peripherals/adc.html))
- Users report that noise is lower than expected, but absolute accuracy is poor and there is non-linearity "particularly at the bottom end". An external ADC (e.g. MCP3421, ADS1115) is suggested for serious use. **[fetched – forum, low rigor]** [esp8266.com forum](https://esp8266.com/viewtopic.php?p=87310); [how2electronics ADS1115 guide](https://how2electronics.com/expanding-esp8266-analog-pin-with-ads1115-16-bit-adc/)
- Tight `analogRead()` loops interfere with Wi-Fi (disconnects), because Wi-Fi uses the same ADC. **[fetched – forum/GitHub issue]** [esp8266/Arduino issue #1634](https://github.com/esp8266/Arduino/issues/1634); [Arduino forum](https://forum.arduino.cc/t/interference-between-esp8266-wifi-and-analogread-instruction/1077173)
- Detector temporal jitter matters. Porr & Macfarlane (2024) combine temporal jitter with F-score (the "JF" measure) because fixed large tolerance windows hide timing errors. JF ranged from 50 % to 100 % across detectors and SNR conditions. **[fetched – snippet]** [Porr B, Macfarlane PW, PLoS ONE 2024](https://doaj.org/article/388478f31cdd4bcd94cb875f5907cf60); [JF-ECG-Benchmark code](https://github.com/berndporr/JF-ECG-Benchmark)

### Inferences
- **Sampling jitter.** If samples are taken in `loop()` with `delay()`, or are blocked by Wi-Fi or serial ISRs, the real sample instants differ from the nominal n/fs.
  - Random jitter of σ_j adds roughly √2·σ_j to RR error and √6·σ_j to successive-difference error, on top of the quantization error.
  - Systematic clock drift (crystal ±10–50 ppm) scales all RR intervals proportionally. Over 5 min at 1000 ms RR this is only ±0.05 ms, which is negligible.
  - Dropped serial bytes or buffer overruns are the real danger. One missing sample block makes an RR interval look shorter. One missing beat doubles an RR interval.
- **Mitigation.**
  - Sample from a hardware timer ISR.
  - Embed a monotonically increasing sample counter (and optionally a `micros()` stamp) in every packet.
  - Verify on the host that the effective fs is within ±0.1 % of nominal and that there are zero counter gaps, and reject recordings that fail.
  - Keep Wi-Fi off (`WiFi.mode(WIFI_OFF)`, `WiFi.forceSleepBegin()`).
  - Use a baud rate that gives ≥ 2× headroom over the payload rate.
- The PD-Sense project firmware targets ESP32 at 1 kHz per CLAUDE.md. The 1 kHz rate largely resolves the 250 Hz quantization issue. The ESP32's own ADC is also non-linear, and ADC2 is unusable with radio on, as the project rules already note.

### Gaps
- No quantified INL/DNL or noise specification for the ESP8266 ADC was found (Espressif does not publish one).
- No published study quantifying HRV error from ESP8266 sample-timing jitter was found.

---

## 4. R-peak detection algorithms and open-source tools

### Takeaway
Classic detectors (Pan–Tompkins, Hamilton, Elgendi, Engzee, Christov, wavelet-based) all exceed ~99 % sensitivity on clean MIT-BIH. Their rankings diverge sharply on noisy, motion-affected, single-lead data, and *temporal precision* (jitter) differs between them even when detection rates look equal. For a student, the defensible approach has three parts: use a well-documented library implementation (NeuroKit2), benchmark two or more detectors on the student's own data against manually verified peaks, and report sensitivity, PPV and timing jitter.

### Cited Findings
- Pan & Tompkins (1985) report 99.3 % correct QRS detection on the 24 h MIT-BIH arrhythmia database. **[canonical]** [Pan J, Tompkins WJ, IEEE Trans Biomed Eng 1985;32(3):230–236, doi:10.1109/TBME.1985.325532](https://doi.org/10.1109/TBME.1985.325532)
  - In a 2022 reimplementation, the Pan–Tompkins++ authors' table shows original Pan–Tompkins at ≈ 99.17 % sensitivity (F ≈ 99.16 %) and Hamilton at ≈ 91 % on their MIT-BIH setup. Reimplementations therefore differ from the original papers. **[fetched – snippet]** [Pan-Tompkins++, arXiv:2211.03171](https://arxiv.org/abs/2211.03171)
- Elgendi's optimized knowledge-based detector has a reported F1 of 99.82 % over 109,985 MIT-BIH beats. The original paper reports Se ≈ 99.78 % and +P ≈ 99.87 %. **[fetched (F1) / canonical (Se, +P)]** [Elgendi M, PLoS ONE 2013;8(9):e73557, doi:10.1371/journal.pone.0073557](https://doi.org/10.1371/journal.pone.0073557)
- Comparisons across papers are unreliable because datasets, tolerance windows and preprocessing differ. MIT-BIH is so widely used that algorithms get tuned to it. **[fetched – snippet]** ["Choosing the Appropriate QRS Detector", BIOSIGNALS 2021](https://www.scitepress.org/Papers/2021/102346/pdf/index.html)
- Howell & Porr (2018) built the Glasgow University Database (GUDB): 25 subjects recorded while sitting, doing maths, using a hand-bike, walking and jogging, with chest-strap and Einthoven leads and annotated R peaks. Porr & Howell's "R-peak detector stress test" showed large performance differences between popular detectors on noisy data. **[fetched – snippet]** [JF-ECG-Benchmark / GUDB](https://github.com/berndporr/JF-ECG-Benchmark); [py-ecg-detectors](https://github.com/J-hme/py-ecg-detectors); [stress-test paper PDF](https://typeset.io/pdf/r-peak-detector-stress-test-with-a-new-noisy-ecg-database-45lm4ocddf.pdf)
- NeuroKit2 includes Pan–Tompkins, Hamilton, Elgendi, Engzee, Christov, Kalidas, Nabian, Rodrigues, Martinez, promac and its own default method. Its documentation contains a benchmark that replicates and extends Porr & Howell (2019) on GUDB/MIT-BIH. **[fetched]** [NeuroKit2 ECG benchmark](https://neuropsychology.github.io/NeuroKit/studies/ecg_benchmark.html)
  - NeuroKit2 reference: **[canonical]** [Makowski D. et al., Behav Res Methods 2021;53:1689–1696, doi:10.3758/s13428-020-01516-y](https://doi.org/10.3758/s13428-020-01516-y)
- A CinC 2022 study evaluated 34 open-source detectors, including NeuroKit2's Pan–Tompkins, Elgendi and Hamilton, on 12-lead resting ECGs. **[fetched – snippet]** [CinC 2022 paper 034](https://cinc.org/archives/2022/pdf/CinC2022-034.pdf)
- A 2024 Sensors paper proposes QRS evaluation that is "aware of temporal accuracy and presence of noise". **[fetched – title]** [Sensors 2024;24(5):1698](https://www.mdpi.com/1424-8220/24/5/1698)

### Inferences
- Recommended toolchain:
  - `wfdb` (Python) to read MIT-BIH, NSTDB (noise stress) and GUDB for detector testing.
  - `neurokit2` for cleaning, peak detection (`ecg_peaks`, method comparison), `signal_fixpeaks` (Kubios-style correction) and HRV (`hrv_time`, `hrv_frequency`, `hrv_nonlinear`).
  - Optionally `hrv-analysis` or `pyHRV` as cross-checks.
  - HeartPy is designed mainly for PPG and noisy data and is less suited for ECG-grade timing.
- Validation step on one's own device: add AD8232-like noise to MIT-BIH or NSTDB records and resample to 250 Hz. Then manually annotate at least 1000 beats from the student's own recordings and report Se, PPV and median absolute timing error versus the manual or reference peaks.

### Gaps
- Exact per-detector numbers from the NeuroKit2 benchmark and the 2024 JF paper were not extracted.
- Makowski 2021 does not itself report MIT-BIH Se/PPV for each method. NeuroKit2's benchmark page is the source for that.

---

## 5. Artifact and ectopic-beat handling

### Takeaway
HRV is highly sensitive to a single missed, extra or ectopic beat, so beats must be corrected or excluded. Correction must use a documented algorithm (Lipponen & Tarvainen 2019 / Kubios automatic; Malik 20 % rule; Berntson 1990 MED/MAD) followed by *visual inspection*. The percentage of corrected beats must be reported. A commonly used (but convention-based, not strongly evidence-based) exclusion threshold is > 5 % corrected beats per 5-min segment.

### Cited Findings
- Lipponen & Tarvainen (2019) use time-varying thresholds from the distribution of successive RR differences, combined with beat classification (normal, ectopic, missed, extra, long/short). Results:
  - 100 % sensitivity for simulated missed and extra beats.
  - HRV parameter error < 2 % after correction.
  - Better ectopic-beat sensitivity than state-of-the-art methods.
  - Conflict of interest: the authors are Kubios founders. **[fetched]** [J Med Eng Technol 2019;43(3):173–181, doi:10.1080/03091902.2019.1640306](https://informahealthcare.com/doi/abs/10.1080/03091902.2019.1640306)
- Kubios threshold-based correction levels: very low 0.45 s, low 0.35 s, medium 0.25 s, strong 0.15 s, very strong 0.05 s. In Laborde's example, the very-low filter produced an 11 % error in the vagal-tone estimate. Laborde et al. advise against relying only on automatic correction and recommend visual ECG inspection. They give no acceptable percentage. **[fetched]** [Laborde 2017](https://www.frontiersin.org/articles/10.3389/fpsyg.2017.00213/full)
- Artifact correction in short-term HRV during exercise has been evaluated in Sensors 2020 (compares correction methods). **[fetched – title]** [Sensors 2020;20(21):6372 (PMC7664660)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7664660/)
- The Task Force (1996) requires that ectopic beats, missed beats and noise be edited before analysis, and that the editing method be reported. The Malik criterion flags an RR interval that differs by > 20 % from the preceding one. Berntson et al. (1990) use a distribution-based (MED/MAD) criterion. **[canonical]** [Task Force 1996](https://doi.org/10.1161/01.CIR.93.5.1043); Berntson GG et al., Psychophysiology 1990;27(5):586–598, [doi:10.1111/j.1469-8986.1990.tb01982.x](https://doi.org/10.1111/j.1469-8986.1990.tb01982.x)
- Quigley et al. (2024) ask authors to report beat-rejection criteria, interpolation method and the percentage of excluded data. **[fetched – secondary summary]** [BioSource summary of Quigley 2024](https://www.biosourcesoftware.com/post/the-quigley-report-revised-hr-and-hrv-measurement-standards)

### Inferences
- Suggested PD-Sense rule (convention, not a proven standard):
  - Correct with `nk.signal_fixpeaks(method="kubios")`.
  - Log the number corrected.
  - Exclude any 5-min segment with > 5 % corrected beats or any contiguous gap > 2 s.
  - Visually verify all segments used in analysis.
  - Report the median and range of the corrected-beat percentage per group, because unequal artifact rates between PD and controls could create a spurious group difference.
- In PD, tremor creates EMG and motion artifacts on hand electrodes. This argues for chest placement in PD participants, or at least identical placement across groups.

### Gaps
- No primary source was retrieved that sets a validated maximum corrected-beat percentage. The 5 % figure is common practice (Kubios user guidance, many papers) but unverified here.

---

## 6. Recording protocol standards (duration, posture, breathing, confounders, autonomic test battery)

### Takeaway
To be comparable with the clinical literature:
- Use 5-min, artifact-free, short-term recordings after ≥ 5 min of acclimatization.
- Use fixed posture (supine for clinical autonomic work, or seated per the psychophysiology convention) and record which posture was used.
- Hold time of day constant.
- Require 2 h without food or caffeine and 24 h without alcohol and intense exercise.
- Monitor breathing rate and keep it within 9–24 breaths/min, or use a paced-breathing protocol.

Ultra-short recordings (≤ 2 min) are valid for RMSSD only, not for LF/HF or most nonlinear metrics. The Ewing bedside tests (deep-breathing E:I, 30:15 orthostatic ratio, Valsalva ratio) need only RR intervals. They *can* be done with a single-lead ECG if R-peak detection is reliable, and they are the clinically established way to assess cardiovagal function in PD.

### Cited Findings
- **Duration.**
  - The Task Force standard is 5-min short-term recordings, with ≥ 24 h for long-term. **[canonical]** [Task Force 1996](https://doi.org/10.1161/01.CIR.93.5.1043)
  - Laborde 2017: "1 min should be seen as the absolute minimum to obtain a reliable assessment of HF". For RMSSD, "it is unnecessary to use recordings longer than 120 s". A 10 s segment can be valid, but averaging several 10 s segments is preferred. **[fetched]** [Laborde 2017](https://www.frontiersin.org/articles/10.3389/fpsyg.2017.00213/full)
  - Munoz et al. (2015), n = 3387 adults: compared with 240–300 s gold-standard recordings, agreement rose with length and was near-perfect at 120 s. RMSSD outperformed SDNN at every length, and a single 10 s recording gave a valid RMSSD. **[fetched]** [Munoz ML et al., PLoS ONE 2015;10(9):e0138921 (PMC4586373)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4586373/)
  - Shaffer (2016 editorial): resting baselines as short as 1 min may suffice for HR, SDNN and RMSSD in healthy undergraduates. Shaffer, Meehan & Zerr (2020) caution that ultra-short values are proxies whose predictive validity is uncertain. They also note that correlation, regression and mean comparisons *cannot* establish criterion validity, so Bland–Altman with a priori limits is needed. **[fetched]** [Shaffer 2016, Biofeedback 44(4):229](https://biofeedback.kglmeridian.com/view/journals/biof/44/4/article-p229.xml); [Shaffer, Meehan & Zerr, Front Neurosci 2020;14:594880](https://www.frontiersin.org/journals/neuroscience/articles/10.3389/fnins.2020.594880/full)
  - Shaffer & Ginsberg (2017) give an overview of HRV norms and metrics, including recording-length requirements for each metric. **[canonical]** [Front Public Health 2017;5:258, doi:10.3389/fpubh.2017.00258](https://doi.org/10.3389/fpubh.2017.00258)
- **Posture, acclimatization, confounders (Laborde 2017) [fetched]:**
  - Baseline is seated with knees at 90°, feet flat, palms up on thighs and eyes closed, after ≥ 5 min in that posture.
  - Do not announce the start of the recording. The participant should not talk and should breathe spontaneously.
  - Aggregate ≥ 2 baselines for trait HRV. Keep time of day constant across sessions.
  - No meal or caffeine (coffee, tea, energy drinks) for 2 h before testing. No alcohol for 24 h. No intense training the day before. Normal sleep. Bathroom visit before recording.
  - Check that respiration is 9–24 cycles/min (0.15–0.40 Hz). Respiratory rate should not differ between groups if vagal conclusions are drawn. Paced breathing has unpredictable effects on HF.
  - Recommended metrics: RMSSD (primary), HF via autoregressive analysis (model order ≥ 16), ln-transformed. Avoid LF/HF as a "sympathovagal balance" index. Confirm results with more than one vagal index.
  - Use the Quintana et al. (2016) 13-item reporting checklist. Power analysis: ~233, 61 and 21 participants for small, medium and large effects at 80 % power.
  - [Laborde 2017](https://www.frontiersin.org/articles/10.3389/fpsyg.2017.00213/full)
- **Ewing battery cut-offs (as tabulated by later sources) [fetched – snippet]:**
  - Valsalva ratio: normal ≥ 1.21, borderline 1.11–1.20, abnormal ≤ 1.10.
  - Deep-breathing heart-rate difference (max − min HR): normal ≥ 15 bpm, borderline 11–14, abnormal ≤ 10.
  - 30:15 ratio (RR at beat 30 / RR at beat 15 after standing): normal ≥ 1.04, borderline 1.01–1.03, abnormal ≤ 1.00.
  - [JKNA supplementary table](https://www.jkna.org/upload/media/jkna-39-2Suppl-60-app1.pdf); [PMC4723231 Table 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC4723231/table/T4-ad-7-1-28)
  - Original: **[canonical]** [Ewing DJ et al., Diabetes Care 1985;8(5):491–498, doi:10.2337/diacare.8.5.491](https://doi.org/10.2337/diacare.8.5.491)
  - Caveat: the cut-offs are age-dependent, and the original norms are from 1980s diabetic-neuropathy work.
- **PD and Ewing tests [fetched – snippets]:**
  - In PD with orthostatic hypotension (OH) versus without, E:I < 1.15 occurred in 52.9 % vs 8 %, and 30:15 < 1.04 in 41 % vs 12 %. Valsalva < 1.21 did not differ. [PMC5322455 table](https://pmc.ncbi.nlm.nih.gov/articles/PMC5322455/table/tab1)
  - Ludin 1987: E/I ratio significantly lower in PD than controls, while the 30/15 ratio and Valsalva response did not differ. [Ludin 1987, boris.unibe.ch](https://boris.unibe.ch/69852/1/Ludin1987_Article_AutonomicDisturbancesAndCardio.pdf)
  - 2020 pilot (15 PD, 30 controls): lower deep-breathing difference and Valsalva ratio in PD. [MDS Abstracts](https://www.mdsabstracts.org/abstract/subclinical-cardiac-autonomic-dysfunction-in-patients-with-parkinsons-disease-a-pilot-study/)
  - Anti-parkinsonian medication can affect results.

### Inferences
- Recommended PD-Sense protocol per session:
  - 10 min supine rest, with minutes 5–10 analysed as the 5-min short-term segment.
  - Then 6 cycles/min paced deep breathing for 1 min (E:I and deep-breathing HR difference).
  - Then active stand with continuous ECG (30:15 ratio, plus 3-min standing HRV).
  - Record medication timing (ON/OFF state), age, sex, BMI, beta-blockers and other drugs, and diabetes (a confounder for autonomic neuropathy).
  - Time of day: morning, fixed.
- **Valsalva** needs a measured expiratory pressure of 40 mmHg for 15 s (manometer). Without blood-pressure monitoring it gives only the HR-based ratio. Valsalva is contraindicated in some conditions (e.g. proliferative retinopathy, recent eye surgery, cardiac disease). For a student project, an ethics board would likely require supervision. Deep breathing and active stand are lower risk.
- **Orthostatic stand** with older or PD participants carries a fall and syncope risk (OH is common in PD). It needs a spotter and a chair, and is ethics-board territory.
- The ECG-only 30:15 ratio is feasible. A proper OH diagnosis needs blood pressure (BP drop ≥ 20/10 mmHg within 3 min), which this device cannot provide.

### Gaps
- Supine-specific acclimatization guidance from Quigley 2024 could not be read (CAPTCHA).
- Age-stratified modern norms for E:I and 30:15 (e.g. Low's laboratory norms) were not retrieved.

---

## 7. Validating a homemade ECG against a reference

### Takeaway
Validation means:
1. Recording **simultaneously** with a validated reference (clinical 12-lead or Holter ECG ideally, or a Polar H10, which has itself been validated against ECG).
2. Aligning beats.
3. Reporting beat-level detection accuracy (Se, PPV, % artifact) and RR-level agreement (bias and 95 % limits of agreement, in ms).
4. Reporting HRV-level agreement (Bland–Altman, ICC(2,1) or CCC, and mean absolute percentage error) for each metric and each condition.

Correlation alone is insufficient. Acceptance limits should be set *a priori*.

### Cited Findings
- **Polar H10 as reference.**
  - Gilgen-Ammann, Schweizer & Wyss (2019) found RR signal quality (correctly detected RR) of 99.6 % for the Polar H10 versus 94.6 % for a medilog AR12plus Holter. During high-intensity activity the figures were 99.4 % vs 89.8 %. RR correlation was r = 0.997. The authors suggest the H10 can serve as a reference for movement-heavy studies. **[fetched]** [Eur J Appl Physiol 2019;119:1525–1532, doi:10.1007/s00421-019-04142-5](https://pubmed.ncbi.nlm.nih.gov/31004219/)
  - Schaffarczyk et al. (2022), n = 25: H10 (1000 Hz) compared with 12-channel ECG (500 Hz, Kubios) at rest and during an incremental cycling ramp. Linear HRV showed strong agreement and small bias. DFA α1 showed larger bias and wider limits of agreement at high intensity. **[fetched]** [Sensors 2022;22(17):6536, doi:10.3390/s22176536](https://www.mdpi.com/1424-8220/22/17/6536)
  - The H10 can stream raw ECG at 130 Hz via the Polar SDK, and RR intervals at 1 ms resolution. **[canonical – Polar SDK documentation, not fetched]** Polar's white paper is a manufacturer document. [Polar H10 white paper](https://polar.com/img/static/whitepapers/pdf/polar-h10-heart-rate-sensor-white-paper.pdf)
- **Comparable validation designs.**
  - Polar V800 vs ECG: RR and short-term HRV agreement using ICC, Bland–Altman limits of agreement and effect sizes. **[fetched]** [Giles D et al., PubMed 26708360](https://pubmed.ncbi.nlm.nih.gov/26708360/)
  - Movesense Medical vs 12-lead ECG. **[fetched]** [PMC8914935](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8914935/)
  - Equivital EQ02 vs Holter, 18 adults over 24 h: HR bias −2.8, −1.0 and −0.8 bpm depending on artifact filtering. **[fetched – snippet]** [Front Physiol 2016;7:391](https://www.frontiersin.org/articles/10.3389/fphys.2016.00391/full)
- Correlation, regression and mean comparison cannot establish criterion validity. Use Bland–Altman. **[fetched]** [Shaffer, Meehan & Zerr 2020](https://www.frontiersin.org/journals/neuroscience/articles/10.3389/fnins.2020.594880/full)

### Inferences (proposed validation plan for PD-Sense)
- **Bench test.** Use an ECG patient simulator, or a function generator playing MIT-BIH records through a resistive divider down to the mV level.
  - Confirm that the detected RR equals the programmed RR within ±1 sample (±4 ms at 250 Hz, ±1 ms at 1 kHz) at 60, 120 and 180 bpm.
  - Confirm zero missed beats over 10 min.
  - Measure the effective fs from the sample counter.
- **Human test.**
  - Participants: ≥ 10–20 healthy volunteers, each with 5 min supine, 5 min seated, 1 min paced breathing and 3 min standing.
  - Record the device and the Polar H10 (or clinical ECG) simultaneously.
  - Align the two RR series by cross-correlation and match beats within ±50 ms.
- **Metrics to report.**
  - Beat Se and PPV, and % corrected beats.
  - RR bias and 95 % LoA (ms).
  - For mean HR, RMSSD, SDNN, ln HF and SD1/SD2: bias, LoA, ICC(2,1) and MAPE.
- **Suggested a priori acceptance limits (convention, not standard):**
  - RR bias < 2 ms and LoA within ±10 ms.
  - RMSSD and SDNN MAPE < 5–10 %.
  - ICC > 0.90 ("excellent", Koo & Li 2016 convention).
  - Pre-register these limits.
- Repeat the test with hand electrodes versus chest electrodes to quantify the placement effect.

### Gaps
- Exact Bland–Altman RR LoA values from Schaffarczyk 2022 and Gilgen-Ammann 2019 were not extracted (the snippets were garbled or absent).
- No consensus numeric acceptance threshold for HRV agreement exists in the retrieved sources. The Koo & Li ICC bands are the standard reference ([doi:10.1016/j.jcm.2016.02.012](https://doi.org/10.1016/j.jcm.2016.02.012), [canonical]).

---

## 8. Electrical safety and lead placement

### Takeaway
For a DIY ECG on humans:
- The whole patient-connected circuit must be battery-powered and galvanically isolated from mains. No USB link to a mains-powered laptop or charger while electrodes are attached.
- Use Bluetooth, or a laptop running on battery with the charger unplugged, ideally plus a USB isolator.

For HRV, the lead choice should maximize R-wave amplitude and minimize EMG:
- **Chest leads** (modified Lead II / CM5-like, or a Lead-I-like chest placement under the clavicles) give much better SNR than wrists or hands.
- **Hand or wrist Lead I** is convenient but noisy (arm EMG, PD tremor) and has a smaller R amplitude.

### Cited Findings
- The AD8232 datasheet application circuits include a right-leg-drive output and leads-off detection, and show the hand-held configuration with heavy (7–24 Hz) filtering because of the low SNR at the hands. **[fetched – snippet]** [AD8232 datasheet](https://www-cce.cldnet.analog.com/media/en/technical-documentation/data-sheets/ad8232.pdf)
- The PD-Sense project specification already prohibits mains-powered USB use with electrodes on a person (plan/02_hardware.md §2.6, project CLAUDE.md rule 8). **[project document]**
- Laborde 2017 recommends recording ECG rather than IBI from chest belts or PPG, cleaning or preparing the skin, and following the device's standard electrode placement. No specific leads are prescribed. **[fetched]** [Laborde 2017](https://www.frontiersin.org/articles/10.3389/fpsyg.2017.00213/full)
- IEC 60601-1 limits patient leakage current to 10 µA (normal condition) and 50 µA (single fault) for type CF (cardiac) applied parts, and to 100 µA / 500 µA for type BF. **[canonical – standard not fetched; verify against IEC 60601-1:2005+A2:2020 Table 3]**

### Inferences
- **Safety checklist.**
  - Battery-only operation (LiPo with a protection circuit) and no charging while worn.
  - Wireless link (BT/BLE), or a laptop unplugged from the charger, plus a medical-grade USB isolator (e.g. ADuM4160-based, ≥ 2.5 kV) if USB is unavoidable.
  - Current-limiting resistors (≥ 10 kΩ, as on the SparkFun breakout) in series with each electrode.
  - Never use on people with implanted pacemakers or ICDs, or with broken skin.
  - Ethics approval before recording any participant other than oneself.
  - The 250 Hz USB-serial setup described in the brief is **unsafe as a human-recording configuration unless the laptop runs on battery** (charger unplugged and no other mains-connected peripherals) or an isolator is used.
- **Lead placement.**
  - For HRV, use the Lead II configuration (RA under the right clavicle, LA under the left clavicle, LL/RL reference on the lower left rib cage) with disposable Ag/AgCl gel electrodes. It gives the tallest R waves and the least arm EMG, which matters in tremor-dominant PD.
  - Use the same placement for every participant.
  - Hand or wrist Lead I with dry or clip electrodes should be used only for convenience demonstrations, and its higher artifact rate must be reported.
- **50 Hz mains.** Apply a digital notch at 50 Hz, or rely on the ≤ 40 Hz low-pass. Keep leads twisted and short, keep away from mains cables, and use the right-leg drive. Running on battery also reduces common-mode coupling.

### Gaps
- No peer-reviewed study comparing AD8232 hand-lead versus chest-lead R-peak accuracy was found.
- The IEC 60601-1 leakage figures are from domain knowledge and were not fetched in this session.
