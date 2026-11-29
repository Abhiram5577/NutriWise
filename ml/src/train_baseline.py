"""
Baseline Model Training & Validation Evaluation (Random Forest) for NutriWise Milestone 2.

Loads `train.csv`, `val.csv`, and `feature_schema.json`, trains a
RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42, n_jobs=-1)
for each of the 10 target micronutrients (masking NaN target rows per nutrient),
evaluates on `val.csv`, and saves:
  - `ml/models/rf_baseline.joblib`
  - `ml/data/artifacts/baseline_metrics.json`

Usage:
    python ml/src/train_baseline.py
"""

import json
from pathlib import Path
from typing import Dict

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

ML_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ML_DIR / "data" / "processed"
ARTIFACTS_DIR = ML_DIR / "data" / "artifacts"
MODELS_DIR = ML_DIR / "models"


def main() -> None:
    schema = json.loads((ARTIFACTS_DIR / "feature_schema.json").read_text(encoding="utf-8"))
    features = schema["ordered_features"]
    targets = schema["target_labels"]

    train_df = pd.read_csv(PROCESSED_DIR / "train.csv")
    val_df = pd.read_csv(PROCESSED_DIR / "val.csv")

    models: Dict[str, RandomForestClassifier] = {}
    metrics: Dict[str, dict] = {}

    for target in targets:
        train_mask = train_df[target].notna()
        val_mask = val_df[target].notna()

        X_tr = train_df.loc[train_mask, features]
        y_tr = train_df.loc[train_mask, target].astype(int)

        X_va = val_df.loc[val_mask, features]
        y_va = val_df.loc[val_mask, target].astype(int)

        clf = RandomForestClassifier(
            n_estimators=200,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        clf.fit(X_tr, y_tr)
        models[target] = clf

        y_pred = clf.predict(X_va)
        y_prob = clf.predict_proba(X_va)[:, 1]

        tn, fp, fn, tp = confusion_matrix(y_va, y_pred, labels=[0, 1]).ravel()
        metrics[target] = {
            "train_n": int(len(y_tr)),
            "train_pos": int(y_tr.sum()),
            "val_n": int(len(y_va)),
            "val_pos": int(y_va.sum()),
            "precision": round(float(precision_score(y_va, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_va, y_pred, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_va, y_pred, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_va, y_prob)), 4),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    joblib.dump(models, MODELS_DIR / "rf_baseline.joblib")
    (ARTIFACTS_DIR / "baseline_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
