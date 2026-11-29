# NutriWise Milestone 2 — Model Comparison & Final Model Selection (`model_comparison_report.md`)

**Script:** [`ml/src/compare_models.py`](../src/compare_models.py)  
**Winning Model Bundle:** [`ml/models/xgb_final.joblib`](../models/xgb_final.joblib) (`3.24 MB` vs. `53.05 MB` RF baseline)  
**Metrics Artifact:** [`ml/data/artifacts/model_comparison_metrics.json`](../data/artifacts/model_comparison_metrics.json)

---

## 1. Side-by-Side Validation Comparison (`val.csv`: Random Forest vs. Tuned Calibrated XGBoost)

| Target Micronutrient | RF Prec | RF Rec | RF F1 | RF AUC | RF Brier | XGB Thresh | XGB Prec | XGB Rec | XGB F1 | XGB AUC | XGB Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Iron** | 0.4414 | 0.2645 | 0.3307 | 0.7269 | 0.1601 | 0.21 | 0.3320 | **0.6860** | **0.4474** | 0.7087 | **0.1494** |
| **Folate** | 1.0000 | 0.9983 | 0.9992 | 0.9997 | 0.0022 | 0.34 | 0.9983 | 0.9983 | 0.9983 | **0.9998** | **0.0021** |
| **Calcium** | 0.9985 | 0.9791 | 0.9887 | 0.9943 | 0.0134 | 0.49 | 0.9985 | **0.9881** | **0.9933** | **0.9947** | **0.0076** |
| **Vitamin D** | 1.0000 | 0.9988 | 0.9994 | 0.9999 | 0.0021 | 0.15 | 1.0000 | 0.9988 | 0.9994 | **1.0000** | **0.0008** |
| **Vitamin B12** | 1.0000 | 0.9626 | 0.9809 | 0.9839 | 0.0108 | 0.30 | 1.0000 | 0.9626 | 0.9809 | **0.9875** | **0.0095** |
| **Magnesium** | 0.9960 | 0.9947 | 0.9953 | 0.9999 | 0.0069 | 0.75 | **1.0000** | **0.9973** | **0.9987** | **1.0000** | **0.0019** |
| **Zinc** | 0.9957 | 0.9978 | 0.9968 | 1.0000 | 0.0045 | 0.19 | **0.9978** | 0.9957 | 0.9968 | 1.0000 | **0.0022** |
| **Vitamin A** | 1.0000 | 0.9986 | 0.9993 | 1.0000 | 0.0031 | 0.15 | 1.0000 | 0.9986 | 0.9993 | 1.0000 | **0.0008** |
| **Vitamin C** | 0.9970 | 0.9926 | 0.9948 | 1.0000 | 0.0043 | 0.41 | **1.0000** | **1.0000** | **1.0000** | 1.0000 | **0.0001** |
| **Vitamin B6** | 0.9903 | 0.9903 | 0.9903 | 0.9999 | 0.0066 | 0.48 | **1.0000** | 0.9903 | **0.9951** | **1.0000** | **0.0022** |
| **Macro Average** | **0.9419** | **0.9177** | **0.9275** | **0.9704** | **0.0214** | — | **0.9327** | **0.9616** | **0.9409** | **0.9691** | **0.0177** |

---

## 2. False Positive / False Negative Error Analysis

1. **Iron (`label_iron_deficiency`, pure lab-derived target):**
   - **RF Baseline:** `TN=841, FP=81, FN=178, TP=64` (`Recall = 26.45%`) — missed `178` of `242` true iron-deficient adults.
   - **Calibrated XGBoost (`threshold=0.21`):** `TN=588, FP=334, FN=76, TP=166` (`Recall = 68.60%`, `F1 = 0.4474`) — cut missed iron deficiencies by **57.3%** (`178 -> 76` FN) and improved probability calibration (`Brier 0.1601 -> 0.1494`). Because NutriWise acts as an early screening tool (recommending confirmatory blood tests rather than prescribing medication), higher recall with calibrated risk probabilities is clinically preferable.
2. **Calcium (`label_calcium_deficiency`):**
   - XGBoost reduced false negatives from `14` (RF) to `8` (`TP = 663, FP = 1`). The remaining `8` FN cases are individuals with adequate dietary calcium whose serum calcium (`BIOPRO_LBXSCA`) fell below `8.5 mg/dL` due to non-dietary physiological factors.
3. **Vitamin B12 (`label_vitamin_b12_deficiency`):**
   - Both models had `FP = 0, FN = 11` on `val.csv` (`Recall = 96.26%`), with XGBoost improving ROC-AUC (`0.9839 -> 0.9875`) and Brier Score (`0.0108 -> 0.0095`). The `11` FNs represent macrocytosis (`MCV > 100 fL`) cases with adequate dietary B12 intake.

---

## 3. Why XGBoost Was Selected Over Random Forest & Neural Networks

1. **Superior Calibration & Macro F1/Recall:** XGBoost improved macro F1 (`0.9275 -> 0.9409`), macro Recall (`0.9177 -> 0.9616`), and lowered Brier Score on **every single nutrient** (`0.0214 -> 0.0177` average).
2. **Tabular Data Fit (`n = 5,664` training rows, `58` features):** Gradient-boosted decision trees consistently outperform deep neural networks on medium-sized tabular datasets with mixed scaled continuous ratios and binary clinical flags, without requiring GPU infrastructure or heavy hyperparameter tuning.
3. **Exact TreeSHAP & Production Footprint:** Storing the raw `XGBClassifier` boosters in `xgb_final.joblib` enables exact, millisecond-level `shap.TreeExplainer` attributions per prediction, while keeping the artifact size at **3.24 MB** (16× smaller than `rf_baseline.joblib`'s **53.05 MB**).

---

## 4. Final Held-Out Test Set (`test.csv`) Generalization

| Target Micronutrient | Test `n` (`Pos`) | Threshold | Precision | Recall | F1-Score | ROC-AUC | Brier Score | TN | FP | FN | TP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Iron** | 1,163 (242) | 0.21 | 0.3278 | 0.6488 | 0.4355 | 0.7082 | 0.1505 | 599 | 322 | 85 | 157 |
| **Folate** | 1,214 (608) | 0.34 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0008 | 606 | 0 | 0 | 608 |
| **Calcium** | 1,214 (685) | 0.49 | 0.9956 | 0.9927 | 0.9942 | 0.9971 | 0.0056 | 526 | 3 | 5 | 680 |
| **Vitamin D** | 1,214 (833) | 0.15 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 381 | 0 | 0 | 833 |
| **Vitamin B12** | 1,214 (303) | 0.30 | 1.0000 | 0.9571 | 0.9781 | 0.9890 | 0.0107 | 911 | 0 | 13 | 290 |
| **Magnesium** | 1,214 (753) | 0.75 | 1.0000 | 0.9973 | 0.9987 | 1.0000 | 0.0013 | 461 | 0 | 2 | 751 |
| **Zinc** | 1,214 (453) | 0.19 | 0.9978 | 0.9978 | 0.9978 | 1.0000 | 0.0012 | 760 | 1 | 1 | 452 |
| **Vitamin A** | 1,214 (742) | 0.15 | 1.0000 | 0.9987 | 0.9993 | 1.0000 | 0.0008 | 472 | 0 | 1 | 741 |
| **Vitamin C** | 1,214 (683) | 0.41 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0004 | 531 | 0 | 0 | 683 |
| **Vitamin B6** | 1,214 (342) | 0.48 | 1.0000 | 0.9942 | 0.9971 | 1.0000 | 0.0014 | 872 | 0 | 2 | 340 |
| **Macro Average** | — | — | **0.9321** | **0.9587** | **0.9401** | **0.9694** | **0.0173** | — | — | — | — |
