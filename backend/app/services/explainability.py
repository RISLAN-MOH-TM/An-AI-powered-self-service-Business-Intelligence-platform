from typing import Any

import numpy as np
import pandas as pd


def compute_shap_explanation(
    model: Any,
    X_explain: pd.DataFrame,
    y_actual: np.ndarray | None = None,
    periods: list[str] | None = None,
) -> dict[str, Any]:
    """Compute global and single-prediction SHAP explanations for a fitted RandomForestRegressor."""
    import shap

    explainer = shap.TreeExplainer(model)
    shap_values = np.asarray(explainer.shap_values(X_explain))
    expected_value = explainer.expected_value
    base_value = float(np.asarray(expected_value).reshape(-1)[0])

    feature_names = list(X_explain.columns)
    mean_abs = np.mean(np.abs(shap_values), axis=0)
    global_importance = sorted(
        [
            {
                "feature": feat,
                "mean_abs_shap": round(float(val), 4),
            }
            for feat, val in zip(feature_names, mean_abs)
        ],
        key=lambda item: item["mean_abs_shap"],
        reverse=True,
    )

    # Individual explanation for the latest test point
    last_idx = len(X_explain) - 1
    preds = model.predict(X_explain)
    contributions = sorted(
        [
            {
                "feature": feat,
                "feature_value": round(float(X_explain.iloc[last_idx][feat]), 4),
                "shap_value": round(float(shap_values[last_idx, j]), 4),
            }
            for j, feat in enumerate(feature_names)
        ],
        key=lambda item: abs(item["shap_value"]),
        reverse=True,
    )

    sample_explanation = {
        "period": periods[last_idx] if periods and last_idx < len(periods) else f"index_{last_idx}",
        "base_value": round(base_value, 4),
        "prediction": round(float(preds[last_idx]), 4),
        "actual": round(float(y_actual[last_idx]), 4) if y_actual is not None and last_idx < len(y_actual) else None,
        "contributions": contributions,
    }

    return {
        "method": "SHAP TreeExplainer",
        "global_importance": global_importance,
        "sample_explanation": sample_explanation,
        "disclaimer": (
            "SHAP values explain how input features influenced this Random Forest model's "
            "predictions. They indicate model contribution, not real-world causation."
        ),
    }
