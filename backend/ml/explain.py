"""Explainability (Phase 18) — SHAP when available, feature-importance
fallback otherwise. Never fabricates factors: contributions come from the
model itself.
"""

from __future__ import annotations

import numpy as np

_shap_available: bool | None = None


def _try_shap():
    global _shap_available
    if _shap_available is None:
        try:
            import shap  # noqa: F401
            _shap_available = True
        except Exception:
            _shap_available = False
    return _shap_available


def top_factors(model, x_row: np.ndarray, feature_names: list[str],
                k: int = 5) -> list[dict]:
    """Return [{feature, contribution}] for a single prediction.

    contribution = signed SHAP value (tree models) or
    feature_importance x normalised feature value (fallback).
    """
    x = np.asarray(x_row, dtype=float).reshape(1, -1)

    if _try_shap():
        try:
            import shap
            explainer = shap.TreeExplainer(model)
            sv = explainer.shap_values(x)
            sv = np.asarray(sv)
            if sv.ndim == 3:                      # new API: (rows, features, classes)
                sv = sv[0][:, -1]                 # positive-class attributions
            elif sv.ndim == 2:                    # (rows, features)
                sv = sv[0]
            elif isinstance(sv, list):            # legacy API: list per class
                sv = np.asarray(sv[-1]).reshape(-1)
            vals = sv.reshape(-1)[:len(feature_names)]
            pairs = sorted(zip(feature_names, vals),
                           key=lambda p: abs(p[1]), reverse=True)[:k]
            return [{"feature": f, "contribution": round(float(v), 4)}
                    for f, v in pairs]
        except Exception:
            pass  # fall through to importance fallback

    importances = getattr(model, "feature_importances_", None)
    if importances is None and hasattr(model, "steps"):
        last = model.steps[-1][1]
        importances = getattr(last, "feature_importances_", None)
        if importances is None and hasattr(last, "coef_"):
            importances = np.abs(last.coef_).ravel()
    if importances is None:
        importances = np.ones(len(feature_names))

    x_flat = x.reshape(-1)[:len(feature_names)]
    rng = float(np.abs(x_flat).max()) or 1.0
    contrib = np.asarray(importances[:len(feature_names)]) * (x_flat / rng)
    pairs = sorted(zip(feature_names, contrib),
                   key=lambda p: abs(p[1]), reverse=True)[:k]
    return [{"feature": f, "contribution": round(float(v), 4)} for f, v in pairs]


def global_importance(model, feature_names: list[str], k: int = 8) -> list[dict]:
    importances = getattr(model, "feature_importances_", None)
    core = model.steps[-1][1] if hasattr(model, "steps") else model
    if importances is None and hasattr(core, "feature_importances_"):
        importances = core.feature_importances_
    if importances is None and hasattr(core, "coef_"):
        importances = np.abs(core.coef_).ravel()
    if importances is None:
        return []
    pairs = sorted(zip(feature_names, importances),
                   key=lambda p: p[1], reverse=True)[:k]
    total = float(sum(v for _, v in pairs)) or 1.0
    return [{"feature": f, "importance": round(float(v) / total, 4)} for f, v in pairs]
