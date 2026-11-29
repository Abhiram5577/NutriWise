"""
Data Cleaning & Standardization Pipeline for NutriWise Milestone 2.

Reads `ml/data/raw/nhanes_merged_raw.csv`, cleans NHANES sentinel codes,
drops incomplete/zero-calorie Day 1 dietary recalls, computes 2-day averaged
dietary intakes standardized to NutriWise units, winsorizes extreme upper
dietary outliers at the 99th percentile, imputes missing predictor features
(without imputing target labels), refines/validates all 10 binary deficiency
target labels, and outputs `ml/data/processed/nhanes_cleaned.csv`.

Usage:
    python ml/src/clean_nhanes.py
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parents[1]
RAW_CSV = ML_DIR / "data" / "raw" / "nhanes_merged_raw.csv"
PROCESSED_CSV = ML_DIR / "data" / "processed" / "nhanes_cleaned.csv"

# Standardized NutriWise dietary intake columns mapped from (Day 1, Day 2)
DIETARY_MAPPING: Dict[str, Tuple[str, str]] = {
    "calories": ("DR1TOT_DR1TKCAL", "DR2TOT_DR2TKCAL"),
    "protein_g": ("DR1TOT_DR1TPROT", "DR2TOT_DR2TPROT"),
    "carbs_g": ("DR1TOT_DR1TCARB", "DR2TOT_DR2TCARB"),
    "fat_g": ("DR1TOT_DR1TTFAT", "DR2TOT_DR2TTFAT"),
    "fiber_g": ("DR1TOT_DR1TFIBE", "DR2TOT_DR2TFIBE"),
    "iron_mg": ("DR1TOT_DR1TIRON", "DR2TOT_DR2TIRON"),
    "vitamin_d_mcg": ("DR1TOT_DR1TVD", "DR2TOT_DR2TVD"),
    "vitamin_b12_mcg": ("DR1TOT_DR1TVB12", "DR2TOT_DR2TVB12"),
    "calcium_mg": ("DR1TOT_DR1TCALC", "DR2TOT_DR2TCALC"),
    "folate_mcg": ("DR1TOT_DR1TFOLA", "DR2TOT_DR2TFOLA"),
    "magnesium_mg": ("DR1TOT_DR1TMAGN", "DR2TOT_DR2TMAGN"),
    "zinc_mg": ("DR1TOT_DR1TZINC", "DR2TOT_DR2TZINC"),
    "vitamin_a_mcg": ("DR1TOT_DR1TVARA", "DR2TOT_DR2TVARA"),
    "vitamin_c_mg": ("DR1TOT_DR1TVC", "DR2TOT_DR2TVC"),
    "vitamin_b6_mg": ("DR1TOT_DR1TVB6", "DR2TOT_DR2TVB6"),
}

SENTINEL_7_9_COLS: List[str] = [
    "DPQ_DPQ010", "DPQ_DPQ020", "DPQ_DPQ030", "DPQ_DPQ040", "DPQ_DPQ050",
    "DPQ_DPQ060", "DPQ_DPQ070", "DPQ_DPQ080", "DPQ_DPQ090", "DPQ_DPQ100",
    "MCQ_MCQ053", "MCQ_MCQ160M", "DEMO_DMDEDUC2",
    "SLQ_SLQ300", "SLQ_SLQ310", "SLQ_SLQ320", "SLQ_SLQ330",
]
SENTINEL_77_99_COLS: List[str] = ["DEMO_DMDMARTZ"]
SENTINEL_SLEEP_COLS: List[str] = ["SLQ_SLD012", "SLQ_SLD013"]


def replace_sentinels(df: pd.DataFrame) -> Dict[str, int]:
    """Replace NHANES sentinel codes (7/9, 77/99, 7777/9999) with NaN."""
    counts: Dict[str, int] = {}
    for col in SENTINEL_7_9_COLS:
        if col in df.columns:
            mask = df[col].isin([7, 9])
            if mask.any():
                counts[col] = int(mask.sum())
                df.loc[mask, col] = np.nan

    for col in SENTINEL_77_99_COLS:
        if col in df.columns:
            mask = df[col].isin([77, 99])
            if mask.any():
                counts[col] = int(mask.sum())
                df.loc[mask, col] = np.nan

    for col in SENTINEL_SLEEP_COLS:
        if col in df.columns:
            mask = df[col].isin([77, 99, 7777, 9999])
            if mask.any():
                counts[col] = int(mask.sum())
                df.loc[mask, col] = np.nan
    return counts


def derive_refined_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Derive/validate all 10 binary deficiency target labels (0, 1, or NaN)."""
    age = df["age"]
    is_male = df["gender"] == 1
    is_female = df["gender"] == 0
    is_pregnant = df["is_pregnant"] == 1

    # 1. Iron (Lab-backed: Hgb, Ferritin, TSAT)
    hgb = df["CBC_LBXHGB"]
    fer = df["FERTIN_LBXFER"]
    pct = df["FETIB_LBDPCT"]
    has_iron_lab = hgb.notna() | fer.notna() | pct.notna()
    hgb_thresh = np.where(is_male, 13.0, np.where(is_pregnant, 11.0, 12.0))
    iron_pos = (hgb < hgb_thresh) | (fer < 15.0) | (pct < 16.0)
    df["label_iron_deficiency"] = np.where(has_iron_lab, iron_pos.astype(float), np.nan)

    # 2. Folate (Refined: WHO RBC Folate <140 ng/mL OR Dietary Folate below NIH EAR <320 mcg/d, <520 preg)
    rbc_fol = df["FOLATE_LBDRFO"]
    fol_ear = np.where(is_pregnant, 520.0, 320.0)
    has_fol = rbc_fol.notna() | df["folate_mcg"].notna()
    fol_pos = (rbc_fol < 140.0) | (df["folate_mcg"] < fol_ear)
    df["label_folate_deficiency"] = np.where(has_fol, fol_pos.astype(float), np.nan)

    # 3. Calcium (Serum Ca <8.5 mg/dL OR NIH EAR <800 / <1000 mg/d)
    sca = df["BIOPRO_LBXSCA"]
    calc_ear = np.where((is_female & (age >= 51)) | (is_male & (age >= 71)), 1000.0, 800.0)
    has_calc = sca.notna() | df["calcium_mg"].notna()
    calc_pos = (sca < 8.5) | (df["calcium_mg"] < calc_ear)
    df["label_calcium_deficiency"] = np.where(has_calc, calc_pos.astype(float), np.nan)

    # 4. Vitamin D (Refined: Severe dietary Vitamin D inadequacy <5.0 mcg/day [<200 IU/day])
    df["label_vitamin_d_deficiency"] = np.where(
        df["vitamin_d_mcg"].notna(),
        (df["vitamin_d_mcg"] < 5.0).astype(float),
        np.nan,
    )

    # 5. Vitamin B12 (NIH EAR <2.0 mcg/d, <2.2 preg, OR MCV >100 fL)
    mcv = df["CBC_LBXMCVSI"]
    vb12_ear = np.where(is_pregnant, 2.2, 2.0)
    has_b12 = df["vitamin_b12_mcg"].notna() | mcv.notna()
    b12_pos = (df["vitamin_b12_mcg"] < vb12_ear) | (mcv > 100.0)
    df["label_vitamin_b12_deficiency"] = np.where(has_b12, b12_pos.astype(float), np.nan)

    # 6. Magnesium (NIH EAR)
    magn_ear = np.where(
        is_male,
        np.where(age <= 30, 330.0, 350.0),
        np.where(age <= 30, 255.0, 265.0),
    )
    df["label_magnesium_deficiency"] = np.where(
        df["magnesium_mg"].notna(), (df["magnesium_mg"] < magn_ear).astype(float), np.nan
    )

    # 7. Zinc (NIH EAR)
    zinc_ear = np.where(is_male, 9.4, np.where(is_pregnant, 9.5, 6.8))
    df["label_zinc_deficiency"] = np.where(
        df["zinc_mg"].notna(), (df["zinc_mg"] < zinc_ear).astype(float), np.nan
    )

    # 8. Vitamin A (NIH EAR)
    vara_ear = np.where(is_male, 625.0, np.where(is_pregnant, 550.0, 500.0))
    df["label_vitamin_a_deficiency"] = np.where(
        df["vitamin_a_mcg"].notna(), (df["vitamin_a_mcg"] < vara_ear).astype(float), np.nan
    )

    # 9. Vitamin C (NIH EAR)
    vc_ear = np.where(is_male, 75.0, np.where(is_pregnant, 70.0, 60.0))
    df["label_vitamin_c_deficiency"] = np.where(
        df["vitamin_c_mg"].notna(), (df["vitamin_c_mg"] < vc_ear).astype(float), np.nan
    )

    # 10. Vitamin B6 (NIH EAR)
    vb6_ear = np.where(
        is_pregnant, 1.6, np.where(age <= 50, 1.1, np.where(is_male, 1.4, 1.3))
    )
    df["label_vitamin_b6_deficiency"] = np.where(
        df["vitamin_b6_mg"].notna(), (df["vitamin_b6_mg"] < vb6_ear).astype(float), np.nan
    )
    return df


def main() -> None:
    raw = pd.read_csv(RAW_CSV, low_memory=False)
    raw_shape = raw.shape

    # 1. Deduplicate SEQN
    raw = raw.drop_duplicates(subset=["SEQN"], keep="first").copy()
    after_dedup = len(raw)

    # 2. Drop incomplete or zero-kcal Day 1 dietary recalls
    valid_diet_mask = raw["DR1TOT_DR1TKCAL"].notna() & (raw["DR1TOT_DR1TKCAL"] > 0)
    df = raw[valid_diet_mask].copy()
    after_diet_filter = len(df)

    # 3. Replace NHANES sentinel codes with NaN
    sentinel_counts = replace_sentinels(df)

    # 4. Build standardized Health Profile columns
    df["age"] = df["DEMO_RIDAGEYR"].astype(float)
    df["gender"] = np.where(df["DEMO_RIAGENDR"] == 1, 1, 0)  # 1=Male, 0=Female
    df["is_pregnant"] = np.where(
        (df["gender"] == 0) & (df["age"] <= 49) & (df["DEMO_RIDEXPRG"] == 1),
        1,
        0,
    )
    df["height_cm"] = df["BMX_BMXHT"]
    df["weight_kg"] = df["BMX_BMXWT"]
    df["bmi"] = df["BMX_BMXBMI"]

    # Impute anthropometrics using sex + age_group median
    df["_age_grp"] = pd.cut(df["age"], bins=[17, 29, 44, 59, 120], labels=["18-29", "30-44", "45-59", "60+"])
    anthro_imputed: Dict[str, int] = {}
    for col in ["height_cm", "weight_kg", "bmi"]:
        miss_before = int(df[col].isna().sum())
        df[col] = df[col].fillna(df.groupby(["gender", "_age_grp"], observed=False)[col].transform("median"))
        df[col] = df[col].fillna(df[col].median())
        anthro_imputed[col] = miss_before
    df.drop(columns=["_age_grp"], inplace=True)

    # 5. Build standardized 2-day averaged dietary intake columns
    for std_col, (d1_col, d2_col) in DIETARY_MAPPING.items():
        df[std_col] = pd.concat([df[d1_col], df[d2_col]], axis=1).mean(axis=1, skipna=True)

    # 6. Derive & validate all 10 binary deficiency labels BEFORE upper-tail winsorization
    df = derive_refined_labels(df)

    # 7. Winsorize extreme upper dietary recall outliers at the 99th percentile
    winsor_caps: Dict[str, float] = {}
    for std_col in DIETARY_MAPPING:
        cap = float(df[std_col].quantile(0.99))
        winsor_caps[std_col] = round(cap, 3)
        df[std_col] = df[std_col].clip(lower=0.0, upper=cap)

    # 8. Standardize & impute symptom proxies (mode/0 for DPQ/MCQ, median for sleep hours)
    df["symptom_fatigue_score"] = df["DPQ_DPQ040"].fillna(0.0)
    df["symptom_sleep_trouble_score"] = df["DPQ_DPQ030"].fillna(0.0)
    df["symptom_mood_low_score"] = df["DPQ_DPQ020"].fillna(0.0)
    df["symptom_appetite_score"] = df["DPQ_DPQ050"].fillna(0.0)
    df["symptom_concentration_score"] = df["DPQ_DPQ070"].fillna(0.0)
    df["symptom_anemia_history"] = np.where(df["MCQ_MCQ053"] == 1, 1, 0)
    df["symptom_thyroid_history"] = np.where(df["MCQ_MCQ160M"] == 1, 1, 0)
    df["sleep_hours_weekday"] = df["SLQ_SLD012"].fillna(df["SLQ_SLD012"].median())

    # 9. Select clean, standardized output schema (ID + Features + Reference Labs + Labels)
    feature_cols = (
        ["SEQN", "age", "gender", "is_pregnant", "height_cm", "weight_kg", "bmi"]
        + list(DIETARY_MAPPING.keys())
        + [
            "symptom_fatigue_score", "symptom_sleep_trouble_score",
            "symptom_mood_low_score", "symptom_appetite_score",
            "symptom_concentration_score", "symptom_anemia_history",
            "symptom_thyroid_history", "sleep_hours_weekday",
        ]
    )
    lab_ref_cols = [
        "CBC_LBXHGB", "CBC_LBXMCVSI", "FERTIN_LBXFER",
        "FETIB_LBXIRN", "FETIB_LBDPCT", "FOLATE_LBDRFO", "BIOPRO_LBXSCA",
    ]
    label_cols = [c for c in df.columns if c.startswith("label_")]

    cleaned = df[feature_cols + lab_ref_cols + label_cols].copy()
    PROCESSED_CSV.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(PROCESSED_CSV, index=False)

    label_summary = {}
    for col in label_cols:
        valid = cleaned[col].dropna()
        pos = int((valid == 1).sum())
        tot = int(len(valid))
        label_summary[col] = {
            "positive": pos,
            "negative": int(tot - pos),
            "evaluated": tot,
            "missing": int(cleaned[col].isna().sum()),
            "prevalence_pct": round((pos / tot) * 100, 2) if tot > 0 else 0.0,
        }

    summary = {
        "before_shape": {"rows": int(raw_shape[0]), "columns": int(raw_shape[1])},
        "after_dedup_rows": after_dedup,
        "after_diet_filter_rows": after_diet_filter,
        "after_shape": {"rows": int(cleaned.shape[0]), "columns": int(cleaned.shape[1])},
        "feature_missing_after_cleaning": int(cleaned[feature_cols].isna().sum().sum()),
        "sentinel_codes_replaced": sentinel_counts,
        "anthro_imputed_counts": anthro_imputed,
        "winsorization_99th_caps": winsor_caps,
        "label_distribution": label_summary,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
