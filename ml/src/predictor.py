"""
Multi-Label Deficiency Risk Predictor & Bayesian Lab Updater for NutriWise Milestone 2.

Loads `ml/data/artifacts/preprocessor.joblib`, `feature_schema.json`, and
`ml/models/xgb_final.joblib` once at initialization, computes all 58 features
from NutriWise user inputs (profile + dietary_intake + symptoms), predicts
initial calibrated probabilities across all 10 micronutrients, applies
Bayesian likelihood-ratio updating when relevant lab_results are present,
and returns a standardized JSON-serializable prediction dictionary sorted
by `updated_risk` descending.

Usage:
    python ml/src/predictor.py
"""

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd

from explainability import build_explainers, extract_local_contributions

ML_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ML_DIR / "data" / "artifacts"
MODELS_DIR = ML_DIR / "models"

TARGET_TO_NUTRIENT: Dict[str, str] = {
    "label_iron_deficiency": "iron",
    "label_vitamin_d_deficiency": "vitamin_d",
    "label_vitamin_b12_deficiency": "vitamin_b12",
    "label_calcium_deficiency": "calcium",
    "label_folate_deficiency": "folate",
    "label_magnesium_deficiency": "magnesium",
    "label_zinc_deficiency": "zinc",
    "label_vitamin_a_deficiency": "vitamin_a",
    "label_vitamin_c_deficiency": "vitamin_c",
    "label_vitamin_b6_deficiency": "vitamin_b6",
}


def _risk_category(prob: float, threshold: float) -> str:
    if prob >= max(0.60, threshold):
        return "High"
    if prob >= max(0.30, threshold * 0.75):
        return "Moderate"
    return "Low"


def _bayes_update(prior_p: float, likelihood_ratios: List[float]) -> float:
    """Update prior probability via sequential Bayes' rule in odds space."""
    # Cap prior inside [0.02, 0.95] so gold-standard blood biomarkers can meaningfully
    # override extreme dietary-only tree probabilities.
    p0 = min(max(prior_p, 0.02), 0.95)
    odds = p0 / (1.0 - p0)
    for lr in likelihood_ratios:
        odds *= lr
    post = odds / (1.0 + odds)
    return float(min(max(post, 0.001), 0.999))


CLINICAL_SYMPTOM_LRS: Dict[str, List[Tuple[str, float]]] = {
    "iron": [("pale_skin", 1.35), ("brittle_nails", 1.30), ("hair_loss", 1.25)],
    "zinc": [("hair_loss", 1.30), ("brittle_nails", 1.25), ("frequent_infections", 1.30)],
    "vitamin_d": [("frequent_infections", 1.35), ("muscle_weakness", 1.35)],
    "vitamin_c": [("frequent_infections", 1.25)],
    "vitamin_b12": [("pale_skin", 1.30), ("muscle_weakness", 1.25)],
    "folate": [("pale_skin", 1.25)],
    "magnesium": [("muscle_weakness", 1.30)],
    "vitamin_b6": [("hair_loss", 1.15)],
}


def apply_symptom_likelihood_update(
    nutrient: str,
    prior_risk: float,
    symptoms: Dict[str, Any],
) -> float:
    """Apply mild, bounded clinical likelihood adjustments for physical deficiency symptoms."""
    mappings = CLINICAL_SYMPTOM_LRS.get(nutrient)
    if not mappings or not symptoms:
        return prior_risk
    lrs: List[float] = []
    for sym_key, base_lr in mappings:
        sev = float(symptoms.get(sym_key, 0.0) or 0.0)
        if sev >= 1.0:
            # Scale smoothly from mild (1.0) to severe (3.0)
            factor = 1.0 + (base_lr - 1.0) * min(1.5, 0.5 + 0.35 * sev)
            lrs.append(factor)
    return _bayes_update(prior_risk, lrs) if lrs else prior_risk


def apply_bayesian_lab_update(
    nutrient: str,
    initial_risk: float,
    lab_results: Optional[Dict[str, Any]],
    gender: int,
    is_pregnant: int,
) -> Tuple[float, bool, str]:
    """
    Apply clinical likelihood-ratio updating strictly based on biomarker values.
    Never alters risk solely because a lab_results object is provided.
    """
    if not lab_results:
        return initial_risk, False, "No blood test biomarkers provided; risk based on diet, profile, and symptoms."

    lrs: List[float] = []
    notes: List[str] = []

    if nutrient == "iron":
        ferritin = lab_results.get("ferritin")
        hgb = lab_results.get("hemoglobin")
        serum_iron = lab_results.get("serum_iron")

        if ferritin is not None:
            fer = float(ferritin)
            if fer < 15.0:
                lrs.append(12.0)
                notes.append(f"Ferritin {fer:.1f} ng/mL (<15 depleted stores, LR=12.0)")
            elif fer < 30.0:
                lrs.append(3.0)
                notes.append(f"Ferritin {fer:.1f} ng/mL (15-30 borderline, LR=3.0)")
            elif fer >= 50.0:
                lrs.append(0.20)
                notes.append(f"Ferritin {fer:.1f} ng/mL (>=50 replete stores, LR=0.20)")
            else:
                lrs.append(0.65)
                notes.append(f"Ferritin {fer:.1f} ng/mL (30-50 adequate, LR=0.65)")

        if hgb is not None:
            hb = float(hgb)
            thresh = 13.0 if gender == 1 else (11.0 if is_pregnant == 1 else 12.0)
            if hb < thresh:
                lrs.append(6.5)
                notes.append(f"Hemoglobin {hb:.1f} g/dL (<{thresh:.1f} WHO anemia, LR=6.5)")
            elif hb >= thresh + 1.0:
                lrs.append(0.45)
                notes.append(f"Hemoglobin {hb:.1f} g/dL (normal, LR=0.45)")
            else:
                lrs.append(0.85)
                notes.append(f"Hemoglobin {hb:.1f} g/dL (low-normal, LR=0.85)")

        if serum_iron is not None:
            si = float(serum_iron)
            if si < 60.0:
                lrs.append(3.2)
                notes.append(f"Serum iron {si:.1f} mcg/dL (<60 low, LR=3.2)")
            else:
                lrs.append(0.60)
                notes.append(f"Serum iron {si:.1f} mcg/dL (normal, LR=0.60)")

    elif nutrient == "vitamin_d":
        vitd = lab_results.get("vitamin_d")
        if vitd is not None:
            vd = float(vitd)  # expected in ng/mL (25(OH)D)
            if vd < 12.0:
                lrs.append(14.0)
                notes.append(f"25(OH)D {vd:.1f} ng/mL (<12 deficient, LR=14.0)")
            elif vd < 20.0:
                lrs.append(5.5)
                notes.append(f"25(OH)D {vd:.1f} ng/mL (12-20 insufficient, LR=5.5)")
            elif vd < 30.0:
                lrs.append(1.4)
                notes.append(f"25(OH)D {vd:.1f} ng/mL (20-30 suboptimal, LR=1.4)")
            else:
                lrs.append(0.05)
                notes.append(f"25(OH)D {vd:.1f} ng/mL (>=30 sufficient, LR=0.05)")

    elif nutrient == "vitamin_b12":
        b12 = lab_results.get("vitamin_b12")
        mcv = lab_results.get("mcv")
        if b12 is not None:
            val = float(b12)  # pg/mL
            if val < 200.0:
                lrs.append(14.0)
                notes.append(f"Serum B12 {val:.0f} pg/mL (<200 deficient, LR=14.0)")
            elif val < 300.0:
                lrs.append(3.5)
                notes.append(f"Serum B12 {val:.0f} pg/mL (200-300 borderline, LR=3.5)")
            elif val >= 350.0:
                lrs.append(0.15)
                notes.append(f"Serum B12 {val:.0f} pg/mL (>=350 replete, LR=0.15)")
            else:
                lrs.append(0.70)
                notes.append(f"Serum B12 {val:.0f} pg/mL (300-350 low-normal, LR=0.70)")

        if mcv is not None:
            mv = float(mcv)
            if mv > 100.0:
                lrs.append(3.5)
                notes.append(f"MCV {mv:.1f} fL (>100 macrocytic, LR=3.5)")
            elif 80.0 <= mv <= 100.0:
                lrs.append(0.85)
                notes.append(f"MCV {mv:.1f} fL (normocytic, LR=0.85)")

    elif nutrient == "folate":
        fol = lab_results.get("folate")
        rbc_fol = lab_results.get("rbc_folate")
        if rbc_fol is not None:
            rf = float(rbc_fol)
            if rf < 140.0:
                lrs.append(12.0)
                notes.append(f"RBC Folate {rf:.1f} ng/mL (<140 WHO deficient, LR=12.0)")
            else:
                lrs.append(0.20)
                notes.append(f"RBC Folate {rf:.1f} ng/mL (normal, LR=0.20)")
        elif fol is not None:
            sf = float(fol)
            if sf < 4.0:
                lrs.append(12.0)
                notes.append(f"Serum Folate {sf:.1f} ng/mL (<4.0 deficient, LR=12.0)")
            elif sf >= 6.0:
                lrs.append(0.20)
                notes.append(f"Serum Folate {sf:.1f} ng/mL (normal, LR=0.20)")
            else:
                lrs.append(1.2)
                notes.append(f"Serum Folate {sf:.1f} ng/mL (borderline, LR=1.2)")

    elif nutrient == "calcium":
        ca = lab_results.get("calcium")
        if ca is not None:
            cval = float(ca)
            if cval < 8.5:
                lrs.append(10.0)
                notes.append(f"Serum Calcium {cval:.2f} mg/dL (<8.5 hypocalcemia, LR=10.0)")
            else:
                lrs.append(0.65)
                notes.append(f"Serum Calcium {cval:.2f} mg/dL (normal range; dietary risk still weighed, LR=0.65)")

    if not lrs:
        return initial_risk, False, "Blood report provided, but no biomarkers specific to this nutrient."

    updated = _bayes_update(initial_risk, lrs)
    return updated, True, "; ".join(notes)


class DeficiencyRiskPredictor:
    """End-to-end multi-label micronutrient deficiency predictor with Bayesian lab updating."""

    def __init__(
        self,
        preprocessor_path: Path = ARTIFACTS_DIR / "preprocessor.joblib",
        schema_path: Path = ARTIFACTS_DIR / "feature_schema.json",
        model_path: Path = MODELS_DIR / "xgb_final.joblib",
    ) -> None:
        self.preprocessor = joblib.load(preprocessor_path)
        self.schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.model_bundle: Dict[str, dict] = joblib.load(model_path)
        self.explainers = build_explainers(self.model_bundle)
        self.ordered_features: List[str] = self.schema["ordered_features"]
        self.target_labels: List[str] = self.schema["target_labels"]

    def build_feature_frame(
        self,
        profile: Dict[str, Any],
        dietary_intake: Dict[str, Any],
        symptoms: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, np.ndarray]:
        """Compute exact raw + engineered features and transform with preprocessor.joblib."""
        age = float(profile.get("age") or 30.0)
        raw_gender = profile.get("gender", "female")
        if isinstance(raw_gender, str):
            gender = 1 if raw_gender.strip().lower() in ("male", "m", "1") else 0
        else:
            gender = 1 if int(raw_gender) == 1 else 0

        is_pregnant = 1 if (gender == 0 and bool(profile.get("is_pregnant", False))) else 0
        height_cm = float(profile.get("height_cm") or (175.0 if gender == 1 else 162.0))
        weight_kg = float(profile.get("weight_kg") or (78.0 if gender == 1 else 66.0))
        bmi = float(profile.get("bmi") or (weight_kg / ((height_cm / 100.0) ** 2)))

        # Dietary intake defaults to 0.0 if omitted
        cal = float(dietary_intake.get("calories") or 0.0)
        prot = float(dietary_intake.get("protein_g") or 0.0)
        carb = float(dietary_intake.get("carbs_g") or 0.0)
        fat = float(dietary_intake.get("fat_g") or 0.0)
        fiber = float(dietary_intake.get("fiber_g") or 0.0)
        iron = float(dietary_intake.get("iron_mg") or 0.0)
        vitd = float(dietary_intake.get("vitamin_d_mcg") or 0.0)
        vb12 = float(dietary_intake.get("vitamin_b12_mcg") or 0.0)
        calc = float(dietary_intake.get("calcium_mg") or 0.0)
        fol = float(dietary_intake.get("folate_mcg") or 0.0)
        magn = float(dietary_intake.get("magnesium_mg") or 0.0)
        zinc = float(dietary_intake.get("zinc_mg") or 0.0)
        vara = float(dietary_intake.get("vitamin_a_mcg") or 0.0)
        vc = float(dietary_intake.get("vitamin_c_mg") or 0.0)
        vb6 = float(dietary_intake.get("vitamin_b6_mg") or 0.0)

        # Sex/age/pregnancy-adjusted RDA ratios
        iron_rda = 27.0 if is_pregnant else (8.0 if (gender == 1 or age >= 51) else 18.0)
        vitd_rda = 20.0 if age >= 71 else 15.0
        vb12_rda = 2.6 if is_pregnant else 2.4
        calc_rda = 1200.0 if ((gender == 0 and age >= 51) or (gender == 1 and age >= 71)) else 1000.0
        fol_rda = 600.0 if is_pregnant else 400.0
        if is_pregnant:
            magn_rda = 350.0
        elif gender == 1:
            magn_rda = 400.0 if age <= 30 else 420.0
        else:
            magn_rda = 310.0 if age <= 30 else 320.0
        zinc_rda = 11.0 if (gender == 1 or is_pregnant) else 8.0
        vara_rda = 900.0 if gender == 1 else (770.0 if is_pregnant else 700.0)
        vc_rda = 90.0 if gender == 1 else (85.0 if is_pregnant else 75.0)
        vb6_rda = 1.9 if is_pregnant else (1.3 if age <= 50 else (1.7 if gender == 1 else 1.5))

        kcal_1000 = max(cal / 1000.0, 0.1)

        # Symptoms (0-3 scale)
        fat_s = float(symptoms.get("fatigue", symptoms.get("symptom_fatigue_score", 0.0)) or 0.0)
        slp_s = float(symptoms.get("sleep_trouble", symptoms.get("symptom_sleep_trouble_score", 0.0)) or 0.0)
        mood_s = float(symptoms.get("low_mood", symptoms.get("symptom_mood_low_score", 0.0)) or 0.0)
        app_s = float(symptoms.get("appetite_change", symptoms.get("symptom_appetite_score", 0.0)) or 0.0)
        conc_s = float(symptoms.get("concentration_trouble", symptoms.get("symptom_concentration_score", 0.0)) or 0.0)
        sleep_hrs = float(symptoms.get("sleep_hours_weekday", profile.get("sleep_hours", 7.0)) or 7.0)
        anemia_hist = 1 if bool(profile.get("anemia_history", symptoms.get("anemia_history", False))) else 0
        thyroid_hist = 1 if bool(profile.get("thyroid_history", symptoms.get("thyroid_history", False))) else 0

        sym_scores = [fat_s, slp_s, mood_s, app_s, conc_s]

        row = {
            "age": age,
            "gender": gender,
            "is_pregnant": is_pregnant,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "bmi": bmi,
            "calories": cal,
            "protein_g": prot,
            "carbs_g": carb,
            "fat_g": fat,
            "fiber_g": fiber,
            "iron_mg": iron,
            "vitamin_d_mcg": vitd,
            "vitamin_b12_mcg": vb12,
            "calcium_mg": calc,
            "folate_mcg": fol,
            "magnesium_mg": magn,
            "zinc_mg": zinc,
            "vitamin_a_mcg": vara,
            "vitamin_c_mg": vc,
            "vitamin_b6_mg": vb6,
            "iron_rda_ratio": iron / iron_rda,
            "vitamin_d_rda_ratio": vitd / vitd_rda,
            "vitamin_b12_rda_ratio": vb12 / vb12_rda,
            "calcium_rda_ratio": calc / calc_rda,
            "folate_rda_ratio": fol / fol_rda,
            "magnesium_rda_ratio": magn / magn_rda,
            "zinc_rda_ratio": zinc / zinc_rda,
            "vitamin_a_rda_ratio": vara / vara_rda,
            "vitamin_c_rda_ratio": vc / vc_rda,
            "vitamin_b6_rda_ratio": vb6 / vb6_rda,
            "protein_per_1000kcal": prot / kcal_1000,
            "fiber_per_1000kcal": fiber / kcal_1000,
            "iron_per_1000kcal": iron / kcal_1000,
            "calcium_per_1000kcal": calc / kcal_1000,
            "vitamin_d_per_1000kcal": vitd / kcal_1000,
            "vitamin_b12_per_1000kcal": vb12 / kcal_1000,
            "folate_per_1000kcal": fol / kcal_1000,
            "magnesium_per_1000kcal": magn / kcal_1000,
            "zinc_per_1000kcal": zinc / kcal_1000,
            "vitamin_a_per_1000kcal": vara / kcal_1000,
            "vitamin_c_per_1000kcal": vc / kcal_1000,
            "vitamin_b6_per_1000kcal": vb6 / kcal_1000,
            "vitamin_c_to_iron_ratio": vc / max(iron, 0.1),
            "calcium_to_magnesium_ratio": calc / max(magn, 1.0),
            "protein_per_kg": prot / max(weight_kg, 30.0),
            "symptom_fatigue_score": fat_s,
            "symptom_sleep_trouble_score": slp_s,
            "symptom_mood_low_score": mood_s,
            "symptom_appetite_score": app_s,
            "symptom_concentration_score": conc_s,
            "sleep_hours_weekday": sleep_hrs,
            "symptom_total_burden": sum(sym_scores),
            "symptom_mean_severity": sum(sym_scores) / 5.0,
            "symptom_anemia_history": anemia_hist,
            "symptom_thyroid_history": thyroid_hist,
            "symptom_fatigue_flag": 1 if fat_s >= 2.0 else 0,
            "sleep_deficit_flag": 1 if sleep_hrs < 7.0 else 0,
        }

        raw_df = pd.DataFrame([row])[self.ordered_features]
        X_trans = self.preprocessor.transform(raw_df)
        return raw_df, X_trans

    def predict(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Run multi-label prediction + Bayesian lab updating + local SHAP across all 10 micronutrients."""
        t0 = time.perf_counter()
        profile = payload.get("profile") or {}
        dietary_intake = payload.get("dietary_intake") or {}
        symptoms = payload.get("symptoms") or {}
        lab_results = payload.get("lab_results")

        raw_df, X_trans = self.build_feature_frame(profile, dietary_intake, symptoms)
        gender = int(raw_df["gender"].iloc[0])
        is_pregnant = int(raw_df["is_pregnant"].iloc[0])
        cal_avg = float(raw_df["calories"].iloc[0])
        has_diet = cal_avg > 0
        full_diary_days = int(float(dietary_intake.get("full_diary_days", 3.0 if cal_avg >= 800.0 else 0.0)))
        has_symptoms = len(symptoms) > 0

        X_df = pd.DataFrame(X_trans, columns=self.ordered_features)
        results: List[Dict[str, Any]] = []

        for target_col in self.target_labels:
            nutrient = TARGET_TO_NUTRIENT[target_col]
            bundle = self.model_bundle[target_col]
            clf = bundle["model"]
            calibrator = bundle["calibrator"]
            threshold = float(bundle["threshold"])

            raw_p = float(np.clip(clf.predict_proba(X_df)[:, 1][0], 1e-6, 1.0 - 1e-6))
            logit = np.array([[math.log(raw_p / (1.0 - raw_p))]])
            initial_risk = float(calibrator.predict_proba(logit)[:, 1][0])
            symptom_adjusted_risk = apply_symptom_likelihood_update(nutrient, initial_risk, symptoms)

            updated_risk, blood_used, lab_note = apply_bayesian_lab_update(
                nutrient=nutrient,
                initial_risk=symptom_adjusted_risk,
                lab_results=lab_results,
                gender=gender,
                is_pregnant=is_pregnant,
            )

            # Confidence level reflects clinical evidence completeness (blood labs + multi-day full diet logs)
            certainty = abs(updated_risk - 0.5)
            if blood_used:
                confidence = "High"
            elif has_diet and cal_avg >= 800.0 and full_diary_days >= 3:
                confidence = "High" if certainty >= 0.35 else "Moderate"
            elif has_diet and cal_avg >= 600.0 and (full_diary_days >= 1 or has_symptoms):
                confidence = "Moderate"
            else:
                confidence = "Low"

            contributing_factors = extract_local_contributions(
                explainer=self.explainers[target_col],
                X_df=X_df,
                raw_df=raw_df,
                top_k=5,
            )

            results.append({
                "nutrient": nutrient,
                "target": target_col,
                "initial_risk": round(initial_risk, 4),
                "updated_risk": round(updated_risk, 4),
                "risk_pct": round(updated_risk * 100.0, 1),
                "risk_level": _risk_category(updated_risk, threshold),
                "threshold": threshold,
                "blood_test_used": blood_used,
                "lab_evidence": lab_note,
                "confidence_level": confidence,
                "contributing_factors": contributing_factors,
            })

        results.sort(key=lambda x: x["updated_risk"], reverse=True)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "predictions": results,
            "summary": {
                "high_risk_count": sum(1 for r in results if r["risk_level"] == "High"),
                "moderate_risk_count": sum(1 for r in results if r["risk_level"] == "Moderate"),
                "low_risk_count": sum(1 for r in results if r["risk_level"] == "Low"),
                "blood_tests_applied": sum(1 for r in results if r["blood_test_used"]),
                "top_deficiency_risks": [r["nutrient"] for r in results[:3]],
                "inference_ms": elapsed_ms,
            },
        }


def run_self_test() -> None:
    """Verify multi-label predictions across 3 realistic clinical test cases."""
    predictor = DeficiencyRiskPredictor()

    base_profile = {"age": 28, "gender": "female", "height_cm": 164, "weight_kg": 56, "is_pregnant": False}
    low_iron_diet = {
        "calories": 1450, "protein_g": 45, "carbs_g": 200, "fat_g": 48, "fiber_g": 18,
        "iron_mg": 6.5, "vitamin_d_mcg": 2.1, "vitamin_b12_mcg": 1.1, "calcium_mg": 520,
        "folate_mcg": 240, "magnesium_mg": 210, "zinc_mg": 5.8, "vitamin_a_mcg": 390,
        "vitamin_c_mg": 42, "vitamin_b6_mg": 0.95,
    }
    symptoms = {"fatigue": 3, "sleep_trouble": 2, "low_mood": 2, "concentration_trouble": 2, "appetite_change": 1}

    case_no_labs = predictor.predict({
        "profile": base_profile,
        "dietary_intake": low_iron_diet,
        "symptoms": symptoms,
        "lab_results": None,
    })

    case_low_ferritin = predictor.predict({
        "profile": base_profile,
        "dietary_intake": low_iron_diet,
        "symptoms": symptoms,
        "lab_results": {"ferritin": 8.5, "hemoglobin": 10.8, "vitamin_d": 11.0},
    })

    case_normal_ferritin = predictor.predict({
        "profile": base_profile,
        "dietary_intake": low_iron_diet,
        "symptoms": symptoms,
        "lab_results": {"ferritin": 75.0, "hemoglobin": 13.8, "vitamin_d": 42.0},
    })

    print("=== CASE 1: Low-Iron Diet (No Labs) ===")
    print(json.dumps(case_no_labs, indent=2))

    def iron_vd_compare(label: str, res: dict) -> dict:
        by_n = {r["nutrient"]: r for r in res["predictions"]}
        return {
            "case": label,
            "iron": by_n["iron"],
            "vitamin_d": by_n["vitamin_d"],
        }

    print("\n=== BAYESIAN LAB UPDATE COMPARISON (Iron & Vitamin D) ===")
    print(json.dumps([
        iron_vd_compare("1_no_labs", case_no_labs),
        iron_vd_compare("2_low_ferritin_low_hgb_low_vitd", case_low_ferritin),
        iron_vd_compare("3_normal_ferritin_normal_hgb_normal_vitd", case_normal_ferritin),
    ], indent=2))


if __name__ == "__main__":
    run_self_test()
