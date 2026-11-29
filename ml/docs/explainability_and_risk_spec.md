# NutriWise Milestone 2 — Risk Scoring & SHAP Explainability Spec (`explainability_and_risk_spec.md`)

**Explainability Module:** [`ml/src/explainability.py`](../src/explainability.py)  
**Predictor Integration:** [`ml/src/predictor.py`](../src/predictor.py)  
**Global SHAP Artifact:** [`ml/data/artifacts/global_shap_importance.json`](../data/artifacts/global_shap_importance.json)  
**Global SHAP Charts:** [`ml/docs/shap_charts/`](./shap_charts/) (10 PNG charts)  
**Measured End-to-End Inference Latency (All 10 Nutrients + Local SHAP):** **155.79 ms** (`< 500 ms` target)

---

## 1. Risk Probability Bands & Confidence Rules

### Risk Bands (`risk_level`)
Given `updated_risk` ($p \in [0.001, 0.999]$) and nutrient-specific optimal validation threshold $\tau$:
- **`High`**: $p \ge \max(0.60, \tau)$
- **`Moderate`**: $\max(0.30, 0.75\tau) \le p < \max(0.60, \tau)$
- **`Low`**: $p < \max(0.30, 0.75\tau)$

### Confidence Level Rules (`confidence_level`)
- **`High`**: Direct blood test biomarker used (`blood_test_used = True`) with dietary intake logged, OR complete diet + symptom profile with high model certainty ($|p - 0.5| \ge 0.35$).
- **`Moderate`**: Dietary intake logged (`calories > 0`) without blood test evidence (or moderate certainty $|p - 0.5| < 0.35$).
- **`Low`**: Missing/zero dietary intake (`calories == 0`) and no blood test evidence.

---

## 2. Global Top SHAP Features Across Validation Set (`val.csv`)

| Micronutrient | #1 Global Feature (`Mean |SHAP|`) | #2 Global Feature (`Mean |SHAP|`) | #3 Global Feature (`Mean |SHAP|`) |
|---|---|---|---|
| **Iron** | `gender` (`0.3054`, profile) | `iron_rda_ratio` (`0.2238`, dietary) | `symptom_anemia_history` (`0.1659`, symptom) |
| **Vitamin D** | `vitamin_d_mcg` (`5.9912`, dietary) | `vitamin_d_rda_ratio` (`1.0753`, dietary) | `vitamin_d_per_1000kcal` (`0.3713`, dietary) |
| **Vitamin B12** | `vitamin_b12_mcg` (`3.5752`, dietary) | `vitamin_b12_rda_ratio` (`0.8929`, dietary) | `age` (`0.6299`, profile) |
| **Calcium** | `calcium_rda_ratio` (`5.6152`, dietary) | `calcium_mg` (`0.7503`, dietary) | `age` (`0.3235`, profile) |
| **Folate** | `folate_rda_ratio` (`6.3271`, dietary) | `folate_mcg` (`1.5867`, dietary) | `iron_rda_ratio` (`0.4838`, dietary) |
| **Magnesium** | `magnesium_rda_ratio` (`6.0680`, dietary) | `magnesium_mg` (`1.4420`, dietary) | `gender` (`0.4259`, profile) |
| **Zinc** | `zinc_rda_ratio` (`7.0460`, dietary) | `zinc_mg` (`1.0387`, dietary) | `gender` (`0.2540`, profile) |
| **Vitamin A** | `vitamin_a_rda_ratio` (`5.4027`, dietary) | `vitamin_a_mcg` (`2.3821`, dietary) | `vitamin_a_per_1000kcal` (`0.6167`, dietary) |
| **Vitamin C** | `vitamin_c_rda_ratio` (`6.4085`, dietary) | `vitamin_c_mg` (`1.3812`, dietary) | `gender` (`0.4606`, profile) |
| **Vitamin B6** | `vitamin_b6_rda_ratio` (`6.3640`, dietary) | `vitamin_b6_mg` (`2.5336`, dietary) | `age` (`0.3322`, profile) |

---

## 3. Sample Local Explanation (`contributing_factors` + `lab_evidence`)

For a 28-year-old female logging `1,450 kcal`, `6.5 mg` iron, and severe fatigue (`3/3`) with low ferritin (`8.5 ng/mL`) and low hemoglobin (`10.8 g/dL`):
- **`updated_risk`:** `0.9753` (**97.5%**, `High`, `confidence_level: "High"`)
- **`lab_evidence`:** `"Ferritin 8.5 ng/mL (<15 depleted stores, LR=12.0); Hemoglobin 10.8 g/dL (<12.0 WHO anemia, LR=6.5)"`
- **`contributing_factors` (ML/SHAP drivers):**
  - `iron_rda_ratio` (`+0.4597`, `increases_risk`, `dietary`): `"Iron intake is 36% of daily requirement"`
  - `gender` (`+0.3358`, `increases_risk`, `profile`): `"Biological sex: Female"`
  - `bmi` (`-0.1388`, `reduces_risk`, `profile`): `"Body Mass Index (BMI) is 20.8 kg/m²"`
  - `weight_kg` (`-0.1188`, `reduces_risk`, `profile`): `"Weight Kg: 56.0"`
  - `symptom_anemia_history` (`-0.1035`, `reduces_risk`, `symptom`): `"No prior anemia history"`

---

## 4. Non-Diagnostic Risk Framing Rules

1. **Screening Only, Never Diagnosis:** Outputs represent statistical deficiency *risk probabilities* (`0%–100%`) calibrated on NHANES population patterns and Bayesian biomarker likelihood ratios—never medical diagnoses.
2. **Clear Attribution Separation:** Dietary/profile/symptom drivers (`contributing_factors` from TreeSHAP) are displayed separately from clinical blood-test drivers (`lab_evidence` from Bayesian updating).
3. **Actionable Clinical Guidance:** High-risk predictions without blood tests should prompt confirmatory lab testing with a healthcare provider rather than unsupervised high-dose supplementation.
