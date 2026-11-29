# NutriWise Milestone 2 — Exploratory Data Analysis (`eda_report.md`)

**Script:** [`ml/src/eda.py`](../src/eda.py)  
**Input Dataset:** [`ml/data/raw/nhanes_merged_raw.csv`](../data/raw/nhanes_merged_raw.csv)  
**Visualizations:** [`ml/docs/eda_charts/`](./eda_charts/)

---

## 1. Dataset Dimensions, Types & Integrity

- **Shape:** **9,693 rows** × **467 columns** (all adults `DEMO_RIDAGEYR >= 18`)
- **Duplicate `SEQN` IDs:** **0** (every row is a unique respondent)
- **Data Types:** `462` `float64`, `4` `str` (byte-decoded NHANES string codes), `1` `int64` (`SEQN`)

---

## 2. Missing-Value Audit Across Feature Groups

| Feature Group | Columns Checked | Avg Missingness | Max Missingness | Primary Driver of Missingness |
|---|---:|---:|---:|---|
| **Health Profile** (`DEMO_`, `BMX_`) | 6 | 18.04% | **80.67%** (`DEMO_RIDEXPRG`) | `RIDEXPRG` is only asked of females aged 20–44; `BMX` is missing in ~7.5–9% who did not complete MEC exam. |
| **Dietary Intake (Day 1)** (`DR1TOT_`) | 15 | 16.52% | 16.52% | `1,601` adults did not complete a valid Day 1 dietary recall (`n = 8,092` valid). |
| **Dietary Intake (Day 2)** (`DR2TOT_`) | 11 | 28.19% | 28.19% | Day 2 recall has lower completion (`~71.8%`) than Day 1 (`~83.5%`). |
| **Symptom Proxies** (`DPQ_`, `MCQ_`, `SLQ_`) | 8 | 9.66% | 14.33% | `DPQ` depression screener administered during MEC exam (`~14.3%` missing); `MCQ` & `SLQ` have `< 1.5%` missingness. |
| **Laboratory Biomarkers** (`CBC_`, `FERTIN_`, `FETIB_`, `FOLATE_`, `BIOPRO_`) | 7 | 18.29% | **45.43%** (`FOLATE_LBDRFO`) | `FOLATE` was assayed on a ~55% subsample (`n = 5,289`); other blood panels have `~12–15%` missingness. |

![Missing Values Audit](./eda_charts/missing_values_audit.png)

---

## 3. Target-Label Distributions & Class Balance

| Target Label | Positive (`1`) | Negative (`0`) | Missing Target | Positive Rate | Balance Flag |
|---|---:|---:|---:|---:|---|
| `label_iron_deficiency` | 1,823 | 6,692 | 1,178 (12.15%) | **21.41%** | Moderate Imbalance |
| `label_folate_deficiency` | 11 | 5,278 | 4,404 (45.43%) | **0.21%** | **Severe Imbalance** |
| `label_calcium_deficiency` | 4,628 | 4,196 | 869 (8.97%) | **52.45%** | Balanced |
| `label_vitamin_d_deficiency` | 7,484 | 608 | 1,601 (16.52%) | **92.49%** | **Severe Imbalance** |
| `label_vitamin_b12_deficiency` | 1,970 | 6,880 | 843 (8.70%) | **22.26%** | Moderate Imbalance |
| `label_magnesium_deficiency` | 5,128 | 2,964 | 1,601 (16.52%) | **63.37%** | Balanced |
| `label_zinc_deficiency` | 3,095 | 4,997 | 1,601 (16.52%) | **38.25%** | Balanced |
| `label_vitamin_a_deficiency` | 4,860 | 3,232 | 1,601 (16.52%) | **60.06%** | Balanced |
| `label_vitamin_c_deficiency` | 4,572 | 3,520 | 1,601 (16.52%) | **56.50%** | Balanced |
| `label_vitamin_b6_deficiency` | 2,230 | 5,862 | 1,601 (16.52%) | **27.56%** | Balanced |

### Key Class-Imbalance Observations
- **Folate (`0.21%`, `11` positives):** Too few positive cases in fortified U.S. NHANES diets for reliable supervised classification (`XGBoost`/`RandomForest` will overfit 11 samples). Should either be excluded from binary ML training or handled with clinical rule-based fallback / oversampling caveat.
- **Vitamin D (`92.49%`, `7,484` positives vs. `608` negatives):** Extremely high positive rate under the `< 10 mcg/day` dietary EAR because natural food sources rarely meet 10 mcg/day without supplements/sunlight. Requires `scale_pos_weight` / class weighting and probability calibration.
- **Iron (`21.41%`) & Vitamin B12 (`22.26%`):** Moderate ~1:3.6 imbalance — well-suited for `class_weight="balanced"` or `scale_pos_weight`.

![Target Label Prevalence](./eda_charts/target_label_prevalence.png)

---

## 4. Summary Statistics (Dietary, Lab & Symptom Variables)

| Variable | Count | Mean | Median | Std | Min | Max | IQR |
|---|---:|---:|---:|---:|---:|---:|---:|
| `DR1TOT_DR1TKCAL` (kcal) | 8,092 | 2,120.6 | 1,957.0 | 1,021.9 | 0.0 | 12,501.0 | 1,213.3 |
| `DR1TOT_DR1TIRON` (mg) | 8,092 | 13.50 | 11.88 | 8.23 | 0.0 | 111.04 | 8.63 |
| `DR1TOT_DR1TVD` (mcg) | 8,092 | 4.32 | 2.90 | 5.53 | 0.0 | 105.70 | 4.50 |
| `DR1TOT_DR1TVB12` (mcg) | 8,092 | 4.57 | 3.29 | 6.25 | 0.0 | 248.71 | 3.79 |
| `DR1TOT_DR1TCALC` (mg) | 8,092 | 900.8 | 789.0 | 570.4 | 0.0 | 6,495.0 | 639.3 |
| `DR1TOT_DR1TMAGN` (mg) | 8,092 | 290.3 | 261.0 | 151.5 | 0.0 | 1,506.0 | 172.0 |
| `CBC_LBXHGB` (g/dL) | 8,510 | 13.96 | 14.00 | 1.57 | 5.4 | 19.9 | 2.00 |
| `FERTIN_LBXFER` (ng/mL) | 8,360 | 155.7 | 106.0 | 188.3 | 1.04 | 5,190.0 | 147.0 |
| `FETIB_LBDPCT` (TSAT %) | 8,233 | 26.93 | 26.00 | 11.61 | 2.0 | 92.0 | 14.00 |
| `FOLATE_LBDRFO` (ng/mL) | 5,289 | 512.1 | 459.0 | 229.0 | 50.3 | 2,590.0 | 243.0 |
| `BIOPRO_LBXSCA` (mg/dL) | 8,255 | 9.27 | 9.30 | 0.38 | 6.4 | 12.3 | 0.50 |

![Dietary Nutrient Distributions](./eda_charts/dietary_nutrient_distributions.png)
![Lab Biomarker Distributions](./eda_charts/lab_biomarker_distributions.png)
![Correlation Matrix](./eda_charts/feature_target_correlation_matrix.png)

---

## 5. Detected Invalid Values & Outliers

1. **NHANES Sentinel Codes (`7`/`9` = Refused / Don't Know; `77`/`99`):**
   - `DPQ_DPQ020`–`DPQ070`: `5–8` records per item coded as `7` or `9` (valid scale is `0–3`).
   - `MCQ_MCQ053` (`22` records = `9`) and `MCQ_MCQ160M` (`20` records = `7`/`9`; valid scale is `1`/`2`).
   - `DEMO_DMDEDUC2` (`15` records = `7`/`9`) and `DEMO_DMDMARTZ` (`10` records = `77`/`99`).
2. **Negative Values:** `0` negative values across all checked dietary, anthropometric, and lab columns.
3. **Extreme Skew & `3×IQR` Outliers:**
   - **Dietary Recalls:** Right-skewed with extreme upper tail (`DR1TKCAL` max `12,501 kcal`, `DR1TVB12` max `248.71 mcg`, `DR1TVC` max `1,977.4 mg`, `DR1TVD` `190` values above `3×IQR` fence `19.1 mcg`). Also contains `0.0` kcal/nutrient recalls (fasting or incomplete recalls).
   - **Anthropometrics:** `BMX_BMXBMI` has `35` values above `60.3` (max `92.3`).
   - **Labs:** `FERTIN_LBXFER` has `183` values above `638.1 ng/mL` (max `5,190.0`, inflammation/iron overload).

---

## 6. Concrete Data-Cleaning Rules for the Next Step

1. **Replace NHANES Sentinel Codes with `NaN`:** Convert `7`/`9` (in `DPQ_*`, `MCQ_*`, `DEMO_DMDEDUC2`) and `77`/`99` (in `SLQ_SLD012`, `DEMO_DMDMARTZ`) to `NaN` before imputation/encoding.
2. **Handle `DEMO_RIDEXPRG` Structural Missingness:** Impute missing pregnancy status as `0` (not pregnant) for males (`DEMO_RIAGENDR == 1`) and females outside reproductive age (`> 44`), rather than dropping 80.7% of rows.
3. **Dietary Recall Quality & Winsorization:** Filter or flag `DR1TKCAL < 300` or `> 6,500 kcal` implausible recalls, average Day 1 + Day 2 where both exist, and winsorize/clip extreme dietary features at the 99th percentile (or use `log1p` transforms) for linear/tree stability.
4. **Strict Target-Row Filtering Per Nutrient:** Train each nutrient model only on rows where its `label_<nutrient>_deficiency` is non-null, and **drop all lab biomarker columns (`CBC_`, `FERTIN_`, `FETIB_`, `FOLATE_`, `BIOPRO_`)** from the non-lab `X` feature matrix to prevent data leakage.
5. **Imbalance Strategy:** Apply `class_weight="balanced"` / `scale_pos_weight` for Iron, B12, and Vitamin D, and evaluate whether Folate (`n = 11` positives) should use rule-based/clinical screening instead of ML classification.
