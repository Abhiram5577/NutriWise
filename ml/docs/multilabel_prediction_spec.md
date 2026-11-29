# NutriWise Milestone 2 — Multi-Label Prediction & Bayesian Lab Updating Spec (`multilabel_prediction_spec.md`)

**Module:** [`ml/src/predictor.py`](../src/predictor.py) (`DeficiencyRiskPredictor` & `apply_bayesian_lab_update`)  
**Artifacts Loaded Once at Init:** `preprocessor.joblib`, `feature_schema.json`, `xgb_final.joblib`

---

## 1. Input & Output Schema

### Input Payload
```json
{
  "profile": {"age": 28, "gender": "female", "height_cm": 164, "weight_kg": 56, "is_pregnant": false},
  "dietary_intake": {"calories": 1450, "protein_g": 45, "iron_mg": 6.5, "vitamin_d_mcg": 2.1, "...": "..."},
  "symptoms": {"fatigue": 3, "sleep_trouble": 2, "low_mood": 2, "concentration_trouble": 2, "appetite_change": 1},
  "lab_results": {"ferritin": 8.5, "hemoglobin": 10.8, "vitamin_d": 11.0}
}
```

### Multi-Label Output Structure (Sorted by `updated_risk` Descending)
```json
{
  "predictions": [
    {
      "nutrient": "iron",
      "target": "label_iron_deficiency",
      "initial_risk": 0.3359,
      "updated_risk": 0.9753,
      "risk_pct": 97.5,
      "risk_level": "High",
      "threshold": 0.21,
      "blood_test_used": true,
      "lab_evidence": "Ferritin 8.5 ng/mL (<15 depleted stores, LR=12.0); Hemoglobin 10.8 g/dL (<12.0 WHO anemia, LR=6.5)",
      "confidence_level": "High"
    }
  ],
  "summary": {
    "high_risk_count": 9,
    "moderate_risk_count": 1,
    "low_risk_count": 0,
    "blood_tests_applied": 2,
    "top_deficiency_risks": ["vitamin_d", "folate", "iron"]
  }
}
```

---

## 2. Bayesian Probability Updating Rules (`apply_bayesian_lab_update`)

Given calibrated ML prior $p_0$ (clamped to $[0.02, 0.95]$ inside odds space so gold-standard blood tests can meaningfully override extreme dietary-only priors), posterior odds are updated sequentially:
$$\text{odds}_{\text{post}} = \frac{p_0}{1 - p_0} \times \prod_i \text{LR}_i, \qquad p_{\text{post}} = \frac{\text{odds}_{\text{post}}}{1 + \text{odds}_{\text{post}}}$$

| Nutrient | Biomarker | Clinical Cutoff | Likelihood Ratio (`LR`) |
|---|---|---|---:|
| **Iron** | Ferritin (`ng/mL`) | `< 15` / `15–29.9` / `30–49.9` / `>= 50` | `12.0` / `3.0` / `0.65` / `0.20` |
| **Iron** | Hemoglobin (`g/dL`) | `< 13.0` (M), `< 12.0` (F), `< 11.0` (Preg) / `>= thresh+1` | `6.5` / `0.45` |
| **Iron** | Serum Iron (`mcg/dL`) | `< 60` / `>= 60` | `3.2` / `0.60` |
| **Vitamin D** | 25(OH)D (`ng/mL`) | `< 12` / `12–19.9` / `20–29.9` / `>= 30` | `14.0` / `5.5` / `1.4` / `0.05` |
| **Vitamin B12** | Serum B12 (`pg/mL`) | `< 200` / `200–299` / `300–349` / `>= 350` | `14.0` / `3.5` / `0.70` / `0.15` |
| **Vitamin B12** | MCV (`fL`) | `> 100` (macrocytic) / `80–100` | `3.5` / `0.85` |
| **Folate** | RBC Folate / Serum Folate | RBC `< 140` or Serum `< 4.0` / Normal (`>= 6.0` serum) | `12.0` / `0.20` |
| **Calcium** | Serum Calcium (`mg/dL`) | `< 8.5` (hypocalcemia) / `>= 8.5` (homeostatic normal) | `10.0` / `0.65` |

---

## 3. Confidence Level Logic

- **`High`**: Direct blood test biomarker used (`blood_test_used=True`) alongside dietary intake, OR complete diet + symptom profile with high calibration certainty (`|updated_risk - 0.5| >= 0.35`).
- **`Moderate`**: Dietary intake logged without blood test evidence (or moderate certainty `|updated_risk - 0.5| < 0.35`).
- **`Low`**: Missing/zero dietary intake (`calories == 0`) and no blood test evidence.

---

## 4. Self-Test Verification (3 Clinical Profiles)

| Case | Iron (`initial -> updated`) | Iron Level | Vitamin D (`initial -> updated`) | Vit D Level |
|---|---|---|---|---|
| **1. Low-Iron Diet (No Labs)** | `0.3359 -> 0.3359` (`33.6%`) | Moderate (`Conf: Moderate`) | `1.0000 -> 1.0000` (`100.0%`) | High |
| **2. Low Ferritin (`8.5`), Low Hgb (`10.8`), Low 25(OH)D (`11.0`)** | `0.3359 -> 0.9753` (`97.5%`) | **High** (`Conf: High`) | `1.0000 -> 0.9963` (`99.6%`) | **High** |
| **3. Normal Ferritin (`75.0`), Normal Hgb (`13.8`), Normal 25(OH)D (`42.0`)** | `0.3359 -> 0.0435` (`4.4%`) | **Low** (`Conf: High`) | `1.0000 -> 0.4872` (`48.7%`) | **Moderate** |
