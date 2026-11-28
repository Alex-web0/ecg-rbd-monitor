# ECG features and machine-learning studies of Parkinson's disease (PD)

Scope: (a) what information a single-lead ECG carries; (b) published ECG/HRV studies (with and without ML) that separate PD or prodromal PD from controls, with performance and weaknesses; (c) what is realistic for a noisy AD8232, 250 Hz, 10-bit, ESP8266 prototype.

Provenance note for the report writer: items marked **[std-ref]** are textbook facts from canonical references (Task Force 1996; Shaffer & Ginsberg 2017; original method papers). The DOIs are standard, but these documents were **not re-fetched in this session**, so treat the exact numbers as "widely cited conventions" and spot-check them before quoting. Every PD-specific study below was verified this session through its abstract (Europe PMC) or search-result text. PMC and Nature full texts were blocked (captcha or login redirect), so methods details beyond the abstracts are unverified.

## Feature catalogue: what a single-lead ECG yields, physiological meaning, minimum length

### Takeaway
A single lead gives three information streams. (1) The RR (NN) interval series → HRV in the time, frequency and nonlinear domains, plus deceleration capacity and HR turbulence. (2) Beat morphology and intervals (QRS, QT/QTc, PR, P/T amplitudes). (3) "Contaminants" that carry information: ECG-derived respiration (EDR) and EMG or tremor artifact. Recording length sets what is valid: about 10 s for mean HR and crude RMSSD, about 1–2 min for HF, about 2–5 min for LF and standard short-term HRV, and hours to 24 h for VLF/ULF, SDNN-24h, the triangular index, HRT and long-range DFA α2.

### Cited Findings
**Standards**
- The Task Force of the ESC/NASPE (1996) defines the standard HRV measures. Short-term recordings are 5 min and long-term are 24 h, and the two must not be compared. VLF from short recordings is "dubious". It recommends ECG sampling at 250–500 Hz (or lower with interpolation) — [Task Force 1996, *Circulation* 93:1043–1065, doi:10.1161/01.CIR.93.5.1043](https://doi.org/10.1161/01.CIR.93.5.1043) **[std-ref]**
- Shaffer & Ginsberg give an overview of the time, frequency and nonlinear measures, their putative physiology and minimum recording times. HF needs ≥1 min, LF ≥2 min, VLF ≥5 min (ideally 24 h), and ULF 24 h. RMSSD is usable from about 10 s ("ultra-short"), but SDNN is length-dependent — [Shaffer & Ginsberg 2017, *Front Public Health* 5:258, doi:10.3389/fpubh.2017.00258](https://doi.org/10.3389/fpubh.2017.00258) **[std-ref]**

**Time domain** (all from [Task Force 1996](https://doi.org/10.1161/01.CIR.93.5.1043) and [Shaffer & Ginsberg 2017](https://doi.org/10.3389/fpubh.2017.00258) **[std-ref]**)
- Mean RR / mean HR: net sympatho-vagal state. Valid from about 10 s.
- SDNN: total variability, both branches. Increases with recording length, so compare only at equal lengths. 5 min short-term; 24 h is the clinical prognostic standard.
- RMSSD and pNN50: beat-to-beat changes mediated by the vagus (parasympathetic). RMSSD is the most robust ultra-short measure (10 s to 1 min). pNN50 is less stable at low HR.
- HRV triangular index and TINN: geometric measures of total variability. They need ≥20 min and ideally 24 h, because they are histogram-based and fixed to a 1/128 s (7.8125 ms) bin width.

**Frequency domain** (**[std-ref]**, same sources)
- Bands: ULF <0.003 Hz; VLF 0.003–0.04 Hz (thermoregulatory, RAAS, partly parasympathetic); LF 0.04–0.15 Hz (mixed sympathetic and vagal, baroreflex-dominated, *not* a pure sympathetic index); HF 0.15–0.40 Hz (vagal, respiratory sinus arrhythmia). LF/HF as "sympathovagal balance" is contested. Normalised units are LFnu = LF/(Total−VLF) and HFnu likewise; they are redundant with LF/HF.
- Welch (FFT) needs evenly resampled RR (typically 4 Hz interpolation). Lomb-Scargle works on uneven RR directly and tolerates gaps from deleted ectopics or artifacts, which is an advantage for noisy low-cost recordings. AR spectra are a third option.

**Nonlinear** (**[std-ref]**; original method papers: Peng et al. 1995 *Chaos* doi:10.1063/1.166141 (DFA); Richman & Moorman 2000 *Am J Physiol* doi:10.1152/ajpheart.2000.278.6.H2039 (SampEn); Costa et al. 2002 *PRL* doi:10.1103/PhysRevLett.89.068102 (MSE))
- Poincaré SD1/SD2: SD1 ≈ RMSSD/√2 (short-term, vagal); SD2 reflects longer-term variability. Usable from about 1–5 min.
- ApEn/SampEn: regularity or complexity. SampEn is less biased by length; conventional m = 2, r = 0.2·SD. It needs ≥ about 200 beats, and about 5 min is the usual practice.
- DFA α1 (4–16 beats, short-term correlation) is feasible from about 5 min. α2 (16–64 beats or more) needs long recordings (≥ about 1 h for stability).
- Multiscale entropy needs long series, because each coarse-grained scale shortens the data. In practice this means thousands of beats (hours).

**Deceleration/acceleration capacity, HRT**
- Deceleration capacity (DC), from phase-rectified signal averaging, predicted post-MI mortality and is regarded as a vagal marker. It was originally computed from 24 h Holter, but short-term DC from about 5–30 min resting ECG is now used — [Bauer et al. 2006, *Lancet* 367:1674, doi:10.1016/S0140-6736(06)68735-7](https://doi.org/10.1016/S0140-6736(06)68735-7) **[std-ref]**; 30-min DC used in PD in [Ruppert et al. 2025, *Eur J Neurol*, doi:10.1111/ene.70395](https://doi.org/10.1111/ene.70395)
- Heart rate turbulence (turbulence onset and slope) needs spontaneous premature ventricular complexes, so it is unusable in people without enough PVCs. It is essentially a Holter-only measure **[std-ref, Schmidt et al. 1999 *Lancet* doi:10.1016/S0140-6736(98)08428-1]**.

**Morphology and intervals** (**[std-ref]**)
- PR (AV conduction), QRS duration (ventricular depolarisation), and QT/QTc (repolarisation; Bazett or Fridericia correction). In the 12-lead deep-learning PD studies the CNN probably uses morphology, not just rhythm ([Karabayir et al. 2023](https://doi.org/10.1038/s41598-023-38782-7); [Yoo et al. 2023](https://doi.org/10.3233/jpd-223549)). A single lead under motion and EMG noise gives unreliable QT end-points and P waves. A 2026 wearable dry-electrode validation found P-to-R agreement MAE of 7.14 ms in cardiac patients versus 0.1–0.4 ms RR bias, and several participants were excluded for poor P-wave detection — [Shaffer A et al. 2026, *Biosensors*, doi:10.3390/bios16090481](https://doi.org/10.3390/bios16090481)

**ECG-derived respiration (EDR)** **[std-ref]**
- Breathing modulates R-wave amplitude (thoracic impedance and electrical-axis rotation), QRS area, and RR intervals (RSA). From these, respiratory rate can be estimated from about 30–60 s of single-lead ECG. It is useful for checking that HF power is centred on the breathing frequency. In slow breathers (<9 breaths/min, i.e. <0.15 Hz) the RSA moves into the LF band and LF/HF becomes misleading.

**Tremor/EMG content**
- Parkinsonian rest tremor (about 4–6 Hz) produces regular ECG artifact that can mimic ventricular tachycardia or atrial flutter/fibrillation. It is larger in the limb leads than the precordial leads, and normal QRS complexes "marching through" the artifact identify it — [Case report, *CMAJ* 2015, cmaj.140768](https://www.cmaj.ca/content/187/10/E326); [Electrocardiographic artifact... *Ann Transl Med*](https://atm.amegroups.org/article/view/17474/html); [EMRA ECG Challenge 2024](https://emra.org/emresident/article/ecg-challenge-oct-nov-dec-2024); [PMC4500729](https://pmc.ncbi.nlm.nih.gov/articles/PMC4500729). Classic references cited in these: Knight et al. 1999 *NEJM* (consequences of artifact mimicking VT), Huang et al. 2006 *Int J Cardiol* (tremor pseudo-VT algorithm). Those were not fetched.

### Inferences
- At 250 Hz the RR quantisation is 4 ms. That suits SDNN, mean RR and LF/HF, but adds noticeable error to RMSSD and pNN50 when true HRV is low, which is the case in elderly or PD subjects. Parabolic interpolation of the R peak (sub-sample) is a cheap fix. The Task Force lower bound of 250 Hz is met, but only just.
- For a one-session bench recording (5–10 min supine rest) the defensible set is: mean HR, SDNN(5 min), RMSSD, pNN50, HF/LF power (Lomb-Scargle), SD1/SD2, SampEn, DFA α1, short-term DC, EDR rate. Exclude VLF/ULF, the triangular index, α2, MSE and HRT.

### Gaps
- Exact minimum-length values were not re-verified against the full texts of Task Force and Shaffer & Ginsberg this session.
- No consensus minimum length for short-term DC was found. Literature uses 5–30 min.

## Which features are altered in PD, and which nonlinear measures look most promising

### Takeaway
The most reproducible finding is reduced vagal HRV in PD (lower RMSSD and HF; the meta-analysis has high heterogeneity and publication bias). Prospective cohorts link low RMSSD/SDNN to later PD (hazard ratios of about 1.6–2.9), but the effects are modest at individual level. Nonlinear evidence (lower SampEn/complexity, lower DC) comes from small studies. DC looks promising mainly for separating MSA/PSP from PD, and less for PD versus controls.

### Cited Findings
- Meta-analysis of 47 studies, 2,772 subjects: PD shows significantly decreased HF (ms²) and short-term RMSSD. Heterogeneity is high, there is evidence of publication bias for HF, and more advanced disease is associated with worse parasympathetic regulation — [Heimrich, Lehmann, Schlattmann & Prell 2021, *Brain Sci* 11:959, doi:10.3390/brainsci11080959](https://mdpi.com/2076-3425/11/8/959)
- ARIC prospective cohort: n = 12,162 without PD at baseline, mean age 54, **2-min ECG**, mean follow-up 18 y, 78 incident PD. Bottom versus top quartile: RMSSD HR 2.1 (95% CI 1.0–4.3), SDNN HR 2.9 (1.4–6.1). Mean RR and frequency-domain measures were **not** associated — [Alonso et al. 2015, *Ann Neurol*, doi:10.1002/ana.24393](https://pubmed.ncbi.nlm.nih.gov/25707861/). Weakness: only 78 events, a lower CI bound of 1.0 for RMSSD, and a 2-min HRV with no frequency-domain signal.
- UK Biobank: ultra-short HRV from **15-s resting ECG**, n = 48,202, 307 incident PD over about 12 y. Only the lowest corrected RMSSD was associated (HR 1.63, 1.18–2.24). HRV in future PD cases began to be lower than in controls about 10 y before diagnosis — [Wang, Zhou, Gao & Chen, "Reduced heart rate variability associated with higher risk of Parkinson's disease: a prospective cohort study," *Alzheimer's & Dementia* 2025 (per Europe PMC; search snippet dated it 2026)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12780526/). The full text was not accessed. The threshold "RMSSDc < −2.6369" (a transformed scale) and the 10-year trajectory come from a search snippet and should be verified.
- UK Biobank exercise ECG (not HRV): 69,288 participants, 319 incident PD, median 12.5 y. Blunted heart-rate recovery gave HR 1.3 (1.1–1.4) per 10 bpm less recovery; HR increase during exercise was not associated — [van Duijvenboden et al., *Ann Neurol* 2025; preprint medRxiv doi:10.1101/2024.11.08.24316979](https://www.bdi.ox.ac.uk/Team/stefan-van-duijvenboden/publication_modal/2279579). The preprint text says that two large cohort studies of HRV as a prodromal marker reported **conflicting** findings ([medRxiv](https://medrxiv.org/content/10.1101/2024.11.08.24316979v1.full-text), search snippet). The second cohort could not be confirmed. Rotterdam was suspected but not found.
- Nonlinear, resting: 23 PD vs 23 matched controls. PD had lower SampEn (0.720 ± 0.149 vs 0.799 ± 0.171) and lower complexity (hsCFP3), and a diminished response to active tilt. The authors caution about medication effects and diabetic participants — [Valente et al. 2024 (Oxford Brookes RADAR PDF)](https://radar.brookes.ac.uk/radar/file/7279cf64-0b5c-4879-8783-65cc7fe9376a/1/Autonomic%20responses%20in%20Parkinsons%20disease%20individuals%20-%202024%20-%20Valente%20et%20al.pdf)
- Short-term DFA α1 and SampEn were associated with mild cognitive impairment within PD (a pilot study, not PD vs controls) — [repositorio.uca.edu.ar 2020 pilot, *Mov Disord* abstract](https://repositorio.uca.edu.ar/bitstream/123456789/10921/1/heart-rate-variability-mild.pdf)
- Deceleration capacity: a 2021 *Clin Auton Res* study proposed short-term DC as a sensitive marker in idiopathic PD (search snippet only). In a 30-min early-morning resting ECG with n ≈ 10 per group, DC was HC 9.66 ± 4.67, PD 7.55 ± 2.48, MSA 3.82 ± 1.38, PSP 3.19 ± 2.77. DC was significantly lower in MSA and PSP but **not significantly different between PD and HC**; the HRV index was reduced only in PSP — [Ruppert et al. 2025, *Eur J Neurol*, doi:10.1111/ene.70395](https://doi.org/10.1111/ene.70395)
- Nocturnal PSG-ECG: 36 PD vs 20 HC. PD had lower LF and LF/HF and higher HF in NREM and REM. This is opposite in direction to the "lower HF" daytime meta-analysis finding — [Li C et al. 2026, *Clin Parkinsonism Relat Disord*, doi:10.1016/j.prdoa.2026.100483](https://doi.org/10.1016/j.prdoa.2026.100483)
- Lower HRV was confirmed in 15 PD vs 22 HC in the time, frequency and nonlinear domains, and it correlated with caudal locus coeruleus integrity on 7T MRI — [Orlando et al. 2026, *Brain Commun*, doi:10.1093/braincomms/fcag338](https://doi.org/10.1093/braincomms/fcag338)

### Inferences
- The best-supported single feature for "early" PD is **low short-term RMSSD** (cohort-level). Its effect size is far too small for individual screening: hazard ratios of about 2 on a base rate of about 0.5–1 % mean very low positive predictive value.
- The direction of HF and LF/HF differs between daytime and sleep, and ageing, diabetes, β-blockers, dopaminergic drugs and orthostatic hypotension all change HRV. Any prototype "PD score" from HRV alone is confounded. Age-matched controls and medication logging are essential.
- Among the nonlinear measures, SampEn and short-term DC are the most practical candidates for short recordings. MSE and α2 need long recordings and are not supported by PD-vs-control data in what was found.

### Gaps
- The Rotterdam Study HRV–PD result could not be located. The "conflicting cohort" claim is unresolved.
- No meta-analysis specific to nonlinear HRV in PD was found.

## Tremor/EMG artifact as a PD signal; accelerometry/EMG as a complementary modality

### Takeaway
Clinical literature treats tremor in the ECG only as an artifact that mimics arrhythmia. I found **no study that deliberately extracts tremor or EMG from surface ECG leads as a PD classifier feature**, so this is an open (and plausible) idea for a prototype. Multimodal studies that include EMG alongside ECG exist but are tiny.

### Cited Findings
- The 4–6 Hz parkinsonian tremor in limb leads creates pseudo-VT/AF artifacts; the discriminating features are narrow QRS complexes visible through the artifact and a lead with clean sinus rhythm — [CMAJ 2015](https://www.cmaj.ca/content/187/10/E326); [Ann Transl Med](https://atm.amegroups.org/article/view/17474/html); [EMRA 2024](https://emra.org/emresident/article/ecg-challenge-oct-nov-dec-2024)
- Six synchronised modalities (EEG, ECG, EMG, respiration, PPG, gait) in 25 PD vs 25 HC with a random forest: ECG alone gave the best unimodal accuracy at 84 %, and all six gave 95 % accuracy, AUC 0.98 — [Jiang et al. 2026, *Biosensors*, doi:10.3390/bios16070381](https://doi.org/10.3390/bios16070381). The abstract does not say whether validation was subject-wise. n = 50 makes these figures unstable and probably optimistic.
- Wearable-sensor reviews: accelerometry is the most common remote-monitoring signal in PD ML studies, and 73.7 % of 76 remote-monitoring ML studies were rated at high risk of bias, mostly for analysis flaws — [Wolber et al. 2026, *BMC Med Inform Decis Mak*, doi:10.1186/s12911-026-03495-0](https://doi.org/10.1186/s12911-026-03495-0); systematic review of wearables for early PD diagnosis (2013–2023, ≥10 PD per study) — [Li, Zecca & Huang 2025, *JMIR*, doi:10.2196/69422](https://doi.org/10.2196/69422)
- Prodromal risk from wrist accelerometry (UK Biobank-type sleep and activity data) with survival modelling — [Xie, Xue & Wang 2026, *Lifetime Data Anal*, doi:10.1007/s10985-026-09721-1](https://doi.org/10.1007/s10985-026-09721-1)

### Inferences
- A chest or limb-lead ECG front end already records EMG and tremor in the 4–6 Hz band and above, below the QRS energy. With 250 Hz sampling, tremor (fundamental 4–6 Hz plus harmonics) and part of the surface-EMG band (only up to 125 Hz Nyquist, and the AD8232's filtering further limits it) can be separated by band-pass analysis after QRS blanking or template subtraction. A tremor-band power ratio and its peak frequency are candidate features. They are physiologically plausible but **unvalidated as a PD marker**. Essential tremor (4–12 Hz, action-dominant) and shivering are confounders.
- Rest tremor is absent in about a quarter or more of PD and is not an early sign in many patients (general clinical knowledge, not sourced here), so tremor content cannot support "early" detection by itself.

### Gaps
- Searches found no paper that exploits ECG-lead tremor artifact as a PD feature. This is a genuine literature gap, or a search limitation; the IEEE Xplore and EMBC proceedings were not searched directly.
- The accelerometry tremor-analysis literature (e.g. PPMI, Verily Study Watch, UK Biobank accelerometry papers) was not fetched in depth in this session.

## ML/DL studies classifying PD from ECG/HRV: data, models, validation, performance, flaws

### Takeaway
There are few studies and they are mostly weak. The strongest design, with external validation (Karabayir 2023), reached only **AUC 0.67** for prodromal PD from 10-s 12-lead ECGs. Higher numbers (AUC 0.92, accuracy 84–95 %) come from designs at clear risk of leakage (splitting by ECG rather than subject), tiny n, or no external test. No validated single-lead ECG PD classifier exists.

### Cited Findings
| Study | Data | n | Signal / features | Model | Validation | Result | Main weaknesses |
|---|---|---|---|---|---|---|---|
| [Akbilgic et al. 2020, *Sci Rep* 10:11319, doi:10.1038/s41598-020-68241-6](https://doi.org/10.1038/s41598-020-68241-6) | Honolulu Asia Aging Study | 60 (10 prevalent PD, 25 prodromal, 25 controls) | Standard 10-s ECG; simple HRV, signal-processing features, Probabilistic Symbolic Pattern Recognition (PSPR) | Stepwise logistic regression (4 PSPR features) | Full-data fit + 5-fold CV | AUC 0.90 (fit on all data); 5-fold CV mean AUC 0.835. Classical HRV "did not yield favorable results" | Feature selection on the whole dataset before CV (optimistic bias); n = 50 for the prodromal vs control analysis; Japanese-American men only; no external test |
| [Karabayir et al. 2023, *Sci Rep*, doi:10.1038/s41598-023-38782-7](https://doi.org/10.1038/s41598-023-38782-7) | EHR case-control: MLH (Tennessee) train, LUC (Chicago) external | Train 131 cases/1,058 controls; external 29 cases/165 controls | Raw 10-s 12-lead ECG ≥6 months before PD incidence; windows of 6 mo–1 y, 6 mo–3 y, 6 mo–5 y | 1D-CNN vs feature-engineering models | 90/10 internal split + **external** site | Best external AUC **0.67** (6 mo–5 y window); beat the feature-engineered models | Small external set (29 cases); PD from ICD codes/medication; ECGs taken for clinical indications (selection bias); 12-lead, not single-lead |
| [Yoo et al. 2023, *J Parkinsons Dis*, doi:10.3233/jpd-223549](https://doi.org/10.3233/jpd-223549) | Korean hospital | 751 IPD (2,138 ECGs), 751 matched controls (2,673 ECGs), 297 drug-induced parkinsonism (875 ECGs) | 12-lead ECG | 16-layer CNN, Bayesian hyperparameter optimisation | "ECG data were randomly divided" 6:2:2 + 5-fold CV | Test AUROC 0.924 (0.913–0.936) for IPD; 0.473 for DIP | **Split by ECG, not patient**: multiple ECGs per patient can fall in both train and test (likely leakage); no external validation; established (not early) PD; possible drug/comorbidity confounding |
| [Jiang et al. 2026, *Biosensors*, doi:10.3390/bios16070381](https://doi.org/10.3390/bios16070381) | Single lab | 25 PD/25 HC | ECG among 6 modalities | Random forest | Not stated in abstract | ECG-only accuracy 84 %; 6-modal accuracy 95 %, AUC 0.98 | Very small n; split scheme unclear; no external test |
| Korean single-lead PSG-ECG HRV study (2025, Korean sleep medicine journal; via search snippet; [Yonsei repository PDF](https://ir.ymlib.yonsei.ac.kr/bitstream/22282913/209723/1/91198.pdf)) | PSG | about 8–15 per group (iRBD, PD+RBD, PD−RBD) | Single-lead ECG HRV during sleep | ML classifiers | Not verified | "Effectively distinguished" groups | Tiny groups; no PD-vs-healthy test; performance figures not verified |
| UK Biobank project (in progress): [AI applied to RR time series and HRV for PD diagnosis and staging](https://www.ukbiobank.ac.uk/projects/diagnosis-and-stage-classification-of-parkinsons-disease-using-artificial-intelligence-applied-to-rr-time-series-and-heart-rate-variability) | UKB | — | RR series | Planned CNN | — | No results yet | — |

- Systematic-review context: across remote-monitoring ML, 73.7 % of studies were at high risk of bias, mainly in the analysis domain — [Wolber et al. 2026](https://doi.org/10.1186/s12911-026-03495-0)
- No peer-reviewed deep-learning study of UK Biobank ECGs for PD was found. UKB deep learning for PD exists for retinal fundus imaging (AUC 0.77 for prevalent PD vs matched controls) — [Tran et al. / arXiv 2302.06727; PMC10864361](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10864361/)
- Cohort (non-ML) HRV risk studies are summarised in the previous section (ARIC, UKB 15-s HRV, UKB exercise HR recovery).

### Inferences
- Realistic ceiling: when the design is honest (subject-wise split, external site, prodromal), ECG-only discrimination is about AUC 0.65–0.7. Reports above 0.9 should be presumed optimistic until replicated with patient-level splits and external data.
- Recurring flaws to check in any paper: (1) record-level rather than subject-level splitting; (2) feature selection or hyperparameter tuning outside the CV loop; (3) established, medicated PD presented as "early detection"; (4) controls not matched for age, β-blockers, diabetes or orthostatic hypotension; (5) n < 100 with no CI; (6) no external validation; (7) ICD-code case definitions.
- For the prototype: any classifier trained on a handful of volunteers, or on synthetic data, cannot support a performance claim. At most it can show the pipeline runs.

### Gaps
- PPG and smartwatch-based HRV classifiers for PD (e.g. Apple/Fitbit/Verily data) were not located with verifiable performance numbers in this session.
- No 24-h Holter ML study of PD vs controls was found with verified numbers. The literature uses Holter for descriptive HRV, not ML.
- Methods details (subject-wise splitting in Karabayir; CV details in Jiang) could not be verified because PMC and Nature full texts were blocked.

## Realistic features from a noisy low-cost single-lead signal (AD8232, 250 Hz, 10-bit, ESP8266)

### Takeaway
Reliable: R-peak timing, giving mean HR, SDNN, RMSSD, pNN50, Lomb-Scargle LF/HF, SD1/SD2, SampEn, DFA α1, short-term DC, and EDR rate from RR or R amplitude. All need clean 5-min-plus resting segments with artifact and ectopic editing. Unreliable: QT/PR/P-wave measures, VLF/ULF, triangular index, HRT, MSE and α2, and anything that needs 12-lead morphology, which is what the published DL models used.

### Cited Findings
- Wearable-grade R-peak timing can match a reference to within about 1 ms MAE (ICC > 0.99). P-to-R intervals degrade (MAE up to 7.14 ms) and needed exclusions for P-wave detection failures — [Shaffer A et al. 2026, *Biosensors*, doi:10.3390/bios16090481](https://doi.org/10.3390/bios16090481)
- Ultra-short (15-s) RMSSD was informative at population scale in UK Biobank ([Wang et al. 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12780526/)), and 2-min RMSSD/SDNN in ARIC ([Alonso 2015](https://pubmed.ncbi.nlm.nih.gov/25707861/)). Short RR features carry the published prodromal signal.
- Chest-worn sensor HRV (including Baevsky's Stress Index) has been used in PD for correlational work (28 PD, no controls) — [Sergi et al. 2025, *Sensors*, doi:10.3390/s25185756](https://doi.org/10.3390/s25185756)
- Sampling ≥250 Hz is the Task Force lower bound for HRV — [Task Force 1996](https://doi.org/10.1161/01.CIR.93.5.1043) **[std-ref]**

### Inferences
- The 10-bit ADC is adequate for R-peak detection if the AD8232 gain fills the range. The ESP8266 has a single ADC with a 0–1 V input range on the bare chip, so it needs a divider or a board-level divider (e.g. NodeMCU/Wemos). Wi-Fi activity on the ESP8266 can add timing jitter or noise. Timestamp samples with a hardware-timer ISR and buffer them, rather than using `delay()` loops. (Engineering inference, not sourced.)
- Note for the project: the repository spec (CLAUDE.md) describes an ESP32 at 1 kHz with ADC1 pins. The 250 Hz ESP8266 figure in this research brief is a different configuration, and the plan documents should reconcile the two.
- Recommended prototype protocol (inference): 5–10 min supine rest, then 5 min standing (orthostatic HR and HRV change, which is a cleaner autonomic test than resting HRV alone). Fix paced or recorded breathing via EDR. Same time of day. Log medications. Report features with test-retest variability, not a diagnosis.
- Tremor-band (3.5–7.5 Hz) power in QRS-blanked ECG residual is an exploratory, cheap extra feature that no published study validates. Label it as such.

### Gaps
- No study was found that validates AD8232-class hardware HRV against a clinical Holter in elderly or PD subjects.
- The quantitative effect of 4 ms RR quantisation on RMSSD at low HRV was not sourced.
