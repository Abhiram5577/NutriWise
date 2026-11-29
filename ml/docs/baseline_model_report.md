# NutriWise Milestone 2 — Baseline Model Report (`baseline_model_report.md`)

**Script:** [`ml/src/train_baseline.py`](../src/train_baseline.py)  
**Model:** `RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42, n_jobs=-1)`  
**Saved Bundle:** [`ml/models/rf_baseline.joblib`](../models/rf_baseline.joblib)  
**Metrics JSON:** [`ml/data/artifacts/baseline_metrics.json`](../data/artifacts/baseline_metrics.json)  
**Splits:** `train.csv` (`n = 5,664`, `5,429` for Iron) → `val.csv` (`n = 1,214`, `1,164` for Iron), using all **58** non-lab features.

---

## 1. Per-Nutrient Validation Performance (`val.csv`)

| Target Micronutrient | Label Basis | Val `n` (`Pos`) | Precision | Recall | F1-Score | ROC-AUC | TN | FP | FN | TP |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Iron** | Lab-Only (`CBC`, `FERTIN`, `FETIB`) | 1,164 (242) | 0.4526 | **0.2562** | **0.3272** | **0.7269** | 847 | 75 | **180** | 62 |
| **Folate** | Hybrid (Lab RBC + EAR) | 1,214 (600) | 1.0000 | 0.9983 | 0.9992 | 0.9997 | 614 | 0 | 1 | 599 |
| **Calcium** | Hybrid (Serum Ca + EAR) | 1,214 (671) | 0.9985 | 0.9791 | 0.9887 | 0.9943 | 542 | 1 | 14 | 657 |
| **Vitamin D** | Dietary EAR (`< 5.0 mcg/d`) | 1,214 (852) | 1.0000 | 0.9988 | 0.9994 | 0.9999 | 362 | 0 | 1 | 851 |
| **Vitamin B12** | Hybrid (EAR + `MCV > 100`) | 1,214 (294) | 1.0000 | 0.9626 | 0.9809 | 0.9839 | 920 | 0 | 11 | 283 |
| **Magnesium** | Dietary EAR | 1,214 (749) | 0.9960 | 0.9947 | 0.9953 | 0.9999 | 462 | 3 | 4 | 745 |
| **Zinc** | Dietary EAR | 1,214 (463) | 0.9957 | 0.9978 | 0.9968 | 1.0000 | 749 | 2 | 1 | 462 |
| **Vitamin A** | Dietary EAR | 1,214 (704) | 1.0000 | 0.9986 | 0.9993 | 1.0000 | 510 | 0 | 1 | 703 |
| **Vitamin C** | Dietary EAR | 1,214 (676) | 0.9970 | 0.9926 | 0.9948 | 1.0000 | 536 | 2 | 5 | 671 |
| **Vitamin B6** | Dietary EAR | 1,214 (310) | 0.9903 | 0.9903 | 0.9903 | 0.9999 | 901 | 3 | 3 | 307 |

---

## 2. Lab-Derived vs. Dietary-EAR-Derived Comparison

1. **Pure Lab-Derived Target (`Iron`):**
   - `ROC-AUC = 0.7269`, `F1 = 0.3272` (`Recall = 0.2562`, `Precision = 0.4526`).
   - Because `X` excludes all blood biomarkers (zero data leakage), the model must infer iron depletion/anemia indirectly from age, sex, pregnancy, dietary iron/vitamin C intake, and fatigue/anemia history.
   - Notably, `180` of `242` true iron-deficiency cases were missed (`FN = 180`) at the default `0.50` probability cutoff, while `75` were false positives (`FP = 75`).
2. **Hybrid Lab + EAR Targets (`Calcium`, `Vitamin B12`, `Folate`):**
   - Overall F1 is `0.9809–0.9992`, but the remaining false negatives (`14` in Calcium, `11` in B12) correspond specifically to **lab-only positives** (hypocalcemia `LBXSCA < 8.5 mg/dL` or macrocytosis `MCV > 100 fL`) whose dietary intake exceeded the EAR.
3. **Pure Dietary-EAR Targets (`Vitamin D`, `Magnesium`, `Zinc`, `Vitamin A`, `Vitamin C`, `Vitamin B6`):**
   - `F1 = 0.9903–0.9994` and `ROC-AUC = 0.9999–1.0000`, because `X` includes the exact 2-day nutrient intake and `<nutrient>_rda_ratio` features from which the EAR thresholds are computed.

---

## 3. Key Error Observations & Next-Step Recommendations

- **False Negatives in Iron (`FN = 180`) are the #1 bottleneck:** In clinical screening, missing true iron deficiency (`Recall = 25.6%`) is much costlier than a false positive.
- **Actionable Improvements for Model Comparison Phase:**
  1. Compare `RandomForest` against **XGBoost / Gradient Boosting** and **Logistic Regression** (especially on `Iron`, `B12`, and `Calcium` lab-driven variance).
  2. Optimize the **classification probability threshold** on `val.csv` (e.g., maximizing F1 or targeting `Recall >= 0.65` for Iron) rather than using a fixed `0.50` threshold.
