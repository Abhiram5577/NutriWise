# NutriWise Milestone 2 — Dataset Collection & Understanding (`dataset_analysis.md`)

## 1. Candidate Source Review & Usage Conditions

| Source | Role in Milestone 2 | Access & Usage Conditions |
|---|---|---|
| **CDC NHANES (2017–March 2020 Pre-Pandemic Cycle, `P_*`)** | Primary survey training dataset linking demographics, body measures, 2-day 24h dietary recalls, laboratory biomarkers, and symptom-proxy questionnaires on `SEQN`. | Public domain U.S. government health survey data (CDC/NCHS); free for research and educational ML development without redistribution of PII (de-identified `SEQN`). |
| **CDC NHANES Reference Lab Cycles (`VID_J` 2017–2018, `VITB12_H` 2013–2014)** | Reference biomarker distributions for Serum 25(OH)D and Serum Vitamin B12 (not released in `P_*`). | Public domain CDC/NCHS; cannot be joined to `P_DEMO` on `SEQN` because `SEQN` pools were re-numbered in the 2017–March 2020 combined release. |
| **WHO Clinical Guidelines (2011 / 2020 / 2015)** | Clinical deficiency thresholds for Hemoglobin (anemia), Serum Ferritin (iron depletion), and RBC Folate. | Public clinical reference standards; used strictly for binary target labeling (`0`/`1`), not medical diagnosis. |
| **NIH / National Academies (IOM) DRI & EAR Tables** | Estimated Average Requirement (EAR) dietary cutoffs and serum 25(OH)D thresholds (`< 30` / `< 50 nmol/L`) for micronutrients lacking direct `P_*` serum assays. | Public scientific reference standards. |
| **Clinical Nutrition Literature** | Justification for symptom proxies (fatigue/low energy → Iron/B12/Vit D; sleep & mood → Vit D/Mg/B6; anemia/thyroid history) and non-homeostatic vs. homeostatic serum interpretation (e.g., Serum Calcium). | Academic/clinical reference only; NutriWise outputs risk probabilities, never clinical diagnoses. |

---

## 2. Merged Dataset Summary (`ml/data/raw/nhanes_merged_raw.csv`)

- **Collection Script:** [`ml/src/collect_nhanes.py`](../src/collect_nhanes.py)
- **Adult Cohort Filter:** `DEMO_RIDAGEYR >= 18`
- **Merged Dimensions:** **9,693** unique adult respondents (`SEQN`) × **467** columns

| Prefix | File | Category | Raw Rows | Raw Cols | Matched Adult Rows |
|---|---|---|---:|---:|---:|
| `DEMO` | `P_DEMO.xpt` | Demographics | 15,560 | 29 | **9,693** |
| `BMX` | `P_BMX.xpt` | Body Measures | 14,300 | 22 | 8,965 |
| `DR1TOT` | `P_DR1TOT.xpt` | Dietary Intake (Day 1) | 14,300 | 168 | 8,965 |
| `DR2TOT` | `P_DR2TOT.xpt` | Dietary Intake (Day 2) | 14,300 | 85 | 8,965 |
| `CBC` | `P_CBC.xpt` | Lab: Complete Blood Count | 13,772 | 22 | 8,965 |
| `FERTIN` | `P_FERTIN.xpt` | Lab: Ferritin | 11,983 | 3 | 8,965 |
| `FETIB` | `P_FETIB.xpt` | Lab: Iron & TIBC | 10,409 | 9 | 8,965 |
| `FOLATE` | `P_FOLATE.xpt` | Lab: RBC Folate | 8,386 | 4 | 5,630 |
| `BIOPRO` | `P_BIOPRO.xpt` | Lab: Biochemistry Profile | 10,409 | 41 | 8,965 |
| `DPQ` | `P_DPQ.xpt` | Questionnaire: Depression Screener | 8,965 | 11 | 8,965 |
| `MCQ` | `P_MCQ.xpt` | Questionnaire: Medical Conditions | 14,986 | 63 | 9,693 |
| `SLQ` | `P_SLQ.xpt` | Questionnaire: Sleep Disorders | 10,195 | 11 | 9,693 |

---

## 3. NHANES Variable Dictionary & Units

### 3.1 Health Profile Features (`DEMO_`, `BMX_`)
| Variable | Description | Unit / Encoding |
|---|---|---|
| `DEMO_RIDAGEYR` | Age at screening | Years (`18–80+`) |
| `DEMO_RIAGENDR` | Biological sex | `1` = Male, `2` = Female |
| `DEMO_RIDEXPRG` | Pregnancy status at exam | `1` = Pregnant, `2` = Not pregnant |
| `BMX_BMXWT` | Body weight | kg |
| `BMX_BMXHT` | Standing height | cm |
| `BMX_BMXBMI` | Body Mass Index | kg/m² |

### 3.2 Dietary Intake Features (`DR1TOT_`, `DR2TOT_`)
24-hour dietary recall totals from Day 1 (`DR1T*`) and Day 2 (`DR2T*`), averaged per respondent when both days are available:
- **Macronutrients:** `DR1TKCAL` (kcal), `DR1TPROT` (g), `DR1TCARB` (g), `DR1TTFAT` (g), `DR1TFIBE` (g).
- **10 Target Micronutrients:**
  - `DR1TIRON` / `DR2TIRON`: Iron (**mg**)
  - `DR1TVD` / `DR2TVD`: Vitamin D (**mcg**)
  - `DR1TVB12` / `DR2TVB12`: Vitamin B12 (**mcg**)
  - `DR1TCALC` / `DR2TCALC`: Calcium (**mg**)
  - `DR1TFOLA` / `DR2TFOLA`: Total Folate (**mcg**)
  - `DR1TMAGN` / `DR2TMAGN`: Magnesium (**mg**)
  - `DR1TZINC` / `DR2TZINC`: Zinc (**mg**)
  - `DR1TVARA` / `DR2TVARA`: Vitamin A (**mcg RAE**)
  - `DR1TVC` / `DR2TVC`: Vitamin C (**mg**)
  - `DR1TVB6` / `DR2TVB6`: Vitamin B6 (**mg**)

### 3.3 Symptom Proxy Features (`DPQ_`, `MCQ_`, `SLQ_`)
| Variable | Description | Scale / Values |
|---|---|---|
| `DPQ_DPQ040` | Feeling tired or having little energy (fatigue proxy) | `0` = Not at all, `1` = Several days, `2` = >Half the days, `3` = Nearly every day |
| `DPQ_DPQ030` | Trouble sleeping or sleeping too much | `0–3` |
| `DPQ_DPQ020` | Feeling down, depressed, or hopeless (mood proxy) | `0–3` |
| `DPQ_DPQ050` | Poor appetite or overeating | `0–3` |
| `DPQ_DPQ070` | Trouble concentrating | `0–3` |
| `SLQ_SLD012` | Usual weekday sleep duration | Hours |
| `MCQ_MCQ053` | Taking treatment for anemia in past 3 months | `1` = Yes, `2` = No |
| `MCQ_MCQ160M` | Ever told you had a thyroid problem | `1` = Yes, `2` = No |

### 3.4 Laboratory Biomarkers (`CBC_`, `FERTIN_`, `FETIB_`, `FOLATE_`, `BIOPRO_`)
| Variable | Biomarker | Unit |
|---|---|---|
| `CBC_LBXHGB` | Hemoglobin | g/dL |
| `CBC_LBXMCVSI` | Mean Cell Volume (MCV) | fL |
| `FERTIN_LBXFER` | Serum Ferritin | ng/mL |
| `FETIB_LBXIRN` | Serum Iron | mcg/dL |
| `FETIB_LBDPCT` | Transferrin Saturation (TSAT) | % |
| `FOLATE_LBDRFO` | RBC Folate | ng/mL |
| `BIOPRO_LBXSCA` | Total Serum Calcium | mg/dL |

---

## 4. Binary Deficiency Labeling & Class Prevalence (`0`/`1`)

Labels are set to `1` (deficient / at-risk), `0` (adequate), or `NaN` (if all underlying source measurements for that nutrient are missing).

| Target Column | Label Basis | WHO / NIH Threshold | Positive (`1`) | Evaluated (`n`) | Prevalence |
|---|---|---|---:|---:|---:|
| `label_iron_deficiency` | **Lab Biomarkers** (`CBC`, `FERTIN`, `FETIB`) | Hgb `< 13.0` (M) / `< 12.0` (F) / `< 11.0` (Preg) g/dL OR Ferritin `< 15.0` ng/mL OR TSAT `< 16.0%` | 1,823 | 8,515 | **21.41%** |
| `label_folate_deficiency` | **Lab Biomarker** (`FOLATE`) | RBC Folate `< 140.0` ng/mL (WHO) | 11 | 5,289 | **0.21%** |
| `label_calcium_deficiency` | **Lab + Dietary EAR** (`BIOPRO` + `DR1/2TOT`) | Serum Ca `< 8.5` mg/dL OR Intake `< 800` mg/d (`< 1000` F 51+ / M 71+) | 4,628 | 8,824 | **52.45%** |
| `label_vitamin_d_deficiency` | **Dietary EAR** (`DR1/2TOT`)* | Intake `< 10.0` mcg/day (NIH EAR; `P_VID` unavailable in `P_*`) | 7,484 | 8,092 | **92.49%** |
| `label_vitamin_b12_deficiency` | **Dietary EAR + MCV Proxy** (`DR1/2TOT` + `CBC`)* | Intake `< 2.0` mcg/day (`< 2.2` Preg) OR `MCV > 100.0` fL | 1,970 | 8,850 | **22.26%** |
| `label_magnesium_deficiency` | **Dietary EAR** (`DR1/2TOT`) | Intake `< 330/350` mg/d (M 18–30/31+) or `< 255/265` mg/d (F 18–30/31+) | 5,128 | 8,092 | **63.37%** |
| `label_zinc_deficiency` | **Dietary EAR** (`DR1/2TOT`) | Intake `< 9.4` mg/d (M) / `< 6.8` mg/d (F) / `< 9.5` mg/d (Preg) | 3,095 | 8,092 | **38.25%** |
| `label_vitamin_a_deficiency` | **Dietary EAR** (`DR1/2TOT`) | Intake `< 625` mcg RAE/d (M) / `< 500` (F) / `< 550` (Preg) | 4,860 | 8,092 | **60.06%** |
| `label_vitamin_c_deficiency` | **Dietary EAR** (`DR1/2TOT`) | Intake `< 75` mg/d (M) / `< 60` (F) / `< 70` (Preg) | 4,572 | 8,092 | **56.50%** |
| `label_vitamin_b6_deficiency` | **Dietary EAR** (`DR1/2TOT`) | Intake `< 1.1` mg/d (18–50) / `< 1.4` (M 51+) / `< 1.3` (F 51+) / `< 1.6` (Preg) | 2,230 | 8,092 | **27.56%** |

*\*Standalone Reference Lab Cycles (not joined to `P_DEMO` due to disjoint `SEQN`s):*
- **`VID_J.xpt` (2017–2018 Serum 25(OH)D, `n = 7,409`):** `550` deficient `< 30 nmol/L` (**7.42%**); `2,090` insufficient `< 50 nmol/L` (**28.21%**).
- **`VITB12_H.xpt` (2013–2014 Serum B12, `n = 5,447`):** `110` deficient `< 200 pg/mL` (**2.02%**); `595` borderline `< 300 pg/mL` (**10.92%**).

---

## 5. Architectural Separation: Milestone 1 vs. Milestone 2

| Layer | Milestone 1 (Food Composition & User Logging) | Milestone 2 (Deficiency Risk ML Pipeline) |
|---|---|---|
| **Data Source** | **USDA FoodData Central API** (`food_items` PostgreSQL cache) | **CDC NHANES** (`ml/data/raw/nhanes_merged_raw.csv`) |
| **Purpose** | Lookup per-100g food nutrients and scale user daily `food_diary_entries` | Train & validate supervised ML models predicting micronutrient deficiency risk |
| **Runtime Interaction** | Backend aggregates user's daily `food_diary_entries`, `health_profiles`, and `symptoms` into a feature vector | Trained ML models score that feature vector and return risk probabilities + SHAP explanations |

**Strict Isolation Rule:** USDA `food_items` is never used as training rows for NHANES models, and NHANES survey rows are never inserted into the PostgreSQL `food_items` or `food_diary_entries` tables.

---

## 6. Dataset Limitations & Assumptions

1. **Population Differences:** NHANES reflects a U.S. non-institutionalized population, which may differ in baseline diet, sun exposure, and fortification from non-U.S. users.
2. **2-Day Dietary Recall Variance:** `DR1TOT` and `DR2TOT` capture 1–2 days of self-reported intake, which can overstate extreme low-intake prevalence compared to habitual intake (and excludes dietary supplement intake `DSQTOT`).
3. **Cross-Sectional Design:** NHANES is cross-sectional; associations between diet/symptoms and biomarkers cannot establish causality or longitudinal progression.
4. **Lab-Backed vs. EAR-Backed Labels:** Iron and Folate labels are backed directly by blood biomarkers (`CBC`, `FERTIN`, `FETIB`, `FOLATE`); Calcium combines serum calcium with EAR; Vitamin D (in `P_*`), Vitamin B12 (in `P_*`), Magnesium, Zinc, Vitamin A, Vitamin C, and Vitamin B6 rely primarily on NIH EAR intake cutoffs (plus MCV for B12) because `P_VID` and `P_VITB12` were not released in `P_*`.
5. **Class Imbalance:** RBC Folate deficiency is very rare in fortified U.S. diets (**0.21%**, `11/5,289`), while Vitamin D dietary EAR inadequacy is very high (**92.49%**), requiring careful class-weighting/stratification or threshold calibration during model training.
