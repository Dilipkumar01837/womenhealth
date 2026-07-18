"""
PCOS Prediction database model.

Extended with ML explainability columns:
- model_confidence: calibrated confidence distance from 0.5 decision boundary
- explanation: human-readable SHAP narrative
- top_risk_factors: JSONB array of top risk-increasing features
- doctor_recommendation: personalised referral text
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import RiskLevel

if TYPE_CHECKING:
    from app.models.user import User


class PCOSPrediction(Base):
    __tablename__ = "pcos_predictions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    risk_level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel, name="risk_level"), nullable=False)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    recommendations: Mapped[str] = mapped_column(Text, nullable=False)
    # ML explainability fields (nullable for backward compat with existing rows)
    model_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    top_risk_factors: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    doctor_recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="pcos_predictions")

