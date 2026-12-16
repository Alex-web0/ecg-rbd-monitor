# Affordability report: a heart-nerve test kit for places without one

**Project:** low-cost single-lead ECG (AD8232 + ESP8266) and open-source software for Ewing's heart-rate tests · University of Mosul, Real-Time Systems Lab, 2026
**Status:** research prototype, not a medical device. Prices are online listings and our own receipts from Dec 2026; they change, and shipping and import duty are extra.

## 1. Summary
- The device costs **about US$18** to build (24,000 IQD, paid in Mosul), or **about US$10–18 in parts** from online sellers. The software is free and open source (MIT).
- A dedicated Ewing test system costs **€7,300 before VAT** [1]. A basic portable 12-lead ECG bought through UNICEF costs **US$707** [2], and it records an ECG but does not run or grade the Ewing tests.
- In low-income countries, total health spending is **about US$43 per person per year** [3]. The kit costs less than half of that. The Ewing system costs the yearly health spending of about 170 people.
- The need is real. In one Ugandan diabetes clinic, **52 % of 299 patients** had heart-nerve damage on Ewing's tests [4]. Africa will have **59.5 million adults with diabetes by 2050**, and **73 % of those today are undiagnosed** [5]. In Greater Accra, Ghana, **no primary-level facility had an ECG**, and only **1 in 3** district hospitals and polyclinics had one [6].
- One sensor and one microcontroller is a deliberate choice. Fewer, cheaper, standard parts can be bought locally, replaced for a few dollars and repaired without a service contract. Most of the engineering is in the software, which is free to copy and adapt.

## 2. The need
| Fact | Figure | Source |
|---|---|---|
| Heart-nerve damage (CAN) in adults with diabetes, Mbarara, Uganda | 52.2 % of 299 (early 29.4 %, definite 20.4 %, severe 2.3 %) | Migisha et al. 2020 [4] |
| Tests used in that study | deep breathing, Valsalva, postural index on standing, BP on standing, handgrip | [4] |
| Adults with diabetes, IDF Africa region | 24.6 million (2024) → 59.5 million (2050), +142 % | IDF Diabetes Atlas 2025 [5] |
| Diabetes undiagnosed, Africa | 72.6 %, the highest of any region | [5] |
| ECG machines, Greater Accra, Ghana (44 facilities) | none at primary level; 1 in 3 secondary facilities | Doku et al. 2023 [6] |
| Medical equipment out of service in developing countries | 38.3 % of 112,040 items (0.8–47 % by country) | Perry & Malkin 2011 [7] |
| Health spending per person, low-income countries | ≈ US$43 a year (high-income: US$3,731) | WHO 2024 [3] |
| International poverty line | US$3.00 per person per day | World Bank 2025 [8] |

Two of the five tests in the Ugandan study, deep breathing and the heart-rate response to standing, are exactly the two this device runs and grades. The other three need a pressure gauge or a blood-pressure cuff (our next step).

## 3. What the device costs
**Table 1.** Bill of materials. "Paid" is our receipts in Mosul (US$1 ≈ 1,310 IQD); "online" is the range of single-unit listings found for each part, before shipping.

| Part | Paid, Mosul (IQD) | Online, single unit (US$) | Source of online price |
|---|---|---|---|
| AD8232 ECG module with 3-lead cable | 8,000 | 4.30–6.85 | eBay listings [9] |
| NodeMCU V3 (ESP8266, CH340) | 6,000 | 1.84–6.79 | eBay listings [10] |
| Electrodes | 5,000 (reusable stickers) | 0.16–0.24 each (50-pack US$7.96–11.79) | McKesson 87-50SG listings [11] |
| Wires, electrode prongs, breadboard | 3,000 | ≈ 2.30 (our price) | – |
| Micro-USB cable | 2,000 | ≈ 1.50 (our price) | – |
| **Total** | **24,000 ≈ US$18** | **≈ US$10–18** | |
| Bluetooth module (optional) | 7,000 | – | – |

**Per test:** three disposable electrodes cost about US$0.48–0.72. Our reusable stickers bring that close to zero.
**Local availability in Africa (examples):** the AD8232 module is listed at ₦12,900–25,000 in Nigeria [12] and KSh 1,353 in Kenya (imported) [13].
**Not included:** the laptop. The platform runs in a web browser on any laptop with Python, including an old one, and the laptop must run on battery while electrodes are on a person.

## 4. What else is available
**Table 2.** What a clinic could buy instead.

| Option | Price | Runs the Ewing heart-rate tests? | Source |
|---|---|---|---|
| **This project** | **≈ US$18 + a laptop** | **Yes: guided, quality-checked and graded; free software** | this report |
| Consumer single-lead ECG (AliveCor KardiaMobile) | ≈ US$79 | No: 30-s rhythm strips on a smartphone | AliveCor store [14] |
| Portable 12-lead ECG with printer (UNICEF Supply Catalogue) | US$707 | No: records the ECG; staff must time and grade the tests by hand | UNICEF [2] |
| Dedicated Ewing test system with ECG module | €7,300 before VAT | Yes | Medica100 listing [1] |
| Autonomic testing system (LD Technology TM-Flow), rental | ≈ US$685 per month | Yes | KWIPPED rental listing [15] |

**Scale against the budget:**

| Option | In years of health spending of one person in a low-income country (US$43) | In days at the US$3.00 poverty line |
|---|---|---|
| This device | 0.4 | 6 |
| UNICEF 12-lead ECG | 16 | 236 |
| Ewing test system (€7,300 ≥ US$7,300) | ≥ 170 | ≥ 2,400 |

## 5. Why "simple" is the strength
| Constraint in low-resource settings | Design choice |
|---|---|
| Equipment budgets of tens of dollars per person | Two mass-market modules, ≈ US$18 in total |
| 38 % of equipment out of service, often for lack of parts or service [7] | Every part is a standard hobby module sold worldwide; a broken part costs a few dollars and is swapped in minutes, with no service contract |
| Few specialists to time and grade the tests | The software guides the patient, rejects noisy recordings and grades against Ewing's limits automatically |
| Unreliable mains power and an amplifier with no isolation | Battery only: laptop on battery, optionally the board on a USB power bank over Bluetooth |
| No internet in many clinics | Runs fully offline; the ESP8266's Wi-Fi is switched off |
| Local languages and locally measured normal values | Open source (MIT): text, thresholds and tests can be changed and redistributed |
| Hard to reproduce someone else's device | 3D build guide and one-click software package: https://ecg-rbd-guide.web.app |

The engineering effort sits in the software: real-time sampling and parsing, filtering, R-peak detection with sub-sample timing, test protocols, quality rules, grading, heartbeat identification and the browser platform. Keeping the hardware minimal is what makes the system cheap to buy, repair and copy.

## 6. Limits of this analysis
- **Not validated or certified.** The device has not been compared with a hospital ECG, and it has no regulatory approval. Using it on patients needs both.
- **Prices move.** Online prices are single listings from Dec 2026, without shipping or import duty, which can double the cost of small parts in some countries.
- **Not like for like.** A 12-lead ECG does far more than our single lead (for example, diagnosing heart attacks). The comparison is only about running the two Ewing heart-rate tests.
- **The laptop is assumed.** A clinic without any computer would need one; a phone app is future work.

## Sources
1. Medica100. Ewing tester, measurer and analyzer system with ECG module, adult version (code 01802): €7,300 excl. VAT (€9,052 incl.). https://medica100.com/en/products/diagnostics-12/urinal-analyzers-188/ewing-tester-measurer-and-analyzer-system-with-ecg-module-installed-form-adult-version-18454-detail
2. UNICEF Supply Catalogue. Electrocardiograph, portable, 12-lead, with printer (S0002062): indicative price US$707. https://supply.unicef.org/s0002062.html
3. World Health Organization. Global spending on health: emerging from the pandemic. Geneva: WHO; 2024.
4. Migisha R, Agaba DC, Katamba G, et al. Prevalence and correlates of cardiovascular autonomic neuropathy among patients with diabetes in Uganda: a hospital-based cross-sectional study. Global Heart 2020;15(1). doi:10.5334/gh.765
5. International Diabetes Federation. IDF Diabetes Atlas, 11th edition. Brussels: IDF; 2025. Africa region. https://diabetesatlas.org/data-by-location/region/africa/
6. Doku A, Tuglo LS, Chilunga F, Edzeame J, Peters RJG, Agyemang C. A multilevel and multicenter assessment of health care system capacity to manage cardiovascular diseases in Africa: a baseline study of the Ghana Heart Initiative. BMC Cardiovasc Disord 2023;23:421. doi:10.1186/s12872-023-03430-5
7. Perry L, Malkin R. Effectiveness of medical equipment donations to improve health systems: how much medical equipment is broken in the developing world? Med Biol Eng Comput 2011;49(7):719–722. doi:10.1007/s11517-011-0786-3
8. World Bank. June 2025 update to global poverty lines (factsheet). https://www.worldbank.org/en/news/factsheet/2025/06/05/june-2025-update-to-global-poverty-lines
9. eBay listings, single-lead AD8232 ECG module kit, US$4.30–6.85, e.g. https://www.ebay.com/itm/404551499423
10. eBay listings, NodeMCU V3 ESP8266 CH340G, US$1.84–6.79, e.g. https://www.ebay.com/p/1678248977
11. McKesson 87-50SG foam snap electrodes, 50 per pack: US$7.96 (Honest Med), US$11.79 (Benco). https://honestmed.com/shop/Medical-Facility/Diagnostic-Instruments-Equipment/ECG-Electrodes/M333250
12. AD8232 module listings, Nigeria: ₦12,900 (Microscale, https://microscale.net/products/ecg-module), ₦25,000 (Jumia, https://www.jumia.com.ng/generic-ad8232-ecg-sensor-kit-420723111.html)
13. AD8232 kit, Kenya: KSh 1,353 (Nairomarket). https://nairomarket.co.ke/products/ecg-ad8232-pulse-heart-ecg-kit-compatible-with-duinofun-dev-boards
14. AliveCor. KardiaMobile, US store, US$79. https://store.alivecor.com/products/kardiamobile
15. KWIPPED. LD Technology TM-Flow autonomic nervous system testing machine, rental from US$684.68/month. https://www.kwipped.com/rentals/product/ld-technology-tm-flow-autonomic-nervous-system-testing-machine/28999
