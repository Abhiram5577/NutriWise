"""
Feature Engineering & Preprocessing Pipeline for NutriWise Milestone 2.

Loads `ml/data/processed/nhanes_cleaned.csv`, excludes all 7 reference
laboratory columns from X (zero data leakage), engineers domain-specific
nutritional & clinical features computable from NutriWise PostgreSQL user data,
performs a leak-free 70% Train / 15% Validation / 15% Test split, fits
preprocessing strictly on Train, and saves:
  - `ml/data/processed/train.csv`, `val.csv`, `test.csv`
  - `ml/data/artifacts/preprocessor.joblib`
  - `ml/data/artifacts/feature_schema.json`

Usage:
    python ml/src/feature_engineering.py
"""

import json
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ML_DIR = Path(__file__).resolve().parents[1]
CLEANED_CSV = ML_DIR / "data" / "processed" / "nhanes_cleaned.csv"
PROCESSED_DIR = ML_DIR / "data" / "processed"
ARTIFACTS_DIR = ML_DIR / "data" / "artifacts"

REFERENCE_LAB_COLS: List[str] = [
    "CBC_LBXHGB", "CBC_LBXMCVSI", "FERTIN_LBXFER",
    "FETIB_LBXIRN", "FETIB_LBDPCT", "FOLATE_LBDRFO", "BIOPRO_LBXSCA",
]

TARGET_COLS: List[str] = [
    "label_iron_deficiency",
    "label_folate_deficiency",
    "label_calcium_deficiency",
    "label_vitamin_d_deficiency",
    "label_vitamin_b12_deficiency",
    "label_magnesium_deficiency",
    "label_zinc_deficiency",
    "label_vitamin_a_deficiency",
    "label_vitamin_c_deficiency",
    "label_vitamin_b6_deficiency",
]

RDA_REFERENCE_CONSTANTS: Dict[str, dict] = {
    "iron_mg": {"male": 8.0, "female_18_50": 18.0, "female_51_plus": 8.0, "pregnant": 27.0, "unit": "mg"},
    "vitamin_d_mcg": {"age_18_70": 15.0, "age_71_plus": 20.0, "unit": "mcg"},
    "vitamin_b12_mcg": {"adult": 2.4, "pregnant": 2.6, "unit": "mcg"},
    "calcium_mg": {"adult_18_50_m70": 1000.0, "female_51_plus_male_71_plus": 1200.0, "unit": "mg"},
    "folate_mcg": {"adult": 400.0, "pregnant": 600.0, "unit": "mcg"},
    "magnesium_mg": {"male_18_30": 400.0, "male_31_plus": 420.0, "female_18_30": 310.0, "female_31_plus": 320.0, "pregnant": 350.0, "unit": "mg"},
    "zinc_mg": {"male": 11.0, "female": 8.0, "pregnant": 11.0, "unit": "mg"},
    "vitamin_a_mcg": {"male": 900.0, "female": 700.0, "pregnant": 770.0, "unit": "mcg"},
    "vitamin_c_mg": {"male": 90.0, "female": 75.0, "pregnant": 85.0, "unit": "mg"},
    "vitamin_b6_mg": {"age_18_50": 1.3, "male_51_plus": 1.7, "female_51_plus": 1.5, "pregnant": 1.9, "unit": "mg"},
}


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute domain-specific nutritional, interaction, and symptom burden features."""
    out = df.copy()
    age = out["age"]
    is_male = out["gender"] == 1
    is_female = out["gender"] == 0
    is_preg = out["is_pregnant"] == 1

    # 1. Sex/age/pregnancy-adjusted RDA adequacy ratios (intake / RDA)
    iron_rda = np.where(is_preg, 27.0, np.where(is_male | (age >= 51), 8.0, 18.0))
    vitd_rda = np.where(age >= 71, 20.0, 15.0)
    vb12_rda = np.where(is_preg, 2.6, 2.4)
    calc_rda = np.where((is_female & (age >= 51)) | (is_male & (age >= 71)), 1200.0, 1000.0)
    fol_rda = np.where(is_preg, 600.0, 400.0)
    magn_rda = np.where(
        is_preg, 350.0,
        np.where(is_male, np.where(age <= 30, 400.0, 420.0), np.where(age <= 30, 310.0, 320.0)),
    )
    zinc_rda = np.where(is_male | is_preg, 11.0, 8.0)
    vara_rda = np.where(is_male, 900.0, np.where(is_preg, 770.0, 700.0))
    vc_rda = np.where(is_male, 90.0, np.where(is_preg, 85.0, 75.0))
    vb6_rda = np.where(is_preg, 1.9, np.where(age <= 50, 1.3, np.where(is_male, 1.7, 1.5)))

    out["iron_rda_ratio"] = out["iron_mg"] / iron_rda
    out["vitamin_d_rda_ratio"] = out["vitamin_d_mcg"] / vitd_rda
    out["vitamin_b12_rda_ratio"] = out["vitamin_b12_mcg"] / vb12_rda
    out["calcium_rda_ratio"] = out["calcium_mg"] / calc_rda
    out["folate_rda_ratio"] = out["folate_mcg"] / fol_rda
    out["magnesium_rda_ratio"] = out["magnesium_mg"] / magn_rda
    out["zinc_rda_ratio"] = out["zinc_mg"] / zinc_rda
    out["vitamin_a_rda_ratio"] = out["vitamin_a_mcg"] / vara_rda
    out["vitamin_c_rda_ratio"] = out["vitamin_c_mg"] / vc_rda
    out["vitamin_b6_rda_ratio"] = out["vitamin_b6_mg"] / vb6_rda

    # 2. Nutrient density per 1,000 kcal
    kcal_1000 = np.maximum(out["calories"] / 1000.0, 0.1)
    density_map = {
        "protein_g": "protein_per_1000kcal",
        "fiber_g": "fiber_per_1000kcal",
        "iron_mg": "iron_per_1000kcal",
        "calcium_mg": "calcium_per_1000kcal",
        "vitamin_d_mcg": "vitamin_d_per_1000kcal",
        "vitamin_b12_mcg": "vitamin_b12_per_1000kcal",
        "folate_mcg": "folate_per_1000kcal",
        "magnesium_mg": "magnesium_per_1000kcal",
        "zinc_mg": "zinc_per_1000kcal",
        "vitamin_a_mcg": "vitamin_a_per_1000kcal",
        "vitamin_c_mg": "vitamin_c_per_1000kcal",
        "vitamin_b6_mg": "vitamin_b6_per_1000kcal",
    }
    for src, dst in density_map.items():
        out[dst] = out[src] / kcal_1000

    # 3. Nutrient interaction ratios
    out["vitamin_c_to_iron_ratio"] = out["vitamin_c_mg"] / np.maximum(out["iron_mg"], 0.1)
    out["calcium_to_magnesium_ratio"] = out["calcium_mg"] / np.maximum(out["magnesium_mg"], 1.0)
    out["protein_per_kg"] = out["protein_g"] / np.maximum(out["weight_kg"], 30.0)

    # 4. Normalized symptom burden features (0-3 NutriWise scale)
    symptom_score_cols = [
        "symptom_fatigue_score",
        "symptom_sleep_trouble_score",
        "symptom_mood_low_score",
        "symptom_appetite_score",
        "symptom_concentration_score",
    ]
    out["symptom_total_burden"] = out[symptom_score_cols].sum(axis=1)
    out["symptom_mean_severity"] = out[symptom_score_cols].mean(axis=1)
    out["symptom_fatigue_flag"] = (out["symptom_fatigue_score"] >= 2).astype(int)
    out["sleep_deficit_flag"] = (out["sleep_hours_weekday"] < 7.0).astype(int)

    return out


def main() -> None:
    df = pd.read_csv(CLEANED_CSV)

    # Strictly drop all 7 reference lab columns before feature engineering / X construction
    df_nolab = df.drop(columns=[c for c in REFERENCE_LAB_COLS if c in df.columns]).copy()
    df_feat = engineer_features(df_nolab)

    binary_features: List[str] = [
        "gender",
        "is_pregnant",
        "symptom_anemia_history",
        "symptom_thyroid_history",
        "symptom_fatigue_flag",
        "sleep_deficit_flag",
    ]
    exclude_cols = {"SEQN", *TARGET_COLS}
    all_feature_cols = [c for c in df_feat.columns if c not in exclude_cols]
    continuous_features = [c for c in all_feature_cols if c not in binary_features]

    # Verify zero reference lab columns in X and zero NaNs in X
    assert not any(c in all_feature_cols for c in REFERENCE_LAB_COLS), "Lab leakage detected!"
    assert int(df_feat[all_feature_cols].isna().sum().sum()) == 0, "NaNs found in X!"

    # Leak-free 70% Train / 15% Val / 15% Test split (stratified on label_iron_deficiency)
    strat_col = df_feat["label_iron_deficiency"].fillna(-1).astype(int)
    train_df, temp_df = train_test_split(
        df_feat, test_size=0.30, random_state=42, stratify=strat_col
    )
    strat_temp = temp_df["label_iron_deficiency"].fillna(-1).astype(int)
    val_df, test_df = train_test_split(
        temp_df, test_size=0.50, random_state=42, stratify=strat_temp
    )

    # Fit preprocessor strictly on Train
    ordered_features = continuous_features + binary_features
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), continuous_features),
            ("bin", "passthrough", binary_features),
        ],
        remainder="drop",
    )
    X_train = preprocessor.fit_transform(train_df[ordered_features])
    X_val = preprocessor.transform(val_df[ordered_features])
    X_test = preprocessor.transform(test_df[ordered_features])

    def build_split_frame(X_arr: np.ndarray, src_df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(X_arr, columns=ordered_features, index=src_df.index)
        out.insert(0, "SEQN", src_df["SEQN"].values)
        for t in TARGET_COLS:
            out[t] = src_df[t].values
        return out

    train_out = build_split_frame(X_train, train_df)
    val_out = build_split_frame(X_val, val_df)
    test_out = build_split_frame(X_test, test_df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    train_out.to_csv(PROCESSED_DIR / "train.csv", index=False)
    val_out.to_csv(PROCESSED_DIR / "val.csv", index=False)
    test_out.to_csv(PROCESSED_DIR / "test.csv", index=False)

    joblib.dump(preprocessor, ARTIFACTS_DIR / "preprocessor.joblib")

    schema = {
        "total_features": len(ordered_features),
        "continuous_features": continuous_features,
        "binary_features": binary_features,
        "ordered_features": ordered_features,
        "target_labels": TARGET_COLS,
        "excluded_reference_labs": REFERENCE_LAB_COLS,
        "split_sizes": {
            "train": int(len(train_out)),
            "val": int(len(val_out)),
            "test": int(len(test_out)),
            "total": int(len(df_feat)),
        },
        "rda_reference_constants": RDA_REFERENCE_CONSTANTS,
    }
    (ARTIFACTS_DIR / "feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")

    print(json.dumps({
        "total_features_X": len(ordered_features),
        "continuous_features": len(continuous_features),
        "binary_features": len(binary_features),
        "split_sizes": schema["split_sizes"],
        "lab_columns_in_X": [c for c in ordered_features if c in REFERENCE_LAB_COLS],
        "nan_count_in_X_train": int(train_out[ordered_features].isna().sum().sum()),
        "nan_count_in_X_val": int(val_out[ordered_features].isna().sum().sum()),
        "nan_count_in_X_test": int(test_out[ordered_features].isna().sum().sum()),
    }, indent=2))


if __name__ == "__main__":
    main()
