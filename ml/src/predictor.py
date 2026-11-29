import json
import warnings
from pathlib import Path
from typing import Dict, List, Any

import joblib
import numpy as np
import pandas as pd
import shap

warnings.filterwarnings("ignore")

ROOT = Path(__file__).parent.parent
ARTIFACTS_DIR = ROOT / "data" / "artifacts"
MODELS_DIR = ROOT / "models"

SUPPORTED_DEFICIENCIES = ["iron", "vitamin_d", "vitamin_b12", "calcium", "folate"]
UNSUPPORTED_DEFICIENCIES = ["iodine", "magnesium", "zinc", "vitamin_a", "biotin", "vitamin_k", "vitamin_e", "selenium"]

# ─── ML-001 FIX: Per-deficiency model quality metrics (Scenario B: no-lab inference) ──
# Source: ml/reports/06_model_comparison_and_selection.md, Scenario B table
# These reflect realistic performance when only dietary recall + symptoms are available.
MODEL_QUALITY_METRICS = {
    "iron":       {"recall_no_lab": 0.233, "roc_auc_no_lab": 0.725, "precision_no_lab": 0.406},
    "vitamin_d":  {"recall_no_lab": 0.382, "roc_auc_no_lab": 0.654, "precision_no_lab": 0.521},
    "vitamin_b12":{"recall_no_lab": 0.242, "roc_auc_no_lab": 0.681, "precision_no_lab": 0.533},
    "calcium":    {"recall_no_lab": 0.077, "roc_auc_no_lab": 0.557, "precision_no_lab": 0.500},
    "folate":     {"recall_no_lab": 0.000, "roc_auc_no_lab": 0.523, "precision_no_lab": 0.000},
}

# Minimum recall below which a prediction is flagged as low_confidence.
# A model with recall < 20% misses more than 80% of truly deficient users.
LOW_RECALL_THRESHOLD = 0.20

# ─── ML-002 FIX: Mandatory disclaimer about synthetic training data ──────────
SYNTHETIC_DATA_DISCLAIMER = (
    "IMPORTANT: This model was trained on synthetic NHANES-structured data "
    "and has not been validated against clinically tested human populations. "
    "All risk estimates are for informational and screening purposes only. "
    "They do NOT constitute a medical diagnosis. Please consult a healthcare "
    "professional and obtain a blood test for definitive nutritional assessment."
)

# 20 continuous numeric features expected by the Day 14 StandardScaler
NUMERIC_SCALE_COLS = [
    "age", "bmi",
    "hemoglobin_g_dl", "serum_ferritin_ng_ml", "serum_iron_mcg_dl",
    "tibc_mcg_dl", "vitamin_d_25ohd_ng_ml", "vitamin_b12_pg_ml",
    "serum_calcium_mg_dl", "serum_folate_ng_ml", "rbc_folate_ng_ml",
    "dietary_iron_mg", "dietary_calcium_mg", "dietary_vitamin_d_mcg",
    "dietary_vitamin_b12_mcg", "dietary_folate_mcg", "dietary_vitamin_c_mg",
    "dietary_protein_g", "dietary_calories_kcal", "dietary_fiber_g",
]

TARGET_PRIMARY_NUTRIENT = {
    "iron": "dietary_iron_mg",
    "calcium": "dietary_calcium_mg",
    "vitamin_d": "dietary_vitamin_d_mcg",
    "vitamin_b12": "dietary_vitamin_b12_mcg",
    "folate": "dietary_folate_mcg",
}

class NutritionalRiskPredictor:
    def __init__(self):
        self.models = {}
        self.scalers = {}
        self.explainers = {}
        
        # Load feature names
        with open(ARTIFACTS_DIR / "feature_names_no_lab.json", "r") as f:
            self.final_feature_names = json.load(f)
            
        # Load models, scalers, and initialize SHAP explainers
        for def_name in SUPPORTED_DEFICIENCIES:
            # Models
            model_path = MODELS_DIR / f"xgb_final_{def_name}.pkl"
            if model_path.exists():
                self.models[def_name] = joblib.load(model_path)
                # Initialize SHAP explainer for XGBoost
                self.explainers[def_name] = shap.TreeExplainer(self.models[def_name])
                
            # Scalers (from Day 14, one per deficiency since they were trained on different missing-target splits)
            scaler_path = ARTIFACTS_DIR / f"scaler_{def_name}.pkl"
            if scaler_path.exists():
                self.scalers[def_name] = joblib.load(scaler_path)

    def _preprocess_input(self, input_data: Dict[str, Any], def_name: str) -> pd.DataFrame:
        """Apply the identical preprocessing used during training without injecting arbitrary dummy values."""
        
        # 1. Base values mapping
        # Convert dictionary to DataFrame for easier manipulation
        df = pd.DataFrame([input_data])
        
        # Ensure categorical variables have fallback
        if "activity_level" not in df.columns:
            df["activity_level"] = 0
        else:
            df["activity_level"] = df["activity_level"].fillna(0).astype(int)

        if "dietary_preference" not in df.columns:
            df["dietary_preference"] = 0
        else:
            df["dietary_preference"] = df["dietary_preference"].fillna(0).astype(int)
        
        # Calculate symptom count if not provided directly
        symptom_cols = [c for c in df.columns if c.startswith("symptom_") and c != "symptom_count"]
        if "symptom_count" not in df.columns and symptom_cols:
            df["symptom_count"] = df[symptom_cols].sum(axis=1)
            
        # 2. Scale continuous features
        # Create a df with the 20 columns expected by the scaler
        scale_df = pd.DataFrame(0.0, index=df.index, columns=NUMERIC_SCALE_COLS)
        scaler = self.scalers[def_name]
        mean_series = pd.Series(scaler.mean_, index=scaler.feature_names_in_)
        
        for col in NUMERIC_SCALE_COLS:
            if col in df.columns and pd.notnull(df[col].iloc[0]):
                scale_df[col] = df[col].astype(float)
            else:
                # Use population reference mean so unobserved continuous features
                # have a neutral 0.0 Z-score without injecting arbitrary extreme dummy values
                scale_df[col] = mean_series.get(col, 0.0)
        
        scaled_values = scaler.transform(scale_df)
        
        # Put scaled values back into our main df
        for i, col in enumerate(NUMERIC_SCALE_COLS):
            df[col] = scaled_values[:, i]
            
        # 3. One-hot encoding mapping based on final_feature_names
        # We manually map the OHE columns instead of pd.get_dummies to ensure consistency
        final_df = pd.DataFrame(0.0, index=df.index, columns=self.final_feature_names)
        
        for col in self.final_feature_names:
            if col.startswith("activity_level_"):
                val = int(col.split("_")[-1])
                final_df[col] = (df["activity_level"] == val).astype(float)
            elif col.startswith("dietary_preference_"):
                val = int(col.split("_")[-1])
                final_df[col] = (df["dietary_preference"] == val).astype(float)
            elif col in df.columns:
                final_df[col] = df[col].astype(float)
                
        return final_df

    def _determine_risk_level(self, probability: float) -> str:
        """
        Map probability to a qualitative risk level.
        Thresholds reasoned by distribution of predicted probabilities from XGBoost:
        < 30% : Low Risk
        30-60%: Moderate Risk
        > 60% : High Risk
        """
        if probability < 0.30:
            return "Low"
        elif probability < 0.60:
            return "Moderate"
        else:
            return "High"
            
    def _get_top_contributors(self, shap_values: np.ndarray, feature_names: List[str], top_n: int = 3) -> Dict[str, Any]:
        """Categorize SHAP impacts into dietary, symptom, and demographic groups, including protective factors."""
        # Load display names for frontend-friendly labels
        display_names_path = ARTIFACTS_DIR / "feature_display_names.json"
        display_map = {}
        if display_names_path.exists():
            with open(display_names_path) as f:
                display_map = json.load(f)

        contributors = {"dietary": [], "symptom": [], "demographic": []}
        protective_factors = []
        
        for i, feat in enumerate(feature_names):
            impact = float(shap_values[i])
            disp_name = display_map.get(feat, feat.replace("_", " ").title())
            
            cat_name = "demographic"
            if feat.startswith("dietary_") or feat.startswith("activity_level_"):
                cat_name = "dietary"
            elif feat.startswith("symptom_"):
                cat_name = "symptom"

            if impact > 0:
                item = {
                    "feature": feat,
                    "display_name": disp_name,
                    "description": disp_name,
                    "impact_score": round(impact, 4),
                    "shap_value": round(impact, 4),
                    "category": cat_name,
                    "direction": "increases_risk"
                }
                contributors[cat_name].append(item)
            elif impact < 0:
                # ML-014 FIX: Capture protective factors that reduce deficiency risk
                item = {
                    "feature": feat,
                    "display_name": disp_name,
                    "description": disp_name,
                    "impact_score": round(abs(impact), 4),
                    "shap_value": round(impact, 4),
                    "category": cat_name,
                    "direction": "decreases_risk"
                }
                protective_factors.append(item)
                
        # Sort and take top N per category
        for category in contributors:
            contributors[category] = sorted(contributors[category], key=lambda x: x["impact_score"], reverse=True)[:top_n]
            
        protective_factors = sorted(protective_factors, key=lambda x: x["impact_score"], reverse=True)[:top_n]
        return contributors, protective_factors

    def predict(self, user_data: Dict[str, Any], requested_targets: List[str] = None) -> Dict[str, Any]:
        """Predict multi-label deficiency risks, returning insufficient_data where required inputs are missing.

        ML-001 FIX: Predictions for models with recall < LOW_RECALL_THRESHOLD (20%) are flagged
                    as 'low_confidence' so users are not misled by high-confidence-looking numbers
                    for Calcium and Folate which the model cannot reliably detect without lab data.

        ML-002 FIX: Every successful prediction result includes a synthetic_data_disclaimer
                    to inform users the model was trained on synthetic NHANES-structured data.
        """
        if requested_targets is None:
            requested_targets = SUPPORTED_DEFICIENCIES + UNSUPPORTED_DEFICIENCIES
            
        results = {}
        has_food_entries = user_data.get("_has_food_entries")
        unknown_nutrients = set(user_data.get("_unknown_nutrients", []))
        allow_zero_baseline = user_data.get("_allow_zero_baseline", False)
        
        for target in requested_targets:
            target_key = target.lower().replace(" ", "_")
            
            if target_key in UNSUPPORTED_DEFICIENCIES:
                results[target_key] = {
                    "status": "unsupported",
                    "message": "Nutrient not supported due to lack of reliable clinical biomarker data in training set.",
                    "risk_probability": None,
                    "risk_level": None
                }
                continue
                
            if target_key not in SUPPORTED_DEFICIENCIES:
                results[target_key] = {
                    "status": "error",
                    "message": f"Unknown target '{target}'",
                    "risk_probability": None,
                    "risk_level": None
                }
                continue
                
            # It's a supported deficiency
            model = self.models.get(target_key)
            explainer = self.explainers.get(target_key)
            
            if not model:
                results[target_key] = {"status": "error", "message": "Model artifact missing"}
                continue

            # Check for insufficient data
            if has_food_entries is False and not allow_zero_baseline:
                results[target_key] = {
                    "status": "insufficient_data",
                    "message": f"No food diary entries logged for the evaluated date. At least one meal must be logged to assess {target_key.replace('_', ' ').title()} deficiency risk.",
                    "risk_probability": None,
                    "risk_level": None,
                    "missing_inputs": ["food_diary_entries"],
                }
                continue

            primary_nutrient = TARGET_PRIMARY_NUTRIENT.get(target_key)
            if primary_nutrient and (primary_nutrient in unknown_nutrients) and not allow_zero_baseline:
                nutrient_display = primary_nutrient.replace("dietary_", "").replace("_", " ").title()
                results[target_key] = {
                    "status": "insufficient_data",
                    "message": f"Dietary intake for {nutrient_display} was not recorded in food diary records. Dietary intake data is required for risk assessment.",
                    "risk_probability": None,
                    "risk_level": None,
                    "missing_inputs": [primary_nutrient],
                }
                continue
                
            # 1. Preprocess
            X_df = self._preprocess_input(user_data, target_key)
            
            # 2. Predict Probability
            proba = float(model.predict_proba(X_df)[0, 1])
            risk_level = self._determine_risk_level(proba)
            
            # 3. Explainability (SHAP)
            shap_values = explainer.shap_values(X_df)[0]
            contributors, protective_factors = self._get_top_contributors(shap_values, self.final_feature_names)
            
            # Flatten top contributors sorted by impact score
            flat_top = []
            for cat, items in contributors.items():
                for it in items:
                    flat_top.append(it)
            flat_top = sorted(flat_top, key=lambda x: x["impact_score"], reverse=True)

            # ── ML-001 FIX: Check model confidence based on stored recall metrics ──────
            quality = MODEL_QUALITY_METRICS.get(target_key, {})
            recall = quality.get("recall_no_lab", 1.0)
            roc_auc = quality.get("roc_auc_no_lab", 1.0)
            is_low_confidence = recall < LOW_RECALL_THRESHOLD

            if is_low_confidence:
                # Flag as low_confidence — do NOT return "success" which implies the number is reliable
                outcome_status = "low_confidence"
                outcome_message = (
                    f"The model cannot reliably detect {target_key.replace('_', ' ').title()} "
                    f"deficiency without blood test data. Without lab biomarkers, recall is only "
                    f"{recall:.0%} (misses {(1-recall):.0%} of truly deficient individuals). "
                    f"The probability shown is provided for reference but should NOT be used "
                    f"for clinical decision-making. A blood test is required for accurate assessment."
                )
            else:
                outcome_status = "success"
                outcome_message = "Risk estimate generated from dietary intake and symptoms."

            results[target_key] = {
                "status": outcome_status,
                "message": outcome_message,
                "risk_probability": round(proba, 4),
                "risk_level": risk_level if not is_low_confidence else "Unknown",
                "model_confidence": {
                    "recall_no_lab": recall,
                    "roc_auc_no_lab": roc_auc,
                    "is_low_confidence": is_low_confidence,
                    "note": (
                        "Metrics reflect performance without blood biomarkers (diet + symptoms only). "
                        "Values sourced from ml/reports/06_model_comparison_and_selection.md."
                    ),
                },
                "contributors": contributors,
                "top_contributors": flat_top,
                "protective_factors": protective_factors,
                # ── ML-002 FIX: Mandatory synthetic-data disclaimer on every result ──
                "disclaimer": "This is a statistical risk estimate and NOT a medical diagnosis.",
                "synthetic_data_disclaimer": SYNTHETIC_DATA_DISCLAIMER,
            }
            
        return results

if __name__ == "__main__":
    # Quick test
    sample = {
        "age": 35, "gender": 0, "bmi": 24.5, "is_pregnant": 0, "is_smoker": 0,
        "activity_level": 1, "dietary_preference": 2, # vegan
        "dietary_iron_mg": 5.0, "dietary_calcium_mg": 500, "dietary_vitamin_d_mcg": 2.0,
        "dietary_vitamin_b12_mcg": 0.5, "dietary_folate_mcg": 200, "dietary_vitamin_c_mg": 40,
        "dietary_protein_g": 45, "dietary_calories_kcal": 1500, "dietary_fiber_g": 10,
        "symptom_fatigue": 1, "symptom_tingling": 1, "symptom_hair_loss": 0,
        "symptom_skin_issues": 0, "symptom_muscle_weakness": 0, "symptom_mood_low": 1,
        "symptom_bone_pain": 0, "symptom_cold_intolerance": 1
    }
    
    predictor = NutritionalRiskPredictor()
    res = predictor.predict(sample, ["iron", "vitamin_b12", "zinc"])
    print(json.dumps(res, indent=2))
