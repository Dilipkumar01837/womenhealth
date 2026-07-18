"""
PPD Risk Detection Service — dual-risk ensemble.

Combines two signals for a more robust postpartum depression screening score:

1. **EPDS score** (0–30 scale from the Edinburgh Postnatal Depression Scale).
   Clinical thresholds: ≥13 high, 10–12 moderate, <10 low.

2. **DistilBERT sentiment confidence** on the user's free-text journal entry.
   Provides a continuous signal that captures nuance not captured by
   the structured questionnaire.

Ensemble formula (weighted sum):
    dual_risk = 0.70 × epds_normalised + 0.30 × sentiment_risk_score

Where:
    epds_normalised     = epds_score / 30          (range 0–1)
    sentiment_risk_score = confidence if negative, else (1 - confidence)
"""

from __future__ import annotations

from app.ml.distilbert_sentiment import SentimentResult, analyze_sentiment
from app.ml.ppd_recommendations import PPDRecommendationEngine
from app.models.enums import RiskLevel
from app.schemas.health import PPDAssessmentRequest
from app.services.scoring_engine import EPDScoringEngine

# Weights for the dual-risk ensemble
_EPDS_WEIGHT = 0.70
_SENTIMENT_WEIGHT = 0.30


class PPDRiskDetectionService:
    """
    Production PPD screening pipeline using EPDS + DistilBERT ensemble.

    Returns a rich tuple:
        (epds_score, sentiment_label, risk_level,
         dual_risk_score, sentiment_confidence, journal_sentiment)
    """

    def __init__(self) -> None:
        self.scoring_engine = EPDScoringEngine()
        self.recommendations = PPDRecommendationEngine()

    def assess_full(
        self, payload: PPDAssessmentRequest
    ) -> tuple[int, str, RiskLevel, float, float, str]:
        """
        Run the dual-risk ensemble assessment.

        Returns
        -------
        (epds_score, sentiment_label, risk_level,
         dual_risk_score, sentiment_confidence, journal_sentiment)
        """
        # --- EPDS component ---
        epds_score: int = self.scoring_engine.score(payload.answers)
        epds_normalised = epds_score / 30.0

        # --- DistilBERT sentiment component ---
        sentiment_result: SentimentResult = analyze_sentiment(payload.journal_text)
        sentiment_label: str = sentiment_result.label      # for backward compat
        confidence: float = sentiment_result.confidence

        # Convert sentiment to a "risk" score in [0, 1]
        # Negative sentiment → higher risk; positive → lower risk
        if sentiment_result.label == "negative":
            sentiment_risk_score = confidence
        elif sentiment_result.label == "positive":
            sentiment_risk_score = 1.0 - confidence
        else:
            sentiment_risk_score = 0.5

        # --- Ensemble dual-risk score ---
        dual_risk_score = round(
            _EPDS_WEIGHT * epds_normalised + _SENTIMENT_WEIGHT * sentiment_risk_score, 4
        )

        # --- Final risk classification using EPDS primary + dual-risk modifier ---
        risk_level = self._classify(epds_score, dual_risk_score)

        # Generate recommendations
        self.recommendations.generate(epds_score, sentiment_label, risk_level)

        return (
            epds_score,
            sentiment_label,
            risk_level,
            dual_risk_score,
            round(confidence, 4),
            sentiment_result.label,
        )

    def assess(self, payload: PPDAssessmentRequest) -> tuple[int, str, RiskLevel]:
        """Return the stable, original assessment contract.

        API callers that need the ensemble details should use ``assess_full``.
        Keeping this method to three values prevents existing integrations from
        failing when the additional model metadata is introduced.
        """
        score, sentiment, risk, *_ = self.assess_full(payload)
        return score, sentiment, risk

    @staticmethod
    def _classify(epds_score: int, dual_risk_score: float) -> RiskLevel:
        """
        Classify risk using a combination of EPDS clinical thresholds and
        the ensemble dual-risk score.

        Clinical EPDS thresholds (WHO/NICE):
            ≥13 → high
            10–12 → moderate
            <10 → low

        The dual-risk score can escalate a 'low' EPDS to 'moderate' when
        the journal entry shows strong negative sentiment.
        """
        if epds_score >= 13:
            return RiskLevel.HIGH
        if epds_score >= 10:
            return RiskLevel.MODERATE
        # Sentiment escalation: if dual risk > 0.55 on a low EPDS, escalate
        if dual_risk_score >= 0.55:
            return RiskLevel.MODERATE
        return RiskLevel.LOW
