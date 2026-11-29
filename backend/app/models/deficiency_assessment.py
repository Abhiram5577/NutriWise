"""Deficiency assessment history model for Milestone 2 ML risk predictions."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class DeficiencyAssessment(Base):
    __tablename__ = "deficiency_assessments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=utc_now, nullable=False, index=True)
    top_risk_level = Column(String(20), nullable=False, default="Low")
    data_snapshot = Column(JSON, nullable=False)
    predictions = Column(JSON, nullable=False)
    recommendations = Column(JSON, nullable=False)
