"""
NHANES Dataset Collection, Merging, and Clinical Label Derivation
(2017-March 2020 Pre-Pandemic Cycle `P_*`, plus `VID_J` & `VITB12_H` lab references).

Purpose
-------
1. Download official public CDC NHANES `.xpt` files into `ml/data/raw/` if missing.
2. Load each `.xpt` file via `pd.read_sas(..., format="xport")`.
3. Filter `P_DEMO` to adult respondents (`RIDAGEYR >= 18`) and left-join all
   2017-March 2020 Body Measures, Day 1 & Day 2 Dietary Intakes, Laboratory
   Biomarkers, and Questionnaire Symptom Proxies on `SEQN`.
4. Derive explicit binary deficiency labels (`0`/`1`, `NaN` when source inputs are
   missing) using WHO/NIH clinical & EAR thresholds for 10 target micronutrients:
   Iron, Vitamin D, Vitamin B12, Calcium, Folate, Magnesium, Zinc,
   Vitamin A, Vitamin C, and Vitamin B6.
5. Save the merged raw dataset to `ml/data/raw/nhanes_merged_raw.csv` and emit a
   JSON summary of row/column counts and label prevalence.

Usage
-----
    .\\backend\\venv\\Scripts\\python.exe ml\\src\\collect_nhanes.py
"""

import json
import sys
from pathlib import Path
from typing import Dict, Optional

import httpx
import numpy as np
import pandas as pd

CDC_2017_BASE = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles"
CDC_2013_BASE = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles"

# 2017-March 2020 Pre-Pandemic tables merged on SEQN
P_TABLES: Dict[str, str] = {
    "DEMO": "P_DEMO.xpt",       # Demographics
    "BMX": "P_BMX.xpt",         # Body Measures
    "DR1TOT": "P_DR1TOT.xpt",   # Day 1 Dietary Nutrient Totals
    "DR2TOT": "P_DR2TOT.xpt",   # Day 2 Dietary Nutrient Totals
    "CBC": "P_CBC.xpt",         # Complete Blood Count
    "FERTIN": "P_FERTIN.xpt",   # Ferritin
    "FETIB": "P_FETIB.xpt",     # Serum Iron & TIBC
    "FOLATE": "P_FOLATE.xpt",   # RBC Folate
    "BIOPRO": "P_BIOPRO.xpt",   # Standard Biochemistry Profile
    "DPQ": "P_DPQ.xpt",         # Mental Health / Fatigue / Sleep / Mood Proxies
    "MCQ": "P_MCQ.xpt",         # Medical Conditions (Anemia, Thyroid, etc.)
    "SLQ": "P_SLQ.xpt",         # Sleep Disorders
}

# Reference lab modules from earlier cycles (different SEQN pools; not joined to P_DEMO)
REFERENCE_LAB_FILES: Dict[str, str] = {
    "VID_J.xpt": f"{CDC_2017_BASE}/VID_J.xpt",       # 2017-2018 Serum 25(OH)D
    "VITB12_H.xpt": f"{CDC_2013_BASE}/VITB12_H.xpt", # 2013-2014 Serum Vitamin B12
}

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
OUTPUT_CSV = RAW_DIR / "nhanes_merged_raw.csv"


def ensure_file(filename: str, url: str) -> Optional[Path]:
    """Return local path to XPT file, downloading from CDC if missing."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for existing in RAW_DIR.iterdir():
        if existing.is_file() and existing.name.lower() == filename.lower():
            return existing

    try:
        print(f"[INFO] Downloading {filename} from {url} ...", file=sys.stderr)
        resp = httpx.get(url, follow_redirects=True, timeout=60.0)
        if resp.status_code == 200:
            target = RAW_DIR / filename
            target.write_bytes(resp.content)
            print(f"[INFO] Saved {target.name} ({len(resp.content):,} bytes)", file=sys.stderr)
            return target
        print(f"[WARN] {filename} returned HTTP {resp.status_code}; skipping.", file=sys.stderr)
    except Exception as exc:
        print(f"[WARN] Could not download {filename}: {exc}", file=sys.stderr)
    return None


def load_xpt(prefix: str, filename: str, url: str) -> Optional[pd.DataFrame]:
    """Load an XPT file and prefix non-SEQN columns with the table prefix."""
    path = ensure_file(filename, url)
    if path is None:
        return None
    df = pd.read_sas(path, format="xport")
    df = df.dropna(subset=["SEQN"]).copy()
    df["SEQN"] = df["SEQN"].astype(int)
    if df["SEQN"].duplicated().any():
        df = df.drop_duplicates(subset=["SEQN"], keep="first")
    if prefix:
        df = df.rename(columns={c: f"{prefix}_{c}" for c in df.columns if c != "SEQN"})
    return df


def avg_two_days(df: pd.DataFrame, col1: str, col2: str) -> pd.Series:
    """Average Day 1 and Day 2 dietary intake when both exist; otherwise use available day."""
    s1 = df[col1] if col1 in df.columns else pd.Series(np.nan, index=df.index)
    s2 = df[col2] if col2 in df.columns else pd.Series(np.nan, index=df.index)
    return pd.concat([s1, s2], axis=1).mean(axis=1, skipna=True)


def derive_deficiency_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Derive explicit binary (0/1) WHO/NIH deficiency labels for 10 micronutrients."""
    age = df["DEMO_RIDAGEYR"]
    sex = df["DEMO_RIAGENDR"]  # 1=Male, 2=Female
    is_male = sex == 1
    is_female = sex == 2
    is_pregnant = df.get("DEMO_RIDEXPRG", pd.Series(np.nan, index=df.index)) == 1

    # 1. Iron Deficiency / Anemia (WHO: Hgb <13 M, <12 F, <11 Preg; Ferritin <15 ng/mL; TSAT <16%)
    hgb = df.get("CBC_LBXHGB", pd.Series(np.nan, index=df.index))
    fer = df.get("FERTIN_LBXFER", pd.Series(np.nan, index=df.index))
    pct = df.get("FETIB_LBDPCT", pd.Series(np.nan, index=df.index))
    has_iron_lab = hgb.notna() | fer.notna() | pct.notna()
    hgb_thresh = np.where(is_male, 13.0, np.where(is_pregnant, 11.0, 12.0))
    iron_pos = (hgb < hgb_thresh) | (fer < 15.0) | (pct < 16.0)
    df["label_iron_deficiency"] = np.where(has_iron_lab, iron_pos.astype(float), np.nan)

    # 2. Folate Deficiency (WHO: RBC Folate < 140 ng/mL)
    rbc_fol = df.get("FOLATE_LBDRFO", pd.Series(np.nan, index=df.index))
    df["label_folate_deficiency"] = np.where(rbc_fol.notna(), (rbc_fol < 140.0).astype(float), np.nan)

    # 3. Calcium Deficiency (Clinical hypocalcemia <8.5 mg/dL OR NIH EAR dietary inadequacy)
    sca = df.get("BIOPRO_LBXSCA", pd.Series(np.nan, index=df.index))
    calc_intake = avg_two_days(df, "DR1TOT_DR1TCALC", "DR2TOT_DR2TCALC")
    calc_ear = np.where((is_female & (age >= 51)) | (is_male & (age >= 71)), 1000.0, 800.0)
    has_calc = sca.notna() | calc_intake.notna()
    calc_pos = (sca < 8.5) | (calc_intake < calc_ear)
    df["label_calcium_deficiency"] = np.where(has_calc, calc_pos.astype(float), np.nan)

    # 4. Vitamin D Deficiency Risk (NIH EAR < 10.0 mcg/day in P_; P_VID not released by CDC)
    vd_intake = avg_two_days(df, "DR1TOT_DR1TVD", "DR2TOT_DR2TVD")
    df["label_vitamin_d_deficiency"] = np.where(vd_intake.notna(), (vd_intake < 10.0).astype(float), np.nan)

    # 5. Vitamin B12 Deficiency Risk (NIH EAR < 2.0 mcg/day, <2.2 pregnant, OR MCV > 100 fL)
    vb12_intake = avg_two_days(df, "DR1TOT_DR1TVB12", "DR2TOT_DR2TVB12")
    mcv = df.get("CBC_LBXMCVSI", pd.Series(np.nan, index=df.index))
    vb12_ear = np.where(is_pregnant, 2.2, 2.0)
    has_b12 = vb12_intake.notna() | mcv.notna()
    b12_pos = (vb12_intake < vb12_ear) | (mcv > 100.0)
    df["label_vitamin_b12_deficiency"] = np.where(has_b12, b12_pos.astype(float), np.nan)

    # 6. Magnesium Deficiency Risk (NIH EAR: M 18-30 <330, M 31+ <350, F 18-30 <255, F 31+ <265 mg/day)
    magn_intake = avg_two_days(df, "DR1TOT_DR1TMAGN", "DR2TOT_DR2TMAGN")
    magn_ear = np.where(
        is_male,
        np.where(age <= 30, 330.0, 350.0),
        np.where(age <= 30, 255.0, 265.0),
    )
    df["label_magnesium_deficiency"] = np.where(magn_intake.notna(), (magn_intake < magn_ear).astype(float), np.nan)

    # 7. Zinc Deficiency Risk (NIH EAR: M <9.4, F <6.8, Pregnant <9.5 mg/day)
    zinc_intake = avg_two_days(df, "DR1TOT_DR1TZINC", "DR2TOT_DR2TZINC")
    zinc_ear = np.where(is_male, 9.4, np.where(is_pregnant, 9.5, 6.8))
    df["label_zinc_deficiency"] = np.where(zinc_intake.notna(), (zinc_intake < zinc_ear).astype(float), np.nan)

    # 8. Vitamin A Deficiency Risk (NIH EAR: M <625, F <500, Pregnant <550 mcg RAE/day)
    vara_intake = avg_two_days(df, "DR1TOT_DR1TVARA", "DR2TOT_DR2TVARA")
    vara_ear = np.where(is_male, 625.0, np.where(is_pregnant, 550.0, 500.0))
    df["label_vitamin_a_deficiency"] = np.where(vara_intake.notna(), (vara_intake < vara_ear).astype(float), np.nan)

    # 9. Vitamin C Deficiency Risk (NIH EAR: M <75, F <60, Pregnant <70 mg/day)
    vc_intake = avg_two_days(df, "DR1TOT_DR1TVC", "DR2TOT_DR2TVC")
    vc_ear = np.where(is_male, 75.0, np.where(is_pregnant, 70.0, 60.0))
    df["label_vitamin_c_deficiency"] = np.where(vc_intake.notna(), (vc_intake < vc_ear).astype(float), np.nan)

    # 10. Vitamin B6 Deficiency Risk (NIH EAR: 18-50 <1.1, M 51+ <1.4, F 51+ <1.3, Pregnant <1.6 mg/day)
    vb6_intake = avg_two_days(df, "DR1TOT_DR1TVB6", "DR2TOT_DR2TVB6")
    vb6_ear = np.where(
        is_pregnant,
        1.6,
        np.where(age <= 50, 1.1, np.where(is_male, 1.4, 1.3)),
    )
    df["label_vitamin_b6_deficiency"] = np.where(vb6_intake.notna(), (vb6_intake < vb6_ear).astype(float), np.nan)

    return df


def summarize_reference_labs() -> Dict[str, dict]:
    """Download and summarize standalone reference lab modules (VID_J, VITB12_H)."""
    refs: Dict[str, dict] = {}
    vid_df = load_xpt("", "VID_J.xpt", REFERENCE_LAB_FILES["VID_J.xpt"])
    if vid_df is not None and "LBXVIDMS" in vid_df.columns:
        s = vid_df["LBXVIDMS"].dropna()
        refs["VID_J_2017_2018"] = {
            "non_null_n": int(len(s)),
            "lt_30_nmol_L_deficient_n": int((s < 30.0).sum()),
            "lt_30_pct": round(float((s < 30.0).mean() * 100), 2),
            "lt_50_nmol_L_insufficient_n": int((s < 50.0).sum()),
            "lt_50_pct": round(float((s < 50.0).mean() * 100), 2),
        }

    b12_df = load_xpt("", "VITB12_H.xpt", REFERENCE_LAB_FILES["VITB12_H.xpt"])
    if b12_df is not None and "LBDB12" in b12_df.columns:
        s = b12_df["LBDB12"].dropna()
        refs["VITB12_H_2013_2014"] = {
            "non_null_n": int(len(s)),
            "lt_200_pg_mL_deficient_n": int((s < 200.0).sum()),
            "lt_200_pct": round(float((s < 200.0).mean() * 100), 2),
            "lt_300_pg_mL_borderline_n": int((s < 300.0).sum()),
            "lt_300_pct": round(float((s < 300.0).mean() * 100), 2),
        }
    return refs


def main() -> None:
    demo_df = load_xpt("DEMO", P_TABLES["DEMO"], f"{CDC_2017_BASE}/{P_TABLES['DEMO']}")
    if demo_df is None:
        print("[FAIL] P_DEMO.xpt could not be loaded.", file=sys.stderr)
        sys.exit(1)

    merged = demo_df[demo_df["DEMO_RIDAGEYR"] >= 18].copy()
    table_stats = {
        "DEMO": {
            "file": P_TABLES["DEMO"],
            "raw_rows": int(len(demo_df)),
            "raw_cols": int(demo_df.shape[1]),
            "matched_adult_rows": int(len(merged)),
        }
    }

    for prefix, filename in P_TABLES.items():
        if prefix == "DEMO":
            continue
        df = load_xpt(prefix, filename, f"{CDC_2017_BASE}/{filename}")
        if df is None:
            table_stats[prefix] = {"file": filename, "status": "MISSING"}
            continue
        matched = int(merged["SEQN"].isin(df["SEQN"]).sum())
        table_stats[prefix] = {
            "file": filename,
            "raw_rows": int(len(df)),
            "raw_cols": int(df.shape[1]),
            "matched_adult_rows": matched,
        }
        merged = pd.merge(merged, df, on="SEQN", how="left")

    merged = derive_deficiency_labels(merged)
    merged.to_csv(OUTPUT_CSV, index=False)

    label_cols = [c for c in merged.columns if c.startswith("label_")]
    label_summary = {}
    for col in label_cols:
        valid = merged[col].dropna()
        pos = int((valid == 1).sum())
        tot = int(len(valid))
        label_summary[col] = {
            "positive": pos,
            "evaluated": tot,
            "prevalence_pct": round((pos / tot) * 100, 2) if tot > 0 else 0.0,
        }

    summary = {
        "output_csv": str(OUTPUT_CSV),
        "rows": int(merged.shape[0]),
        "columns": int(merged.shape[1]),
        "adult_respondents_seqn": int(merged["SEQN"].nunique()),
        "table_stats": table_stats,
        "label_prevalence": label_summary,
        "reference_lab_cycles": summarize_reference_labs(),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
