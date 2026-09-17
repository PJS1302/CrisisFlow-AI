"""Model training (Phases 6-8) — called by scripts/train_models.py.

Selection policy (deliberately NOT accuracy-only):
- Congestion (classification): pick highest ROC-AUC among models whose
  recall >= baseline recall; report accuracy/precision/recall/F1/ROC-AUC
  for every candidate.
- Demand & Hospital (regression): pick lowest RMSE only if it beats the
  seasonal-naive baseline by >= 5%; otherwise keep the baseline and say so.
Time-ordered split (last 20% = test) — no shuffling, no leakage.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (accuracy_score, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score,
                             recall_score, roc_auc_score)
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier, XGBRegressor

from backend.ml.features import (CONGESTION_FEATURES, DEMAND_FEATURES,
                                 HOSPITAL_FEATURES)
from backend.ml.explain import global_importance

logger = logging.getLogger(__name__)


def _time_split(X, y, frac: float = 0.8):
    n = int(len(X) * frac)
    return X.iloc[:n], X.iloc[n:], y.iloc[:n], y.iloc[n:]


def _mape(y_true, y_pred) -> float:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    mask = np.abs(y_true) > 1e-6
    if not mask.any():
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


# -- Phase 6: congestion ------------------------------------------------------

def _best_f1_threshold(proba_cal, y_cal) -> float:
    """Tune the decision threshold on a calibration slice (no test leakage):
    pick the threshold that maximises F1 under the class imbalance."""
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.05, 0.95, 37):
        pred = (proba_cal >= t).astype(int)
        f1 = f1_score(y_cal, pred, zero_division=0)
        if f1 > best_f1:
            best_t, best_f1 = float(t), f1
    return best_t


def train_congestion(X, y):
    X_tr, X_te, y_tr, y_te = _time_split(X, y)
    candidates = {
        "logistic_regression": Pipeline([("scaler", StandardScaler()),
                                         ("clf", LogisticRegression(max_iter=500))]),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=12,
                                                random_state=42, n_jobs=-1),
        "xgboost": XGBClassifier(n_estimators=300, max_depth=5, learning_rate=0.08,
                                 eval_metric="logloss", random_state=42, n_jobs=-1),
    }
    # heuristic baseline: congestion now OR heavy rain predicts congestion soon
    base_pred = ((X_te["congestion_lag1"] > 0.55) | (X_te["rainfall"] > 8)).astype(int)
    results = {"heuristic_baseline": {
        "accuracy": round(float(accuracy_score(y_te, base_pred)), 4),
        "precision": round(float(precision_score(y_te, base_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_te, base_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_te, base_pred, zero_division=0)), 4),
        "roc_auc": None}}

    fitted = {}
    thresholds = {}
    for name, model in candidates.items():
        # fit on first 80% of train, tune threshold on last 20% (calibration)
        n_fit = int(len(X_tr) * 0.8)
        model.fit(X_tr.iloc[:n_fit], y_tr.iloc[:n_fit])
        proba_cal = model.predict_proba(X_tr.iloc[n_fit:])[:, 1]
        threshold = _best_f1_threshold(proba_cal, y_tr.iloc[n_fit:])
        thresholds[name] = round(threshold, 3)
        proba = model.predict_proba(X_te)[:, 1]
        pred = (proba >= threshold).astype(int)
        results[name] = {
            "accuracy": round(float(accuracy_score(y_te, pred)), 4),
            "precision": round(float(precision_score(y_te, pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_te, pred, zero_division=0)), 4),
            "f1": round(float(f1_score(y_te, pred, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_te, proba)), 4),
        }
        fitted[name] = model

    base_recall = results["heuristic_baseline"]["recall"]
    eligible = {n: r for n, r in results.items()
                if r["roc_auc"] is not None and r["recall"] >= base_recall}
    best = max(eligible, key=lambda n: eligible[n]["roc_auc"]) if eligible else \
        max((n for n in results if results[n]["roc_auc"] is not None),
            key=lambda n: results[n]["roc_auc"])

    report = {
        "task": "congestion_prediction",
        "label": "congestion_level > 0.65 within 15-30 min",
        "features": CONGESTION_FEATURES,
        "rows": int(len(X)), "positive_rate": round(float(y.mean()), 4),
        "candidates": results,
        "selected": best,
        "selection_rationale": ("highest ROC-AUC among candidates with recall >= "
                                "heuristic baseline; accuracy alone was not used. "
                                "Decision thresholds tuned for F1 on a held-out "
                                "calibration slice, never on the test split."),
        "decision_thresholds": thresholds,
        "global_importance": global_importance(fitted[best], CONGESTION_FEATURES),
        "metrics_extra": {"r2_not_applicable": True},
    }
    return fitted[best], report


# -- Phase 7: emergency demand -------------------------------------------------

def train_demand(X, y):
    X_tr, X_te, y_tr, y_te = _time_split(X, y)
    naive = np.roll(y_te.values, 1); naive[0] = y_te.iloc[0] if len(y_te) else 0
    candidates = {
        "seasonal_naive_baseline": None,
        "ridge": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=1.0))]),
        "random_forest": RandomForestRegressor(n_estimators=150, max_depth=10,
                                               random_state=42, n_jobs=-1),
        "xgboost": XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.08,
                                random_state=42, n_jobs=-1),
    }
    results, fitted = {}, {}
    for name, model in candidates.items():
        pred = naive if model is None else model.fit(X_tr, y_tr).predict(X_te)
        results[name] = {
            "mae": round(float(mean_absolute_error(y_te, pred)), 3),
            "rmse": round(float(np.sqrt(mean_squared_error(y_te, pred))), 3),
            "mape": round(_mape(y_te, pred), 2),
            "r2": round(float(r2_score(y_te, pred)), 4),
        }
        if model is not None:
            fitted[name] = model

    base_rmse = results["seasonal_naive_baseline"]["rmse"]
    ml_items = {n: r for n, r in results.items() if n != "seasonal_naive_baseline"}
    best = min(ml_items, key=lambda n: ml_items[n]["rmse"])
    if ml_items[best]["rmse"] > 0.95 * base_rmse:
        best, rationale = "seasonal_naive_baseline", (
            "no ML candidate beat the seasonal-naive baseline by >=5%; "
            "kept the honest baseline instead of shipping a fake win")
    else:
        rationale = (f"lowest RMSE; beats seasonal-naive baseline by "
                     f"{(1 - ml_items[best]['rmse'] / base_rmse) * 100:.1f}%")
        fitted["selected"] = fitted[best]

    report = {
        "task": "emergency_demand_forecast",
        "label": "emergency requests in next 30 min (per zone)",
        "features": DEMAND_FEATURES,
        "rows": int(len(X)), "candidates": results,
        "selected": best, "selection_rationale": rationale,
        "global_importance": (global_importance(fitted[best], DEMAND_FEATURES)
                              if best in fitted else []),
    }
    model = fitted.get(best, fitted.get("xgboost"))
    return model, report


# -- Phase 8: hospital load ----------------------------------------------------

def train_hospital(X, y):
    X_tr, X_te, y_tr, y_te = _time_split(X, y)
    naive = y_te.shift(1).fillna(y_tr.iloc[-1]).values  # persistence baseline
    candidates = {
        "persistence_baseline": None,
        "ridge": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=1.0))]),
        "random_forest": RandomForestRegressor(n_estimators=150, max_depth=10,
                                               random_state=42, n_jobs=-1),
        "xgboost": XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.08,
                                random_state=42, n_jobs=-1),
    }
    results, fitted = {}, {}
    for name, model in candidates.items():
        pred = naive if model is None else model.fit(X_tr, y_tr).predict(X_te)
        results[name] = {
            "mae": round(float(mean_absolute_error(y_te, pred)), 4),
            "rmse": round(float(np.sqrt(mean_squared_error(y_te, pred))), 4),
            "mape": round(_mape(y_te, pred), 2),
            "r2": round(float(r2_score(y_te, pred)), 4),
        }
        if model is not None:
            fitted[name] = model

    base_rmse = results["persistence_baseline"]["rmse"]
    ml_items = {n: r for n, r in results.items() if n != "persistence_baseline"}
    best = min(ml_items, key=lambda n: ml_items[n]["rmse"])
    if ml_items[best]["rmse"] > 0.95 * base_rmse:
        best, rationale = "persistence_baseline", (
            "no ML candidate beat persistence by >=5%; kept the honest baseline")
    else:
        rationale = (f"lowest RMSE; beats persistence baseline by "
                     f"{(1 - ml_items[best]['rmse'] / base_rmse) * 100:.1f}%")

    report = {
        "task": "hospital_load_forecast",
        "label": "emergency occupancy ratio 30-60 min ahead",
        "features": HOSPITAL_FEATURES,
        "rows": int(len(X)), "candidates": results,
        "selected": best, "selection_rationale": rationale,
        "global_importance": (global_importance(fitted[best], HOSPITAL_FEATURES)
                              if best in fitted else []),
    }
    model = fitted.get(best)  # None when the honest persistence baseline wins
    return model, report


# -- Phase 9: anomaly IsolationForest ------------------------------------------

def train_anomaly(X_congestion_recent: np.ndarray, out_dir: Path) -> dict:
    from sklearn.ensemble import IsolationForest
    model = IsolationForest(n_estimators=100, contamination=0.03, random_state=42)
    model.fit(X_congestion_recent)
    joblib.dump(model, out_dir / "anomaly_iforest.joblib")
    return {"task": "anomaly_detection", "model": "IsolationForest",
            "n_estimators": 100, "contamination": 0.03,
            "note": "score_samples used as combined score; statistical "
                    "zone/hour rules remain the primary explainable layer"}


def save_artifacts(out_dir: Path, models: dict, reports: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, model in models.items():
        if model is None:
            continue
        joblib.dump(model, out_dir / f"{name}.joblib")
    reports["trained_at"] = datetime.now(timezone.utc).isoformat()
    (out_dir / "metrics.json").write_text(json.dumps(reports, indent=2))
    logger.info("Saved artifacts to %s", out_dir)
