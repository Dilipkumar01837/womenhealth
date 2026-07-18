"""
Enhanced PCOS Prediction Service with SHAP explainability, feature importance,
calibrated confidence scoring, and doctor recommendations.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.ml.model_loader import load_pcos_model
from app.ml.pcos_recommendations import PCOSRecommendationEngine
from app.ml.preprocessing import FEATURE_ORDER, preprocess_pcos_features
from app.ml.shap_explainer import PCOSShapExplainer, ShapExplanation
from app.models.enums import RiskLevel
from app.schemas.health import PCOSPredictRequest

logger = logging.getLogger(__name__)

# Singleton explainer — one per process
_shap_explainer = PCOSShapExplainer()


@dataclass
class PCOSPredictionResult:
    """Full PCOS prediction result with ML explainability."""

    risk_level: RiskLevel
    probability: float
    recommendations: str
    model_confidence: float
    feature_importance: dict[str, float]
    explanation: str
    top_risk_factors: list[str]
    doctor_recommendation: str


def _doctor_recommendation(risk: RiskLevel, probability: float) -> str:
    """Generate doctor-referral text based on risk level."""
    if risk == RiskLevel.HIGH:
        return (
            "Urgent referral recommended. Consult a gynecologist or reproductive "
            "endocrinologist for hormonal panel (LH/FSH ratio, testosterone, insulin), "
            "pelvic ultrasound, and metabolic assessment. Early intervention improves outcomes."
        )
    if risk == RiskLevel.MODERATE:
        return (
            "Clinical review advised within 4–6 weeks. Discuss cycle history, weight trends, "
            "and symptoms with your doctor. Preventive lifestyle interventions (diet, exercise) "
            "are recommended while awaiting evaluation."
        )
    return (
        "No immediate clinical referral required. Continue routine annual gynecological "
        "checkups. Maintain a healthy lifestyle and re-screen if new symptoms (irregular cycles, "
        "excess hair growth, unexplained weight gain) emerge."
    )


class PCOSPredictionService:
    """
    Production PCOS prediction pipeline combining:
    - Random Forest probability estimation
    - SHAP TreeExplainer for per-prediction explainability
    - Feature importance ranking
    - Calibrated confidence score
    - Doctor and lifestyle recommendations
    """

    def __init__(self) -> None:
        self.recommendations = PCOSRecommendationEngine()

    # ------------------------------------------------------------------
    # New full-result method
    # ------------------------------------------------------------------

    def predict_full(self, payload: PCOSPredictRequest) -> PCOSPredictionResult:
        """
        Run the complete PCOS prediction pipeline and return a rich result
        object including SHAP explanations and doctor recommendations.
        """
        features = preprocess_pcos_features(payload)
        model = load_pcos_model()

        proba_arr = model.predict_proba([features])[0]
        probability = round(float(max(0.0, min(proba_arr[1], 1.0))), 4)

        # Model confidence = distance of probability from 0.5 boundary
        model_confidence = round(abs(probability - 0.5) * 2, 4)

        risk = self._classify(probability)
        recommendation_text = self.recommendations.generate(payload, risk, probability)
        doctor_rec = _doctor_recommendation(risk, probability)

        # SHAP explainability
        explanation: ShapExplanation = _shap_explainer.explain(
            model, features, FEATURE_ORDER
        )

        return PCOSPredictionResult(
            risk_level=risk,
            probability=probability,
            recommendations=recommendation_text,
            model_confidence=model_confidence,
            feature_importance=explanation.shap_values,
            explanation=explanation.narrative,
            top_risk_factors=explanation.top_risk_factors,
            doctor_recommendation=doctor_rec,
        )

    # ------------------------------------------------------------------
    # Backward-compatible method (used by existing PCOSService)
    # ------------------------------------------------------------------

    def predict(self, payload: PCOSPredictRequest) -> tuple[RiskLevel, float, str]:
        """Backward-compatible predict() → (risk, probability, recommendations)."""
        result = self.predict_full(payload)
        return result.risk_level, result.probability, result.recommendations

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _classify(probability: float) -> RiskLevel:
        if probability >= 0.65:
            return RiskLevel.HIGH
        if probability >= 0.35:
            return RiskLevel.MODERATE
        return RiskLevel.LOW

