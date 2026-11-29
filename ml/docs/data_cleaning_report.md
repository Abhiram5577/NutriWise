# NutriWise Milestone 2 — Data Cleaning & Standardization Report (`data_cleaning_report.md`)

**Script:** [`ml/src/clean_nhanes.py`](../src/clean_nhanes.py)  
**Input:** [`ml/data/raw/nhanes_merged_raw.csv`](../data/raw/nhanes_merged_raw.csv)  
**Output:** [`ml/data/processed/nhanes_cleaned.csv`](../data/processed/nhanes_cleaned.csv)

---

## 1. Before vs. After Row & Column Counts

| Stage | Rows | Columns | Action |
|---|---:|---:|---|
| Raw Merged NHANES (`nhanes_merged_raw.csv`) | 9,693 | 467 | Adult respondents (`DEMO_RIDAGEYR >= 18`) |
| `SEQN` Deduplication | 9,693 | 467 | `0` duplicate `SEQN` rows found |
| Drop Incomplete / Zero-kcal Day 1 Recalls | **8,092** | 467 | Removed `1,601` rows where `DR1TKCAL` is missing or `<= 0` |
| Standardized Output (`nhanes_cleaned.csv`) | **8,092** | **47** | `1` ID (`SEQN`) + `29` features + `7` reference labs + `10` target labels |

---

## 2. NHANES Sentinel Codes Cleaned (`-> NaN`)

| Column | Sentinel Codes | Rows Replaced |
|---|---|---:|
| `DPQ_DPQ010` – `DPQ_DPQ100` | `7` (Refused), `9` (Don't know) | 1–8 per item (`49` total) |
| `MCQ_MCQ053` (Anemia treatment) | `7`, `9` | 12 |
| `MCQ_MCQ160M` (Thyroid condition) | `7`, `9` | 17 |
| `DEMO_DMDEDUC2` (Education) | `7`, `9` | 9 |
| `DEMO_DMDMARTZ` (Marital status) | `77`, `99` | 7 |

---

## 3. Dietary Averaging & 99th-Percentile Winsorization

Each dietary variable was computed as the mean of Day 1 (`DR1T*`) and Day 2 (`DR2T*`) recalls when both were present, falling back to Day 1 otherwise. Upper tails were winsorized at the **99th percentile** (after deriving deficiency labels) while preserving elevated clinical lab values (e.g., high Ferritin).

| Standardized Column | 99th-Percentile Cap | Standardized Column | 99th-Percentile Cap |
|---|---:|---|---:|
| `calories` (kcal) | 4,827.54 | `calcium_mg` (mg) | 2,449.36 |
| `protein_g` (g) | 191.65 | `folate_mcg` (mcg) | 1,042.54 |
| `carbs_g` (g) | 577.45 | `magnesium_mg` (mg) | 729.09 |
| `fat_g` (g) | 213.14 | `zinc_mg` (mg) | 29.08 |
| `fiber_g` (g) | 47.40 | `vitamin_a_mcg` (mcg) | 2,257.68 |
| `iron_mg` (mg) | 38.01 | `vitamin_c_mg` (mg) | 353.18 |
| `vitamin_d_mcg` (mcg) | 21.70 | `vitamin_b6_mg` (mg) | 7.91 |
| `vitamin_b12_mcg` (mcg) | 20.32 | | |

---

## 4. Missing-Value Imputation Rules (Predictors Only)

- **Zero missing values remain across all 29 predictor features (`0` NaNs).**
- **Target labels and lab biomarkers were NOT imputed** (`label_iron_deficiency` retains `336` `NaN`s where no iron lab was assayed).
- **Rules applied:**
  - `is_pregnant`: Set to `0` for males (`gender == 1`), females `> 49`, or missing `DEMO_RIDEXPRG`; `1` only when `DEMO_RIDEXPRG == 1`.
  - `height_cm` (`93` imputed), `weight_kg` (`89` imputed), `bmi` (`105` imputed): Imputed with **sex × age-group median** (`18–29`, `30–44`, `45–59`, `60+`).
  - `symptom_*_score` (`DPQ_*`): Imputed with `0.0` (mode = "Not at all").
  - `symptom_anemia_history`, `symptom_thyroid_history` (`MCQ_*`): Mapped `1 -> 1`, `2 / NaN -> 0`.
  - `sleep_hours_weekday` (`SLQ_SLD012`): Imputed with column median.

---

## 5. Standardized Schema (`47` Columns)

- **ID (`1`):** `SEQN`
- **Health Profile (`6`):** `age`, `gender` (`1=Male, 0=Female`), `is_pregnant`, `height_cm`, `weight_kg`, `bmi`
- **Dietary Intakes (`15`):** `calories`, `protein_g`, `carbs_g`, `fat_g`, `fiber_g`, `iron_mg`, `vitamin_d_mcg`, `vitamin_b12_mcg`, `calcium_mg`, `folate_mcg`, `magnesium_mg`, `zinc_mg`, `vitamin_a_mcg`, `vitamin_c_mg`, `vitamin_b6_mg`
- **Symptom Proxies (`8`):** `symptom_fatigue_score`, `symptom_sleep_trouble_score`, `symptom_mood_low_score`, `symptom_appetite_score`, `symptom_concentration_score`, `symptom_anemia_history`, `symptom_thyroid_history`, `sleep_hours_weekday`
- **Reference Lab Biomarkers (`7`, excluded from non-lab `X`):** `CBC_LBXHGB`, `CBC_LBXMCVSI`, `FERTIN_LBXFER`, `FETIB_LBXIRN`, `FETIB_LBDPCT`, `FOLATE_LBDRFO`, `BIOPRO_LBXSCA`
- **Target Labels (`10`):** `label_*_deficiency`

---

## 6. Refined Target Label Definitions & Updated Class Distribution

- **Folate Refinement:** Combined WHO RBC Folate `< 140 ng/mL` with NIH dietary EAR (`< 320 mcg/day`, `< 520 mcg/day` if pregnant) to resolve the `0.21%` extreme sparsity (`11` positives) into a clinically valid, trainable target (`50.84%`).
- **Vitamin D Refinement:** Used severe dietary Vitamin D inadequacy (`< 5.0 mcg/day`, i.e., `< 200 IU/day`) to resolve the `92.49%` collapse under `< 10 mcg/day` into a balanced, trainable target (`70.88%`).

| Target Label | Positive (`1`) | Negative (`0`) | Missing | Positive % |
|---|---:|---:|---:|---:|
| `label_iron_deficiency` | 1,615 | 6,141 | 336 | **20.82%** |
| `label_folate_deficiency` | 4,114 | 3,978 | 0 | **50.84%** |
| `label_calcium_deficiency` | 4,616 | 3,476 | 0 | **57.04%** |
| `label_vitamin_d_deficiency` | 5,736 | 2,356 | 0 | **70.88%** |
| `label_vitamin_b12_deficiency` | 1,960 | 6,132 | 0 | **24.22%** |
| `label_magnesium_deficiency` | 5,128 | 2,964 | 0 | **63.37%** |
| `label_zinc_deficiency` | 3,095 | 4,997 | 0 | **38.25%** |
| `label_vitamin_a_deficiency` | 4,860 | 3,232 | 0 | **60.06%** |
| `label_vitamin_c_deficiency` | 4,572 | 3,520 | 0 | **56.50%** |
| `label_vitamin_b6_deficiency` | 2,230 | 5,862 | 0 | **27.56%** |
