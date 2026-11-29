# NutriWise Milestone 2 — Feature Dictionary & Preprocessing Spec (`feature_dictionary.md`)

**Script:** [`ml/src/feature_engineering.py`](../src/feature_engineering.py)  
**Inputs:** [`ml/data/processed/nhanes_cleaned.csv`](../data/processed/nhanes_cleaned.csv)  
**Outputs:**
- [`ml/data/processed/train.csv`](../data/processed/train.csv) (**5,664** rows × **69** cols: `SEQN` + `58` features + `10` targets)
- [`ml/data/processed/val.csv`](../data/processed/val.csv) (**1,214** rows × **69** cols)
- [`ml/data/processed/test.csv`](../data/processed/test.csv) (**1,214** rows × **69** cols)
- [`ml/data/artifacts/preprocessor.joblib`](../data/artifacts/preprocessor.joblib) (`ColumnTransformer`: `StandardScaler` on 52 continuous features, `passthrough` on 6 binary features, fit strictly on `train`)
- [`ml/data/artifacts/feature_schema.json`](../data/artifacts/feature_schema.json)

---

## 1. Zero-Leakage Guarantee

All 7 reference laboratory columns (`CBC_LBXHGB`, `CBC_LBXMCVSI`, `FERTIN_LBXFER`, `FETIB_LBXIRN`, `FETIB_LBDPCT`, `FOLATE_LBDRFO`, `BIOPRO_LBXSCA`) are **strictly excluded** from `X`. Models predict baseline deficiency risk solely from **Health Profile + Dietary Intake + Symptoms**, reserving lab biomarkers for downstream Bayesian updating.

---

## 2. Complete Feature Dictionary (`58` Features)

### 2.1 Health Profile Features (`6`)
| Feature | Type | Definition / Unit | NutriWise PostgreSQL Mapping |
|---|---|---|---|
| `age` | Continuous (scaled) | Respondent age in years (`18–80+`) | `HealthProfile.age` |
| `height_cm` | Continuous (scaled) | Standing height (`cm`) | `HealthProfile.height_cm` |
| `weight_kg` | Continuous (scaled) | Body weight (`kg`) | `HealthProfile.weight_kg` |
| `bmi` | Continuous (scaled) | Body Mass Index (`kg/m²`) | Computed `weight_kg / (height_cm/100)^2` |
| `gender` | Binary (`0`/`1`) | `1` = Male, `0` = Female | `HealthProfile.gender` |
| `is_pregnant` | Binary (`0`/`1`) | `1` = Pregnant, `0` = Not pregnant | `HealthProfile.pregnancy_status` |

### 2.2 Raw 2-Day Averaged Dietary Features (`15`, Continuous, Scaled)
| Feature | Unit | NutriWise PostgreSQL Mapping |
|---|---|---|
| `calories` | kcal/day | Sum of daily `FoodDiaryEntry.calories` |
| `protein_g` | g/day | Sum of daily `FoodDiaryEntry.protein_g` |
| `carbs_g` | g/day | Sum of daily `FoodDiaryEntry.carbs_g` |
| `fat_g` | g/day | Sum of daily `FoodDiaryEntry.fat_g` |
| `fiber_g` | g/day | Sum of daily `FoodDiaryEntry.fiber_g` |
| `iron_mg` | mg/day | Sum of daily `FoodDiaryEntry.iron_mg` |
| `vitamin_d_mcg` | mcg/day | Sum of daily `FoodDiaryEntry.vitamin_d_mcg` |
| `vitamin_b12_mcg` | mcg/day | Sum of daily `FoodDiaryEntry.vitamin_b12_mcg` |
| `calcium_mg` | mg/day | Sum of daily `FoodDiaryEntry.calcium_mg` |
| `folate_mcg` | mcg/day | Sum of daily `FoodDiaryEntry.folate_mcg` |
| `magnesium_mg` | mg/day | Daily magnesium intake (`mg`) |
| `zinc_mg` | mg/day | Daily zinc intake (`mg`) |
| `vitamin_a_mcg` | mcg RAE/day | Sum of daily `FoodDiaryEntry.vitamin_a_mcg` |
| `vitamin_c_mg` | mg/day | Sum of daily `FoodDiaryEntry.vitamin_c_mg` |
| `vitamin_b6_mg` | mg/day | Daily vitamin B6 intake (`mg`) |

### 2.3 Engineered Sex/Age/Pregnancy-Adjusted RDA Adequacy Ratios (`10`, Continuous, Scaled)
Formula: `intake / RDA(age, gender, is_pregnant)` (stored in `feature_schema.json`):
- `iron_rda_ratio` (`8 / 18 / 27 mg`)
- `vitamin_d_rda_ratio` (`15 / 20 mcg`)
- `vitamin_b12_rda_ratio` (`2.4 / 2.6 mcg`)
- `calcium_rda_ratio` (`1000 / 1200 mg`)
- `folate_rda_ratio` (`400 / 600 mcg`)
- `magnesium_rda_ratio` (`310–420 mg`)
- `zinc_rda_ratio` (`8 / 11 mg`)
- `vitamin_a_rda_ratio` (`700 / 770 / 900 mcg`)
- `vitamin_c_rda_ratio` (`75 / 85 / 90 mg`)
- `vitamin_b6_rda_ratio` (`1.3 / 1.5 / 1.7 / 1.9 mg`)

### 2.4 Engineered Nutrient Density per 1,000 kcal (`12`, Continuous, Scaled)
Formula: `nutrient_intake / max(calories / 1000.0, 0.1)`:
- `protein_per_1000kcal`, `fiber_per_1000kcal`, `iron_per_1000kcal`, `calcium_per_1000kcal`, `vitamin_d_per_1000kcal`, `vitamin_b12_per_1000kcal`, `folate_per_1000kcal`, `magnesium_per_1000kcal`, `zinc_per_1000kcal`, `vitamin_a_per_1000kcal`, `vitamin_c_per_1000kcal`, `vitamin_b6_per_1000kcal`.

### 2.5 Engineered Nutrient Interaction Ratios (`3`, Continuous, Scaled)
| Feature | Formula | Clinical Rationale |
|---|---|---|
| `vitamin_c_to_iron_ratio` | `vitamin_c_mg / max(iron_mg, 0.1)` | Vitamin C enhances non-heme iron absorption |
| `calcium_to_magnesium_ratio` | `calcium_mg / max(magnesium_mg, 1.0)` | Competitive absorption balance between Ca and Mg |
| `protein_per_kg` | `protein_g / max(weight_kg, 30.0)` | Body-weight-normalized protein adequacy |

### 2.6 Symptom & Sleep Features (`12`: `8` Raw + `4` Engineered)
| Feature | Type | Definition / Scale | NutriWise Mapping |
|---|---|---|---|
| `symptom_fatigue_score` | Continuous (scaled) | `0–3` severity | `Symptom` (`fatigue` severity) |
| `symptom_sleep_trouble_score` | Continuous (scaled) | `0–3` severity | `Symptom` (`insomnia` / `sleep`) |
| `symptom_mood_low_score` | Continuous (scaled) | `0–3` severity | `Symptom` (`mood_changes` / `low_mood`) |
| `symptom_appetite_score` | Continuous (scaled) | `0–3` severity | `Symptom` (`appetite_loss`) |
| `symptom_concentration_score` | Continuous (scaled) | `0–3` severity | `Symptom` (`brain_fog` / `concentration`) |
| `sleep_hours_weekday` | Continuous (scaled) | Usual sleep hours/night | `HealthProfile` / sleep log |
| `symptom_total_burden` | Continuous (scaled) | Sum of 5 symptom scores (`0–15`) | Aggregated daily symptom severity |
| `symptom_mean_severity` | Continuous (scaled) | Mean of 5 symptom scores (`0.0–3.0`) | Mean active symptom severity |
| `symptom_anemia_history` | Binary (`0`/`1`) | `1` = Prior anemia treatment | `HealthProfile` / medical history |
| `symptom_thyroid_history` | Binary (`0`/`1`) | `1` = Prior thyroid condition | `HealthProfile` / medical history |
| `symptom_fatigue_flag` | Binary (`0`/`1`) | `1` if `symptom_fatigue_score >= 2` | Moderate/severe fatigue flag |
| `sleep_deficit_flag` | Binary (`0`/`1`) | `1` if `sleep_hours_weekday < 7.0` | Short sleep indicator |

---

## 3. Target Labels (`10`) & Split Sizes

- **Targets:** `label_iron_deficiency`, `label_folate_deficiency`, `label_calcium_deficiency`, `label_vitamin_d_deficiency`, `label_vitamin_b12_deficiency`, `label_magnesium_deficiency`, `label_zinc_deficiency`, `label_vitamin_a_deficiency`, `label_vitamin_c_deficiency`, `label_vitamin_b6_deficiency`.
- **Stratified Split (`random_state=42`):**
  - `train.csv`: **5,664** rows (70.0%)
  - `val.csv`: **1,214** rows (15.0%)
  - `test.csv`: **1,214** rows (15.0%)
  - **Total:** **8,092** rows (`0` NaNs in `X`, `0` lab columns in `X`).
