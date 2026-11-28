# Public datasets and study design for testing ECG/HRV evidence of Parkinson's disease (college prototype)

Research date: 2026-11-24. Tool notes: PhysioNet landing pages fetched directly. PMC (pmc.ncbi.nlm.nih.gov) and MDPI returned bot-check or 403 pages, so figures from those papers come from search snippets or Europe PMC metadata and are marked as such. Items marked **[unverified]** are from background knowledge and were not confirmed against a landing page in this session.

## Q1. Openly accessible datasets with ECG or RR intervals from people with PD and matched controls

### Takeaway
I found **no open-access dataset with raw ECG or RR intervals from diagnosed Parkinson's patients plus matched controls.** PhysioNet's Parkinson's datasets are gait, tremor, keystroke, smartwatch IMU or clinical tables, with no ECG. The usable open ECG resources are healthy-control sets (Autonomic Aging, Fantasia, NSR databases) and one prodromal proxy: the CAP Sleep Database has 22 RBD and 16 control polysomnograms with an EKG channel. Real PD ECG/HRV data sit behind application-based access (UK Biobank, possibly PPMI, NSRR cohorts with a PD variable) or were never released by their authors.

### Cited Findings

**PhysioNet Parkinson's datasets (none contain ECG)**
- The PhysioNet database index lists these PD-related open databases: Gait in Parkinson's Disease (gaitpdb), Gait in Neurodegenerative Disease (gaitndd), neuroQWERTY MIT-CSXPD, PADS Smartwatch, Tappy Keystroke, Effect of DBS on Parkinsonian Tremor (tremordb), and Intranasal Insulin in PD/MSA (inipdmsa). None is an ECG database. — [PhysioNet database list](https://physionet.org/about/database/)
- **PADS (Parkinson's Disease Smartwatch dataset), DOES NOT contain ECG:** 469 participants (PD, differential diagnoses such as essential tremor, atypical/secondary parkinsonism and MS, and healthy controls) with 5,159 measurement steps. Two Apple Watch Series 4 devices recorded **accelerometer and gyroscope only at 100 Hz**; there is no ECG or PPG. It has 11 seated tasks of 10–20 s each and a 30-item yes/no non-motor questionnaire. License CC BY-NC-SA 4.0, open access, about 1.4 GB. Cite Varghese et al. 2024, PhysioNet doi:10.13026/m0w9-zx22, and npj Parkinson's Disease 10:9, doi:10.1038/s41531-023-00625-7. The landing page does not give per-group counts. — [PADS on PhysioNet](https://physionet.org/content/parkinsons-disease-smartwatch/1.0.0/)
- **Intranasal insulin PD/MSA (inipdmsa), DOES NOT contain ECG:** about 16 enrolled (8 insulin, 6 placebo completing). It holds tables only: demographics, labs, vital signs (SBP/DBP), walking test, MoCA, BDI, FAS and UPDRS, pre and post. There is no ECG or heart-rate time series. ODC-By 1.0, open, 7.5 MB. — [inipdmsa on PhysioNet](https://physionet.org/content/inipdmsa/)
- The PD gait databases (gaitpdb, gaitndd) contain foot force and stride data. They have no ECG. — [PhysioNet database list](https://physionet.org/about/database/) (contents per listing titles; ECG absence **[unverified]** against each landing page)

**Prodromal proxy: REM sleep behaviour disorder (RBD)**
- **CAP Sleep Database:** 108 polysomnograms, including **22 RBD (rbd1–rbd22)** and **16 healthy controls (n1–n16)** with no neurological disorders and no CNS-active drugs. The other groups are bruxism, insomnia, narcolepsy, NFLE, PLM and SDB. Each EDF includes an **EKG channel**. The page gives no ECG sampling rate; age and sex are in gender-age.xlsx. It includes **no PD subjects**. ODC-By 1.0, open, 40.1 GB. — [CAP Sleep DB](https://physionet.org/content/capslpdb/1.0.0/)
- Relevance: idiopathic RBD is a strong prodromal marker of alpha-synucleinopathy, so RBD versus controls can serve as a proxy hypothesis test. It is not a PD-versus-control test. (Inference; the RBD–synucleinopathy link is established in the literature but was not fetched here.)

**Healthy-control ECG/RR references (DO NOT contain PD)**
- **Autonomic Aging (Schumann & Bär 2021):** 1,121 healthy volunteers from Jena University Hospital. Ages are binned into 15 groups from 18–19 to 85–92. **ECG lead II at 1000 Hz** with Ag/AgCl electrodes, plus continuous noninvasive BP at 1000 Hz. Recordings are resting supine on a tilt table, mean about 19 min (range 8–45 min), in a quiet room at 22 °C. Devices: Task Force Monitor, or BIOPAC MP150 with CNAP 500, coded per subject. ODC ODbL 1.0, open access. doi:10.13026/2hsy-t491. — [Autonomic Aging](https://physionet.org/content/autonomic-aging-cardiovascular/1.0.0/)
- **Fantasia Database:** listed on PhysioNet. **[unverified details]**: 20 young (21–34 y) and 20 elderly (68–85 y) healthy subjects, about 120 min supine watching the film *Fantasia*, ECG and respiration at 250 Hz. — [Fantasia](https://physionet.org/content/fantasia/)
- **MIT-BIH Normal Sinus Rhythm DB (nsrdb)**, **Normal Sinus Rhythm RR Interval DB (nsr2db)** and **RR interval time series from healthy subjects (rr-interval-healthy-subjects)** are all listed on PhysioNet. **[unverified details]**: nsrdb has 18 long-term Holter ECGs at 128 Hz; nsr2db has 54 24-h RR series. — [PhysioNet database list](https://physionet.org/about/database/)
- Use: age-matched healthy reference distributions, and a convenient 250 Hz match (Fantasia) for testing the student's 250 Hz pipeline.

**Application-based (non-open) sources with PD and ECG/HR**
- **UK Biobank:** a 2026 prospective cohort study (Wang et al., *Alzheimer's & Dementia*) used **15-second resting ECGs from 48,202 participants**. Over a mean 12.24 y, **307 developed PD**. Lower HRV was associated with higher PD risk, non-linearly: only RMSSDc below a threshold was associated with increased risk. HRV was reported lower about 10 years before diagnosis. — [PMC12780526 (search snippet)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12780526/); metadata via [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=PMCID:PMC12780526&resultType=core&format=json). Europe PMC gives the year as 2025; the search summary called it 2026. This discrepancy is unresolved.
- UK Biobank bicycle-stress-test study (*Annals of Neurology* 2025, 98:1004–1013): 69,288 participants and 319 incident PD over about 12.5 y. Blunted heart-rate recovery gave HR 1.3 (95% CI 1.1–1.4) per 10 fewer beats. It was the only HR measure independent of prodromal features. — [UK Biobank publication record](https://biobank.ctsu.ox.ac.uk/ukb/pub.cgi?id=17467); [PMC12577668](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12577668/); [medRxiv preprint](https://medrxiv.org/content/10.1101/2024.11.08.24316979v1.full.txt)
- UK Biobank access requires a registered researcher application and an access fee. **[unverified: exact current fee tiers; check ukbiobank.ac.uk]**. This is realistically out of reach for an undergraduate unless they go through a supervisor's approved project.
- **PPMI:** data go to approved researchers via registration, a signed Data Use Agreement and Data and Publications Committee screening. LONI IDA is the repository of record. Tier 3 restricted data require an email request, with decisions within 30 days. — [PPMI Data Access Guidelines](https://www.ppmi-info.org/sites/default/files/docs/PPMI%20Data%20Access%20Guidelines.pdf); [PPMI FAQ](https://www.ppmi-info.org/help-and-resources/faqs)
- PPMI includes **vital signs with supine and standing BP and HR (orthostatic)**. Researchers have used these for orthostatic hypotension work: one poster reports orthostatic vitals for 430 idiopathic PD at baseline. — [medRxiv 2023 OH preprint](https://medrxiv.org/content/10.1101/2023.10.16.23297107v1.full.pdf); [Emory PPMI nOH poster](https://jlucasmckay.bmi.emory.edu/global/cv/resources/2021/ppmi-noh.pdf)
- **I could not verify** whether PPMI releases raw ECG waveforms or ECG-derived HRV. Searches found no PPMI-based HRV paper. Treat PPMI as "orthostatic HR/BP, yes; ECG, unconfirmed". — [search result summary](https://www.ppmi-info.org/sites/default/files/docs/PPMI%20Data%20User%20Guide.pdf)
- **NSRR (sleepdata.org):** a community forum reply suggests SHHS and MrOS have PD diagnosis or medication variables. These cohorts have PSG ECG channels. Access requires an NSRR data request and DUA. Case counts are unverified. — [sleepdata.org forum](https://sleepdata.org/replies/703)
- **Honolulu-Asia Aging Study (not public):** 10-s ECGs from 60 men (10 prevalent PD, 25 prodromal, 25 controls); symbolic ECG features separated prodromal from controls. — [Akbilgic et al. 2020, Sci Rep](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7347531/). A deep-learning follow-up on raw 10-s 12-lead ECG reached external AUC 0.67 for PD 6 months to 5 years ahead. — [Jefferies et al. 2023, Sci Rep](https://www.nature.com/articles/s41598-023-38782-7.pdf)
- **Wearable-ECG case-control (not confirmed public):** Park et al. 2025, *Front Aging Neurosci*, 20 PD and 17 controls, wearable ECG up to 72 h. Several HRV measures were lower in PD, and LF power correlated with tremor severity and cerebellar MRI activity. — [Europe PMC metadata/abstract](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=PMCID:PMC12104211&resultType=core&format=json); [PMC12104211](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12104211/)
- **Zenodo/figshare:** searches found PD datasets with STN LFPs (21 PD), postural sway COP/COM, and tapping/tremor/armdrop recordings (38 PD). **None contain ECG.** — [Zenodo 10078351](https://zenodo.org/record/10078351); [Zenodo 8112964](https://zenodo.org/record/8112964); [figshare 28890050](https://figshare.com/articles/dataset/Dataset_zip/28890050)
- **mPower (Sage Synapse) and Kaggle:** not fetched in this session. **[unverified]**: mPower is smartphone-based (tapping, voice, gait, memory) with no ECG. Kaggle PD sets are mostly the UCI voice features. Neither is known to contain ECG.

### Inferences
- The only fully open, honest PD-related ECG test a student can run today is **RBD versus controls in CAP Sleep** (22 vs 16, PSG ECG). Label it as prodromal-proxy evidence. A secondary option is to compare published PD effect sizes against healthy age-normative data from Autonomic Aging or Fantasia. Neither is a true PD-versus-control ECG test.
- A PD-versus-control ECG analysis on real patients needs supervisor-sponsored access to UK Biobank or NSRR (SHHS/MrOS), or a data request to authors of published studies (Park 2025, HAAS).
- CAP's ECG sampling rate (reported elsewhere as varying by recording) must be read from each EDF header before HRV analysis.

### Gaps
- Exact ECG sampling rates and age distribution in CAP, because they are in EDF headers and a spreadsheet that were not opened.
- Whether PPMI provides ECG waveforms or HRV. Not confirmed; check the PPMI Data Dictionary or email ppmi@michaeljfox.org.
- Number of PD cases with PSG ECG in SHHS/MrOS.
- Current UK Biobank access fees.
- Fantasia and NSR details were not re-verified on landing pages this session.

## Q2. Healthy-control HRV normative reference values by age

### Takeaway
Use Nunan et al. 2010 for pooled adult short-term norms (RMSSD about 42 ± 15 ms) and Voss et al. 2015 (KORA S4, n = 1,906, 5-min supine) for age- and sex-specific values. Better still, compute your own age-binned reference distributions from the open Autonomic Aging dataset (n = 1,121, lead II at 1 kHz), processed with exactly the student's pipeline.

### Cited Findings
- Nunan, Sandercock & Brodie 2010, *PACE* 33(11):1407–1417, doi:10.1111/j.1540-8159.2010.02841.x. They pooled 44 studies with 21,438 participants. Literature short-term HRV values were lower than the 1996 Task Force norms. Disparities were driven by methods, especially RR editing. — [PubMed 20663071](https://pubmed.ncbi.nlm.nih.gov/20663071/); [Oxford ORA](https://ora.ox.ac.uk/objects/uuid:52420db3-d094-4c4d-b79f-fbd521e78997)
- Nunan's RMSSD norm as reproduced in Shaffer & Ginsberg 2017: **42 ms (SD 15), range 19–75 ms, 15 studies.** Not confirmed against the original table. — [Shaffer & Ginsberg 2017, table T6 via search](https://pmc.ncbi.nlm.nih.gov/articles/PMC5624990/table/T6)
- Voss et al. 2015, *PLoS ONE* 10:e0118308. 5-min ECG at 500 Hz (leads II and V2), supine after 5–10 min rest. 1,906 healthy KORA S4 subjects (782 F, 1,124 M), aged 25–74. RMSSD and HF fall with age in both sexes. HF is higher in women at 35–54 y, and the sex difference vanishes above 54. LF/HF is higher in men. SDNN age differences converge from 45–54 y. Respiration and time of day were not controlled. Numeric decade-by-sex tables are 3–10 and S1 (images, not extracted). — [Voss 2015 PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118308)
- A 2025 systematic review on HRV reference values exists (PMC12194801) but was not read due to access block. — [PMC12194801](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12194801/)
- Umetani et al. 1998 (*JACC* 31:593–601; 24-h Holter, 260 healthy subjects aged 10–99) is a classic age/sex norm source. **[unverified in this session]**

### Inferences
- PD patients are typically over 60, which is exactly where Voss reports sex differences disappearing and age gradients flattening. Age matching within about 5 years matters more than sex matching in that range, but report both.
- Published norms differ by protocol (posture, breathing, duration, RR editing), so they are only a sanity check. A valid comparison processes the reference ECGs (Autonomic Aging, Fantasia) through the same R-peak detector, artefact correction and 5-min window as the student device.

### Gaps
- Exact Voss decade-by-sex numbers and Umetani tables were not extracted. Pull them from the PDFs.

## Q3. Study design: hypotheses, power, cross-validation, leakage, multiplicity, matching, pre-registration

### Takeaway
The best meta-analytic effect for short-term RMSSD in PD versus controls is a standardised mean difference of about −0.6 with very high heterogeneity, and the unadjusted pooled estimate is not significant. A two-group test therefore needs about 40–50 subjects per group for 80 % power. A college project cannot recruit that, so it should test hypotheses on public data and use its own device only for validation and a descriptive pilot.

### Cited Findings
- Heimrich et al. 2021, *Brain Sciences* 11(8):959: 47 studies, 2,772 participants. Short-term RMSSD and HF were significantly lower in PD. Heterogeneity was high, and HF showed evidence of publication bias. The authors recommend RMSSD as a reliable parasympathetic marker, measured at a predefined respiratory rate. — [PMC8394422](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8394422/); [PubMed 34439578](https://www.pubmed.gov/34439578/)
- Heimrich Table 2 RMSSD, per search snippet (full text blocked; verify): raw pooled **SMD −0.58 (95 % CI −1.18 to 0.02), p = 0.059, I² = 92 %, 18 studies**; heterogeneity-adjusted **SMD −0.65 (−0.97 to −0.32), p = 0.001, I² = 66 %, 12 studies**. — [Heimrich Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC8394422/table/brainsci-11-00959-t002)
- UK Biobank prospective data suggest the association is non-linear (threshold-like) for RMSSD, so mean-difference tests may understate the signal in a subgroup. — [Wang et al. (PMC12780526)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12780526/)
- Heart-rate recovery after exercise was a more reproducible prodromal marker than resting HRV in UK Biobank, and the authors note that earlier HRV cohort results conflicted. — [Annals of Neurology 2025 (PMC12577668)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12577668/)

### Inferences (design recommendations; sample sizes computed by me, not sourced)
- **Hypotheses (pre-specify one primary):**
  - H1 (primary): ln(RMSSD) from 5-min supine rest is lower in PD (or RBD, in the CAP proxy) than in age- and sex-matched controls; one-sided or two-sided t-test or Mann–Whitney.
  - H2 (secondary): HF power (ln ms²) is lower in PD.
  - H3 (secondary): Δ HR on standing (orthostatic) is attenuated in PD. This uses PPMI vitals if access is obtained.
  - Hdevice: device RMSSD agrees with reference RMSSD within pre-set limits of agreement (see Q4).
- **Power (normal approximation, two-sided α = 0.05, 80 % power, n per group ≈ 15.7/d²):** d = 0.65 needs about 38 per group, d = 0.58 about 47, d = 0.5 about 63 and d = 0.4 about 98. Published effects are likely inflated by publication bias and heterogeneity, so plan conservatively for d ≈ 0.4–0.5. CAP RBD (22 vs 16) has only about 35–45 % power at d = 0.6, so a null result there is inconclusive. Say so in advance and report CIs and effect sizes, not just p-values.
- **Classifier evaluation:** split by subject (GroupKFold or leave-one-subject-out). Never put windows from the same person in both train and test. Fit normalisation, feature selection and hyperparameters inside each training fold only, using nested CV for tuning. With fewer than about 50 subjects, report CV AUC with a bootstrap CI and a label-permutation test. Never treat accuracy on a balanced toy split as evidence.
- **Leakage sources specific to this project:** recording site or device differing by class. For example, CAP RBD and controls may differ in montage or sampling rate, and device-recorded "healthy" data compared against public "PD" data would make the classifier learn the device, not disease. Other sources are time of day, medication (levodopa, beta-blockers, antidepressants), and posture differing by group. Mixing datasets requires a harmonised pipeline: resample to a common rate and use the same detector.
- **Multiple comparisons:** name one primary endpoint. Control secondary HRV metrics with Holm or Benjamini–Hochberg, and note that HRV metrics are strongly correlated.
- **Matching and covariates:** age (within ±5 y), sex, BMI, beta-blockers and other autonomic drugs, diabetes (autonomic neuropathy confounds), mean HR (RMSSD depends on HR), and breathing rate (Heimrich recommends controlled breathing). For PD subjects, record medication state (ON/OFF) and disease duration.
- **Pre-registration:** register hypotheses, primary metric, exclusion rules, RR-editing rules, analysis code and the decision threshold before touching outcome data. For a public dataset, freeze the plan before computing group statistics. OSF is a suitable free venue **[OSF not fetched; general practice]**.

### Gaps
- The Heimrich numbers come from a search snippet; verify them from the full text.
- No PD-specific test–retest reliability data for 5-min RMSSD were gathered.

## Q4. Using the homemade device (AD8232, single lead, 250 Hz, ESP8266) validly, and what claims are allowable

### Takeaway
Split the work into two independent validations. First, validate the device's RR intervals and HRV against a reference ECG on healthy volunteers (agreement study). Second, validate the analysis pipeline's ability to detect group differences on public data (CAP RBD vs controls; healthy age norms). Then the device data may be described as "consistent or inconsistent with published ranges". It must not be claimed to detect, screen for or diagnose Parkinson's disease.

### Cited Findings
- Reference datasets for pipeline checks: Autonomic Aging (lead II at 1000 Hz) can be downsampled to 250 Hz to quantify the sampling-rate effect on RMSSD, and Fantasia is natively about 250 Hz **[unverified]**. — [Autonomic Aging](https://physionet.org/content/autonomic-aging-cardiovascular/1.0.0/); [Fantasia](https://physionet.org/content/fantasia/)
- Voss 2015 recorded 5-min supine ECG at 500 Hz, a template protocol for device recordings. — [Voss 2015](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118308)

### Inferences
- **Device validation protocol:** record healthy adults (n ≈ 15–30) simultaneously on the AD8232 and a reference: a clinical ECG, a validated chest strap such as Polar H10 **[not fetched]**, or a lab ECG. Use 5-min supine rest, 5-min paced breathing at 6/min and 5-min standing. Report R-peak sensitivity and PPV against reference beats, the RR-interval mean bias and Bland–Altman 95 % limits of agreement in ms, and the ICC and Bland–Altman statistics for RMSSD, SDNN and HF. Set acceptable limits beforehand.
- **250 Hz caveat:** 4 ms sampling resolution adds quantisation error that matters most for small RMSSD, which is typical of older adults and PD. Use parabolic or spline interpolation of R-peaks, and test the effect by downsampling Autonomic Aging from 1000 Hz to 250 Hz.
- **Pipeline validation:** develop the pipeline only on healthy data. Freeze it, then run the pre-registered H1 once on CAP RBD vs controls, and on UK Biobank or NSRR if access is obtained.
- **Allowable claims:** "The device measures RR intervals with bias X ms and LoA ±Y ms versus reference"; "Our frozen pipeline reproduces the expected direction of HRV difference in an open RBD cohort (effect size d, 95 % CI)"; "Healthy-volunteer device HRV falls within published age norms".
- **Not allowable:** any diagnostic accuracy for PD from the device; any metric from synthetic or sim data presented as model performance (this matches project rule 6 in CLAUDE.md); any per-participant "PD-like" score returned to a volunteer; generalising RBD-proxy results to PD.

### Gaps
- No published validation of AD8232 RR accuracy against a reference was retrieved in this session.

## Q5. Ethics for a college project recording human ECG

### Takeaway
Recording ECG from people is human-subjects research, even for a class project, if the data are used to answer a research question or are published. Get an institutional ethics or IRB determination before recording anyone, including classmates. Obtain written informed consent, de-identify the data, and never return a "Parkinson's" score to a participant. Public datasets bring their own license or DUA obligations.

### Cited Findings
- Dataset licenses verified this session: Autonomic Aging uses ODC ODbL 1.0, CAP uses ODC-By 1.0, PADS uses CC BY-NC-SA 4.0 (non-commercial, share-alike), and inipdmsa uses ODC-By 1.0. — [Autonomic Aging](https://physionet.org/content/autonomic-aging-cardiovascular/1.0.0/); [CAP](https://physionet.org/content/capslpdb/1.0.0/); [PADS](https://physionet.org/content/parkinsons-disease-smartwatch/1.0.0/); [inipdmsa](https://physionet.org/content/inipdmsa/)
- PPMI requires a signed DUA and committee approval, and publications are subject to PPMI policies. — [PPMI Data Access Guidelines](https://www.ppmi-info.org/sites/default/files/docs/PPMI%20Data%20Access%20Guidelines.pdf)

### Inferences (general research-ethics practice; no institution-specific source fetched)
- Ask the university IRB or ethics committee for a review or exemption determination before data collection. Classroom-only demos sometimes qualify for lighter review, but publishing or presenting results generally does not.
- **Consent form contents:** purpose, the fact that the device is a prototype and not a medical device, no diagnosis or medical feedback given, right to withdraw, data storage and retention, and who sees the data. Also include an incidental-findings plan, for example: if an obvious arrhythmia appears, advise seeing a doctor without interpreting it.
- **Electrical safety:** run the device from a battery only and keep it isolated from mains while electrodes are on a person. Never connect it to a mains-powered laptop over USB during recording (this matches project rule 8 and plan/02_hardware.md §2.6).
- **Data handling:** use subject codes such as S01, keep the code–identity key separate and encrypted, and store age in bands. ECG is biometric health data, which is special-category data under GDPR if the institution is EU or UK based.
- Recruiting PD patients adds vulnerability considerations and normally needs clinical collaborators and full ethics review. This is another reason to rely on public PD data.

### Gaps
- Institution-specific IRB rules and country-specific law (GDPR, HIPAA or local) were not researched. The student must check their own university's policy.
