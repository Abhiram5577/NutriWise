"""
SHAP Explainability Engine & Global Importance Analyzer for NutriWise Milestone 2.

Provides:
1. Cached `shap.TreeExplainer` initialization and fast local per-prediction
   `contributing_factors` extraction with plain-English clinical descriptions.
2. Global SHAP importance computation across `val.csv` for all 10 micronutrients,
   saving `ml/data/artifacts/global_shap_importance.json` and PNG charts in
   `ml/docs/shap_charts/`.

Usage:
    python ml/src/explainability.py
"""

import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import shap

ML_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ML_DIR / "data" / "processed"
ARTIFACTS_DIR = ML_DIR / "data" / "artifacts"
MODELS_DIR = ML_DIR / "models"
SHAP_CHARTS_DIR = ML_DIR / "docs" / "shap_charts"

PROFILE_FEATURES = {"age", "gender", "is_pregnant", "height_cm", "weight_kg", "bmi", "sleep_hours_weekday", "sleep_deficit_flag"}
SYMPTOM_FEATURES = {
    "symptom_fatigue_score", "symptom_sleep_trouble_score", "symptom_mood_low_score",
    "symptom_appetite_score", "symptom_concentration_score", "symptom_anemia_history",
    "symptom_thyroid_history", "symptom_total_burden", "symptom_mean_severity",
    "symptom_fatigue_flag",
}


def classify_feature_category(feature_name: str) -> str:
    """Categorize a feature into dietary, symptom, or profile."""
    if feature_name in SYMPTOM_FEATURES or feature_name.startswith("symptom_"):
        return "symptom"
    if feature_name in PROFILE_FEATURES:
        return "profile"
    return "dietary"


def format_feature_description(feature_name: str, raw_value: float) -> str:
    """Convert raw feature value into a concise plain-English explanation."""
    if feature_name.endswith("_rda_ratio"):
        nutrient = feature_name.replace("_rda_ratio", "").replace("_", " ").title()
        pct = round(raw_value * 100.0)
        return f"{nutrient} intake is {pct}% of daily requirement"

    if feature_name.endswith("_per_1000kcal"):
        nutrient = feature_name.replace("_per_1000kcal", "").replace("_", " ").title()
        return f"{nutrient} density is {raw_value:.1f} per 1,000 kcal"

    if feature_name == "vitamin_c_to_iron_ratio":
        return f"Vitamin C-to-iron absorption ratio is {raw_value:.1f}"
    if feature_name == "calcium_to_magnesium_ratio":
        return f"Calcium-to-magnesium balance ratio is {raw_value:.1f}"
    if feature_name == "protein_per_kg":
        return f"Protein intake is {raw_value:.2f} g/kg body weight"

    if feature_name in (
        "symptom_fatigue_score", "symptom_sleep_trouble_score",
        "symptom_mood_low_score", "symptom_appetite_score", "symptom_concentration_score",
    ):
        label_map = {
            "symptom_fatigue_score": "fatigue",
            "symptom_sleep_trouble_score": "sleep trouble",
            "symptom_mood_low_score": "low mood",
            "symptom_appetite_score": "appetite change",
            "symptom_concentration_score": "concentration trouble",
        }
        sev = "None" if raw_value < 0.5 else ("Mild" if raw_value < 1.5 else ("Moderate" if raw_value < 2.5 else "Severe"))
        return f"{sev} {label_map[feature_name]} reported ({raw_value:.0f}/3)"

    if feature_name == "symptom_anemia_history":
        return "Prior anemia treatment history reported" if raw_value >= 0.5 else "No prior anemia history"
    if feature_name == "symptom_thyroid_history":
        return "Prior thyroid condition reported" if raw_value >= 0.5 else "No prior thyroid condition"
    if feature_name == "symptom_total_burden":
        return f"Combined symptom severity burden is {raw_value:.0f}/15"
    if feature_name == "symptom_mean_severity":
        return f"Average symptom severity is {raw_value:.1f}/3"
    if feature_name == "symptom_fatigue_flag":
        return "Moderate-to-severe fatigue present" if raw_value >= 0.5 else "No significant fatigue"

    if feature_name == "age":
        return f"Age is {raw_value:.0f} years"
    if feature_name == "gender":
        return "Biological sex: Male" if raw_value >= 0.5 else "Biological sex: Female"
    if feature_name == "is_pregnant":
        return "Pregnancy increases micronutrient demand" if raw_value >= 0.5 else "Not pregnant"
    if feature_name == "bmi":
        return f"Body Mass Index (BMI) is {raw_value:.1f} kg/m²"
    if feature_name == "sleep_hours_weekday":
        return f"Average sleep duration is {raw_value:.1f} hrs/night"
    if feature_name == "sleep_deficit_flag":
        return "Short sleep duration (<7 hrs/night)" if raw_value >= 0.5 else "Adequate sleep duration (>=7 hrs)"

    clean_name = feature_name.replace("_", " ").title()
    return f"{clean_name}: {raw_value:.1f}"


def build_explainers(model_bundle: Dict[str, dict]) -> Dict[str, shap.TreeExplainer]:
    """Initialize and cache TreeExplainer instances for all 10 XGBoost base estimators."""
    return {
        target_col: shap.TreeExplainer(bundle["model"])
        for target_col, bundle in model_bundle.items()
    }


def extract_local_contributions(
    explainer: shap.TreeExplainer,
    X_df: pd.DataFrame,
    raw_df: pd.DataFrame,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Extract top positive and protective local SHAP drivers for a single sample."""
    shap_vals = explainer.shap_values(X_df)
    if isinstance(shap_vals, list):
        shap_vals = shap_vals[1]
    row_shap = np.asarray(shap_vals)[0]

    features = list(X_df.columns)
    ranked_idx = np.argsort(np.abs(row_shap))[::-1][:top_k]

    contributions: List[Dict[str, Any]] = []
    for idx in ranked_idx:
        feat = features[idx]
        s_val = float(row_shap[idx])
        if abs(s_val) < 1e-4:
            continue
        raw_val = float(raw_df[feat].iloc[0])
        contributions.append({
            "feature": feat,
            "shap_value": round(s_val, 4),
            "impact": "increases_risk" if s_val > 0 else "reduces_risk",
            "category": classify_feature_category(feat),
            "description": format_feature_description(feat, raw_val),
        })
    return contributions


def compute_global_shap() -> None:
    """Compute global SHAP importance across val.csv and save JSON + PNG charts."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    schema = json.loads((ARTIFACTS_DIR / "feature_schema.json").read_text(encoding="utf-8"))
    features = schema["ordered_features"]
    targets = schema["target_labels"]

    val_df = pd.read_csv(PROCESSED_DIR / "val.csv")
    model_bundle = joblib.load(MODELS_DIR / "xgb_final.joblib")
    explainers = build_explainers(model_bundle)

    SHAP_CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    global_summary: Dict[str, List[Dict[str, Any]]] = {}

    for target in targets:
        mask = val_df[target].notna()
        X_va = val_df.loc[mask, features]
        shap_vals = explainers[target].shap_values(X_va)
        if isinstance(shap_vals, list):
            shap_vals = shap_vals[1]
        mean_abs = np.mean(np.abs(shap_vals), axis=0)

        top_idx = np.argsort(mean_abs)[::-1][:10]
        global_summary[target] = [
            {
                "feature": features[i],
                "category": classify_feature_category(features[i]),
                "mean_abs_shap": round(float(mean_abs[i]), 4),
            }
            for i in top_idx
        ]

        # Plot top 10 features bar chart for this nutrient
        nutrient_clean = target.replace("label_", "").replace("_deficiency", "").replace("_", " ").title()
        top_feats = [features[i] for i in top_idx][::-1]
        top_vals = [float(mean_abs[i]) for i in top_idx][::-1]

        fig, ax = plt.subplots(figsize=(8.5, 4.5))
        ax.barh(top_feats, top_vals, color="#2563EB", edgecolor="#1E3A8A", linewidth=0.5)
        ax.set_xlabel("Mean |SHAP Value| (Impact on Log-Odds)")
        ax.set_title(f"Global SHAP Feature Importance: {nutrient_clean} Deficiency Risk")
        plt.tight_layout()
        fig.savefig(SHAP_CHARTS_DIR / f"global_shap_{target.replace('label_', '').replace('_deficiency', '')}.png", dpi=140)
        plt.close(fig)

    (ARTIFACTS_DIR / "global_shap_importance.json").write_text(json.dumps(global_summary, indent=2), encoding="utf-8")
    print(json.dumps(global_summary, indent=2))


if __name__ == "__main__":
    compute_global_shap()
