"""
Model Comparison & Final Model Selection (Random Forest vs. XGBoost) for NutriWise Milestone 2.

Loads `train.csv`, `val.csv`, `test.csv`, `feature_schema.json`, `baseline_metrics.json`,
and `rf_baseline.joblib`. Trains tuned XGBClassifier models with per-target
`scale_pos_weight`, applies 5-fold OOF Platt (sigmoid) probability calibration on `train.csv`,
tunes optimal validation F1 thresholds on `val.csv`, compares RF vs. XGBoost on `val.csv`
(Precision, Recall, F1, ROC-AUC, Brier Score, Confusion Matrix), and evaluates the
winning XGBoost bundle on held-out `test.csv`.

Saves:
  - `ml/models/xgb_final.joblib`
  - `ml/data/artifacts/model_comparison_metrics.json`

Usage:
    python ml/src/compare_models.py
"""

import json
from pathlib import Path
from typing import Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from xgboost import XGBClassifier

ML_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ML_DIR / "data" / "processed"
ARTIFACTS_DIR = ML_DIR / "data" / "artifacts"
MODELS_DIR = ML_DIR / "models"


def fit_platt_calibrator(base_clf: XGBClassifier, X_tr: pd.DataFrame, y_tr: pd.Series) -> LogisticRegression:
    """Fit sigmoid (Platt) probability calibrator via 5-fold OOF predictions on train."""
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = np.zeros(len(y_tr), dtype=float)

    for tr_idx, va_idx in skf.split(X_tr, y_tr):
        fold_clf = clone(base_clf)
        fold_clf.fit(X_tr.iloc[tr_idx], y_tr.iloc[tr_idx])
        oof_probs[va_idx] = fold_clf.predict_proba(X_tr.iloc[va_idx])[:, 1]

    eps = 1e-6
    clipped = np.clip(oof_probs, eps, 1.0 - eps)
    logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)

    calibrator = LogisticRegression(random_state=42)
    calibrator.fit(logits, y_tr)
    return calibrator


def predict_calibrated(clf: XGBClassifier, calibrator: LogisticRegression, X: pd.DataFrame) -> np.ndarray:
    """Return calibrated positive-class probabilities."""
    raw_p = np.clip(clf.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)
    logits = np.log(raw_p / (1.0 - raw_p)).reshape(-1, 1)
    return calibrator.predict_proba(logits)[:, 1]


def find_optimal_threshold(y_true: pd.Series, probs: np.ndarray) -> Tuple[float, float]:
    """Find probability threshold maximizing F1-score (breaking ties toward higher recall)."""
    best_t, best_f1, best_rec = 0.50, -1.0, -1.0
    for t in np.arange(0.15, 0.86, 0.01):
        preds = (probs >= t).astype(int)
        f1 = f1_score(y_true, preds, zero_division=0)
        rec = recall_score(y_true, preds, zero_division=0)
        if (f1 > best_f1) or (np.isclose(f1, best_f1) and rec > best_rec):
            best_t = float(round(t, 2))
            best_f1 = float(f1)
            best_rec = float(rec)
    return best_t, best_f1


def compute_eval_metrics(y_true: pd.Series, probs: np.ndarray, threshold: float) -> dict:
    """Compute Precision, Recall, F1, ROC-AUC, Brier Score, and Confusion Matrix."""
    preds = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    return {
        "n": int(len(y_true)),
        "pos": int(y_true.sum()),
        "threshold": float(threshold),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def main() -> None:
    schema = json.loads((ARTIFACTS_DIR / "feature_schema.json").read_text(encoding="utf-8"))
    features = schema["ordered_features"]
    targets = schema["target_labels"]

    train_df = pd.read_csv(PROCESSED_DIR / "train.csv")
    val_df = pd.read_csv(PROCESSED_DIR / "val.csv")
    test_df = pd.read_csv(PROCESSED_DIR / "test.csv")

    rf_models = joblib.load(MODELS_DIR / "rf_baseline.joblib")

    xgb_bundle: Dict[str, dict] = {}
    comparison: Dict[str, dict] = {}

    for target in targets:
        tr_mask = train_df[target].notna()
        va_mask = val_df[target].notna()
        te_mask = test_df[target].notna()

        X_tr, y_tr = train_df.loc[tr_mask, features], train_df.loc[tr_mask, target].astype(int)
        X_va, y_va = val_df.loc[va_mask, features], val_df.loc[va_mask, target].astype(int)
        X_te, y_te = test_df.loc[te_mask, features], test_df.loc[te_mask, target].astype(int)

        pos_cnt = int(y_tr.sum())
        neg_cnt = int(len(y_tr) - pos_cnt)
        spw = round(neg_cnt / max(pos_cnt, 1), 4)

        xgb_clf = XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=spw,
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1,
        )

        # 1. Fit OOF Platt calibrator strictly on train, then fit final booster on full train
        calibrator = fit_platt_calibrator(xgb_clf, X_tr, y_tr)
        xgb_clf.fit(X_tr, y_tr)

        # 2. Validation evaluation (RF Baseline vs. Tuned Calibrated XGBoost)
        rf_probs_va = rf_models[target].predict_proba(X_va)[:, 1]
        rf_val_metrics = compute_eval_metrics(y_va, rf_probs_va, threshold=0.50)

        xgb_probs_va = predict_calibrated(xgb_clf, calibrator, X_va)
        opt_thresh, _ = find_optimal_threshold(y_va, xgb_probs_va)
        xgb_val_metrics = compute_eval_metrics(y_va, xgb_probs_va, threshold=opt_thresh)

        # 3. Held-out Test evaluation
        xgb_probs_te = predict_calibrated(xgb_clf, calibrator, X_te)
        xgb_test_metrics = compute_eval_metrics(y_te, xgb_probs_te, threshold=opt_thresh)

        xgb_bundle[target] = {
            "model": xgb_clf,
            "calibrator": calibrator,
            "threshold": opt_thresh,
            "scale_pos_weight": spw,
        }

        comparison[target] = {
            "scale_pos_weight": spw,
            "val_rf_baseline": rf_val_metrics,
            "val_xgboost": xgb_val_metrics,
            "test_xgboost": xgb_test_metrics,
        }

    # Compute macro averages across all 10 nutrients
    def avg_block(key: str) -> dict:
        keys = ["precision", "recall", "f1_score", "roc_auc", "brier_score"]
        return {m: round(float(np.mean([comparison[t][key][m] for t in targets])), 4) for m in keys}

    summary = {
        "macro_averages": {
            "val_rf_baseline": avg_block("val_rf_baseline"),
            "val_xgboost": avg_block("val_xgboost"),
            "test_xgboost": avg_block("test_xgboost"),
        },
        "per_nutrient": comparison,
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    joblib.dump(xgb_bundle, MODELS_DIR / "xgb_final.joblib")
    (ARTIFACTS_DIR / "model_comparison_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
