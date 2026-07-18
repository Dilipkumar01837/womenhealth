"""
SHAP-based explainability for the NurtureHer PCOS Random Forest model.

Provides per-prediction feature importance using TreeSHAP, producing:
- Numerical SHAP values per feature
- Human-readable narrative explaining top contributing factors
- Direction of each feature's influence (risk-increasing / risk-decreasing)

Usage:
    explainer = PCOSShapExplainer()
    explanation = explainer.explain(features, feature_names)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class ShapExplanation:
    """SHAP explanation for a single PCOS prediction."""

    shap_values: dict[str, float]           # feature_name → shap_value
    top_risk_factors: list[str]             # top features increasing risk
    top_protective_factors: list[str]       # top features decreasing risk
    narrative: str                          # human-readable summary
    base_value: float = 0.5                 # model's expected output
    available: bool = True                  # False if SHAP is unavailable


def _fallback_explanation(feature_names: list[str]) -> ShapExplanation:
    return ShapExplanation(
        shap_values={name: 0.0 for name in feature_names},
        top_risk_factors=[],
        top_protective_factors=[],
        narrative="Detailed feature explanation is not available in this environment.",
        available=False,
    )


# ---------------------------------------------------------------------------
# PCOS feature display names for readable narratives
# ---------------------------------------------------------------------------

_FEATURE_LABELS: dict[str, str] = {
    "age": "Age",
    "bmi": "Body Mass Index (BMI)",
    "weight_gain": "Recent weight gain",
    "cycle_irregularity": "Cycle irregularity",
    "hair_growth": "Excess hair growth",
    "skin_darkening": "Skin darkening",
    "follicle_count": "Follicle count",
    "cycle_length": "Cycle length",
}


def _feature_label(name: str) -> str:
    return _FEATURE_LABELS.get(name, name.replace("_", " ").title())


# ---------------------------------------------------------------------------
# Explainer class
# ---------------------------------------------------------------------------


class PCOSShapExplainer:
    """
    Wraps a trained sklearn RandomForestClassifier with SHAP TreeExplainer.

    The explainer is lazily initialised the first time ``explain`` is called.
    If the ``shap`` package is not installed or the model is unavailable, the
    class degrades gracefully by returning a fallback explanation.
    """

    def __init__(self) -> None:
        self._explainer: Optional[object] = None
        self._shap_available: bool = True
        self._initialized: bool = False

    def _init(self, model: object) -> None:
        if self._initialized:
            return
        self._initialized = True
        try:
            import shap  # type: ignore

            self._explainer = shap.TreeExplainer(model)
            logger.info("SHAP TreeExplainer initialised for PCOS model.")
        except Exception as exc:
            self._shap_available = False
            logger.warning("SHAP unavailable (%s); explanation will be basic.", exc)

    def explain(
        self,
        model: object,
        features: list[float],
        feature_names: list[str],
    ) -> ShapExplanation:
        """
        Compute SHAP values for a single prediction vector.

        Parameters
        ----------
        model:
            The trained sklearn model (RandomForestClassifier).
        features:
            Preprocessed feature vector (same order as training).
        feature_names:
            Names of features in the same order as ``features``.

        Returns
        -------
        ShapExplanation
        """
        self._init(model)

        if not self._shap_available or self._explainer is None:
            return _fallback_explanation(feature_names)

        try:
            import numpy as np  # type: ignore

            arr = np.array([features])
            shap_vals = self._explainer.shap_values(arr)  # type: ignore

            # For binary classification shap returns [neg_class, pos_class]
            if isinstance(shap_vals, list) and len(shap_vals) == 2:
                pos_shap = shap_vals[1][0].tolist()
            else:
                pos_shap = shap_vals[0].tolist()

            shap_dict = dict(zip(feature_names, pos_shap))

            # Sort by absolute magnitude
            sorted_feats = sorted(shap_dict.items(), key=lambda x: abs(x[1]), reverse=True)

            top_risk = [
                _feature_label(name)
                for name, val in sorted_feats[:3]
                if val > 0.005
            ]
            top_protective = [
                _feature_label(name)
                for name, val in sorted_feats[:3]
                if val < -0.005
            ]

            # Build narrative
            parts: list[str] = []
            if top_risk:
                parts.append(
                    f"Risk-increasing factors: {', '.join(top_risk)}."
                )
            if top_protective:
                parts.append(
                    f"Risk-reducing factors: {', '.join(top_protective)}."
                )
            if not parts:
                parts.append("No single feature strongly dominates this prediction.")

            narrative = " ".join(parts)

            base: float = 0.5
            try:
                base = float(self._explainer.expected_value)  # type: ignore
                if isinstance(base, (list, tuple)):
                    base = float(base[1])
            except Exception:
                pass

            return ShapExplanation(
                shap_values={k: round(v, 4) for k, v in shap_dict.items()},
                top_risk_factors=top_risk,
                top_protective_factors=top_protective,
                narrative=narrative,
                base_value=round(base, 4),
                available=True,
            )

        except Exception as exc:
            logger.warning("SHAP explain failed (%s); returning fallback.", exc)
            return _fallback_explanation(feature_names)
