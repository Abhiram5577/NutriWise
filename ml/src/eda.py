"""
Exploratory Data Analysis (EDA) for NutriWise NHANES 2017-March 2020 Dataset.

Loads `ml/data/raw/nhanes_merged_raw.csv`, audits shape/dtypes/duplicates,
missing values, target-label class balance, summary statistics, NHANES sentinel
codes, zero/negative anomalies, extreme outliers, and generates PNG charts in
`ml/docs/eda_charts/`.

Usage:
    python ml/src/eda.py
"""

import json
from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sns.set_theme(style="whitegrid", context="notebook")

ML_DIR = Path(__file__).resolve().parents[1]
RAW_CSV = ML_DIR / "data" / "raw" / "nhanes_merged_raw.csv"
CHARTS_DIR = ML_DIR / "docs" / "eda_charts"

CORE_GROUPS: Dict[str, List[str]] = {
    "Health Profile": [
        "DEMO_RIDAGEYR", "DEMO_RIAGENDR", "DEMO_RIDEXPRG",
        "BMX_BMXWT", "BMX_BMXHT", "BMX_BMXBMI",
    ],
    "Dietary Intake (Day 1)": [
        "DR1TOT_DR1TKCAL", "DR1TOT_DR1TPROT", "DR1TOT_DR1TCARB", "DR1TOT_DR1TTFAT", "DR1TOT_DR1TFIBE",
        "DR1TOT_DR1TIRON", "DR1TOT_DR1TVD", "DR1TOT_DR1TVB12", "DR1TOT_DR1TCALC", "DR1TOT_DR1TFOLA",
        "DR1TOT_DR1TMAGN", "DR1TOT_DR1TZINC", "DR1TOT_DR1TVARA", "DR1TOT_DR1TVC", "DR1TOT_DR1TVB6",
    ],
    "Dietary Intake (Day 2)": [
        "DR2TOT_DR2TKCAL", "DR2TOT_DR2TIRON", "DR2TOT_DR2TVD", "DR2TOT_DR2TVB12",
        "DR2TOT_DR2TCALC", "DR2TOT_DR2TFOLA", "DR2TOT_DR2TMAGN", "DR2TOT_DR2TZINC",
        "DR2TOT_DR2TVARA", "DR2TOT_DR2TVC", "DR2TOT_DR2TVB6",
    ],
    "Symptom Proxies": [
        "DPQ_DPQ020", "DPQ_DPQ030", "DPQ_DPQ040", "DPQ_DPQ050", "DPQ_DPQ070",
        "SLQ_SLD012", "MCQ_MCQ053", "MCQ_MCQ160M",
    ],
    "Laboratory Biomarkers": [
        "CBC_LBXHGB", "CBC_LBXMCVSI", "FERTIN_LBXFER",
        "FETIB_LBXIRN", "FETIB_LBDPCT", "FOLATE_LBDRFO", "BIOPRO_LBXSCA",
    ],
}

TARGET_LABELS: List[str] = [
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

SENTINEL_RULES: Dict[str, List[int]] = {
    "DPQ_DPQ020": [7, 9],
    "DPQ_DPQ030": [7, 9],
    "DPQ_DPQ040": [7, 9],
    "DPQ_DPQ050": [7, 9],
    "DPQ_DPQ070": [7, 9],
    "MCQ_MCQ053": [7, 9],
    "MCQ_MCQ160M": [7, 9],
    "SLQ_SLD012": [77, 99],
    "DEMO_DMDEDUC2": [7, 9],
    "DEMO_DMDMARTZ": [77, 99],
}


def compute_summary_stats(df: pd.DataFrame, cols: List[str]) -> Dict[str, dict]:
    """Compute mean, median, std, min, max, Q1, Q3, IQR for numeric columns."""
    stats: Dict[str, dict] = {}
    for c in cols:
        if c not in df.columns:
            continue
        s = df[c].dropna()
        if s.empty:
            continue
        q1 = float(s.quantile(0.25))
        q3 = float(s.quantile(0.75))
        stats[c] = {
            "count": int(len(s)),
            "mean": round(float(s.mean()), 3),
            "median": round(float(s.median()), 3),
            "std": round(float(s.std()), 3),
            "min": round(float(s.min()), 3),
            "max": round(float(s.max()), 3),
            "iqr": round(q3 - q1, 3),
        }
    return stats


def detect_anomalies(df: pd.DataFrame) -> dict:
    """Detect NHANES sentinel codes, zero/negative values, and extreme 3xIQR outliers."""
    sentinels = {}
    for col, codes in SENTINEL_RULES.items():
        if col in df.columns:
            cnt = int(df[col].isin(codes).sum())
            if cnt > 0:
                sentinels[col] = {
                    "sentinel_codes": codes,
                    "count": cnt,
                    "breakdown": {str(code): int((df[col] == code).sum()) for code in codes if (df[col] == code).sum() > 0},
                }

    diet_cols = CORE_GROUPS["Dietary Intake (Day 1)"]
    zero_or_neg = {}
    for col in diet_cols + ["BMX_BMXBMI", "CBC_LBXHGB", "FERTIN_LBXFER", "FETIB_LBXIRN", "FOLATE_LBDRFO", "BIOPRO_LBXSCA"]:
        if col not in df.columns:
            continue
        s = df[col].dropna()
        neg_cnt = int((s < 0).sum())
        zero_cnt = int((s == 0).sum())
        if neg_cnt > 0 or zero_cnt > 0:
            zero_or_neg[col] = {"negative": neg_cnt, "zero": zero_cnt}

    extreme_outliers = {}
    check_cols = [
        "BMX_BMXBMI", "DR1TOT_DR1TKCAL", "DR1TOT_DR1TIRON", "DR1TOT_DR1TVD",
        "DR1TOT_DR1TVB12", "DR1TOT_DR1TCALC", "DR1TOT_DR1TVC",
        "CBC_LBXHGB", "FERTIN_LBXFER", "FETIB_LBXIRN", "FOLATE_LBDRFO", "BIOPRO_LBXSCA",
    ]
    for col in check_cols:
        if col not in df.columns:
            continue
        s = df[col].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        upper = q3 + 3.0 * iqr
        lower = q1 - 3.0 * iqr
        n_high = int((s > upper).sum())
        n_low = int((s < lower).sum())
        if n_high > 0 or n_low > 0:
            extreme_outliers[col] = {
                "lower_fence_3iqr": round(float(lower), 2),
                "upper_fence_3iqr": round(float(upper), 2),
                "below_fence": n_low,
                "above_fence": n_high,
                "max_observed": round(float(s.max()), 2),
            }

    return {
        "sentinel_codes_detected": sentinels,
        "zero_or_negative_values": zero_or_neg,
        "extreme_outliers_3iqr": extreme_outliers,
    }


def generate_charts(df: pd.DataFrame, target_summary: Dict[str, dict], missing_audit: Dict[str, dict]) -> List[str]:
    """Generate clean PNG charts in ml/docs/eda_charts/."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    generated: List[str] = []

    # 1. Target Label Prevalence Bar Chart
    labels_clean = [k.replace("label_", "").replace("_deficiency", "").replace("_", " ").title() for k in target_summary]
    prevalences = [v["prevalence_pct"] for v in target_summary.values()]
    colors = ["#C0392B" if (p < 5 or p > 85) else ("#D97706" if p > 50 else "#2E86AB") for p in prevalences]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(labels_clean[::-1], prevalences[::-1], color=colors[::-1], edgecolor="#1F2937", linewidth=0.6)
    ax.set_xlabel("Positive Deficiency / Risk Prevalence (%)")
    ax.set_title("NHANES 2017–2020: Target Deficiency Label Prevalence (n = 9,693 Adults)")
    ax.set_xlim(0, 105)
    for bar, pct in zip(bars, prevalences[::-1]):
        ax.text(bar.get_width() + 1.2, bar.get_y() + bar.get_height() / 2, f"{pct:.2f}%", va="center", fontsize=9)
    plt.tight_layout()
    p1 = CHARTS_DIR / "target_label_prevalence.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    generated.append(str(p1))

    # 2. Missingness Audit Bar Chart (Core Feature & Biomarker Columns)
    miss_items = sorted(missing_audit.items(), key=lambda x: x[1]["missing_pct"], reverse=True)[:20]
    m_cols = [k for k, _ in miss_items]
    m_pcts = [v["missing_pct"] for _, v in miss_items]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(m_cols[::-1], m_pcts[::-1], color="#6366F1", edgecolor="#1E1B4B", linewidth=0.5)
    ax.set_xlabel("Missing Percentage (%)")
    ax.set_title("Top 20 Core Columns by Missingness Rate (n = 9,693 Adults)")
    ax.set_xlim(0, 100)
    for idx, pct in enumerate(m_pcts[::-1]):
        ax.text(pct + 1.0, idx, f"{pct:.1f}%", va="center", fontsize=8)
    plt.tight_layout()
    p2 = CHARTS_DIR / "missing_values_audit.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    generated.append(str(p2))

    # 3. Key Dietary Nutrient Distributions (Log-friendly / Clipped 99th percentile histograms)
    diet_plot_cols = [
        ("DR1TOT_DR1TIRON", "Day 1 Iron Intake (mg)"),
        ("DR1TOT_DR1TVD", "Day 1 Vitamin D Intake (mcg)"),
        ("DR1TOT_DR1TVB12", "Day 1 Vitamin B12 Intake (mcg)"),
        ("DR1TOT_DR1TCALC", "Day 1 Calcium Intake (mg)"),
        ("DR1TOT_DR1TMAGN", "Day 1 Magnesium Intake (mg)"),
        ("DR1TOT_DR1TVC", "Day 1 Vitamin C Intake (mg)"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
    for ax, (col, title) in zip(axes.flat, diet_plot_cols):
        s = df[col].dropna()
        cap = s.quantile(0.99)
        sns.histplot(s[s <= cap], bins=35, kde=True, ax=ax, color="#0D9488")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("")
    fig.suptitle("Day 1 Dietary Nutrient Distributions (Clipped at 99th Percentile)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    p3 = CHARTS_DIR / "dietary_nutrient_distributions.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    generated.append(str(p3))

    # 4. Laboratory Biomarker Distributions
    lab_plot_cols = [
        ("CBC_LBXHGB", "Hemoglobin (g/dL)", 12.0),
        ("FERTIN_LBXFER", "Serum Ferritin (ng/mL, <=300)", 15.0),
        ("FETIB_LBDPCT", "Transferrin Saturation (%)", 16.0),
        ("FOLATE_LBDRFO", "RBC Folate (ng/mL, <=1500)", 140.0),
        ("BIOPRO_LBXSCA", "Serum Calcium (mg/dL)", 8.5),
        ("CBC_LBXMCVSI", "Mean Cell Volume (fL)", 100.0),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
    for ax, (col, title, thresh) in zip(axes.flat, lab_plot_cols):
        s = df[col].dropna()
        if col == "FERTIN_LBXFER":
            s = s[s <= 300]
        elif col == "FOLATE_LBDRFO":
            s = s[s <= 1500]
        sns.histplot(s, bins=35, kde=True, ax=ax, color="#2563EB")
        ax.axvline(thresh, color="#DC2626", linestyle="--", linewidth=1.3, label=f"Threshold ({thresh})")
        ax.set_title(title, fontsize=10)
        ax.legend(fontsize=8)
    fig.suptitle("NHANES Laboratory Biomarker Distributions with Clinical Thresholds", fontsize=12, fontweight="bold")
    plt.tight_layout()
    p4 = CHARTS_DIR / "lab_biomarker_distributions.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    generated.append(str(p4))

    # 5. Correlation Matrix (Key Features vs. Core Deficiency Labels)
    corr_cols = [
        "DEMO_RIDAGEYR", "DEMO_RIAGENDR", "BMX_BMXBMI",
        "DR1TOT_DR1TKCAL", "DR1TOT_DR1TIRON", "DR1TOT_DR1TCALC",
        "DR1TOT_DR1TVD", "DR1TOT_DR1TVB12", "DR1TOT_DR1TMAGN",
        "DPQ_DPQ040", "CBC_LBXHGB", "FERTIN_LBXFER", "FOLATE_LBDRFO",
        "label_iron_deficiency", "label_calcium_deficiency", "label_vitamin_b12_deficiency",
    ]
    corr_df = df[[c for c in corr_cols if c in df.columns]].copy()
    for sc in ["DPQ_DPQ040"]:
        if sc in corr_df.columns:
            corr_df[sc] = corr_df[sc].where(~corr_df[sc].isin([7, 9]), np.nan)
    corr = corr_df.corr()

    fig, ax = plt.subplots(figsize=(11, 9))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, square=True, annot_kws={"size": 7}, ax=ax)
    ax.set_title("Correlation Matrix: Key Profile, Dietary, Symptom, Lab & Target Variables", fontsize=11)
    plt.tight_layout()
    p5 = CHARTS_DIR / "feature_target_correlation_matrix.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    generated.append(str(p5))

    return generated


def main() -> None:
    df = pd.read_csv(RAW_CSV, low_memory=False)
    dtype_counts = {str(k): int(v) for k, v in df.dtypes.value_counts().items()}
    dup_seqn = int(df["SEQN"].duplicated().sum())

    # Missingness audit across all core columns
    all_core = [c for cols in CORE_GROUPS.values() for c in cols]
    missing_audit = {}
    for c in all_core:
        if c in df.columns:
            miss = int(df[c].isna().sum())
            missing_audit[c] = {
                "missing_count": miss,
                "missing_pct": round(miss / len(df) * 100, 2),
                "non_null": int(len(df) - miss),
            }

    group_missing = {}
    for grp, cols in CORE_GROUPS.items():
        pcts = [missing_audit[c]["missing_pct"] for c in cols if c in missing_audit]
        group_missing[grp] = {
            "columns_checked": len(pcts),
            "avg_missing_pct": round(float(np.mean(pcts)), 2) if pcts else 0.0,
            "max_missing_pct": round(float(np.max(pcts)), 2) if pcts else 0.0,
        }

    # Target label distributions
    target_summary = {}
    for col in TARGET_LABELS:
        s = df[col]
        valid = s.dropna()
        pos = int((valid == 1).sum())
        neg = int((valid == 0).sum())
        miss = int(s.isna().sum())
        prev = round(pos / len(valid) * 100, 2) if len(valid) > 0 else 0.0
        flag = "SEVERE_IMBALANCE" if (prev < 5.0 or prev > 85.0) else ("MODERATE_IMBALANCE" if (prev < 25.0 or prev > 75.0) else "BALANCED")
        target_summary[col] = {
            "positive_1": pos,
            "negative_0": neg,
            "missing_target": miss,
            "missing_target_pct": round(miss / len(df) * 100, 2),
            "prevalence_pct": prev,
            "balance_flag": flag,
        }

    # Summary statistics for key dietary, lab, and symptom columns
    summary_stats = {
        "dietary_day1": compute_summary_stats(df, CORE_GROUPS["Dietary Intake (Day 1)"]),
        "laboratory_biomarkers": compute_summary_stats(df, CORE_GROUPS["Laboratory Biomarkers"]),
        "symptom_proxies": compute_summary_stats(df, CORE_GROUPS["Symptom Proxies"]),
    }

    anomalies = detect_anomalies(df)
    charts = generate_charts(df, target_summary, missing_audit)

    report = {
        "shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
        "duplicate_seqn": dup_seqn,
        "dtype_counts": dtype_counts,
        "group_missing_summary": group_missing,
        "target_label_summary": target_summary,
        "summary_stats": summary_stats,
        "anomalies": anomalies,
        "charts_generated": charts,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
