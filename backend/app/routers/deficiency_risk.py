"""Deficiency Risk Assessment Router (Milestone 2 — Authenticated PostgreSQL Endpoints)."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.deficiency_assessment import DeficiencyAssessment
from app.models.user import User
from app.services.deficiency_service import (
    aggregate_user_data,
    generate_recommendations,
    get_predictor,
)

router = APIRouter(prefix="/api/deficiency-risk", tags=["Deficiency Risk"])


def _determine_top_risk_level(predictions: List[Dict[str, Any]]) -> str:
    if any(p["risk_level"] == "High" for p in predictions):
        return "High"
    if any(p["risk_level"] == "Moderate" for p in predictions):
        return "Moderate"
    return "Low"


@router.post("/assess")
def assess_user_deficiency_risk(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Aggregate authenticated user's PostgreSQL data (HealthProfile, FoodDiary,
    Symptoms, LabResults), run multi-label XGBoost + Bayesian + TreeSHAP,
    generate recommendations, persist DeficiencyAssessment, and return results.
    """
    ml_payload, readiness = aggregate_user_data(db, current_user.id)
    predictor = get_predictor()
    result = predictor.predict(ml_payload)

    predictions = result["predictions"]
    recommendations = generate_recommendations(
        predictions=predictions,
        dietary_preference=readiness.get("dietary_preference", "omnivore"),
    )
    top_risk_level = _determine_top_risk_level(predictions)

    record = DeficiencyAssessment(
        user_id=current_user.id,
        top_risk_level=top_risk_level,
        data_snapshot=readiness,
        predictions=predictions,
        recommendations=recommendations,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "assessment_id": record.id,
        "created_at": record.created_at.isoformat(),
        "top_risk_level": record.top_risk_level,
        "readiness": readiness,
        "predictions": predictions,
        "summary": result["summary"],
        "recommendations": recommendations,
        "disclaimer": "Risk scores are statistical screening estimates, not a medical diagnosis. Consult a qualified clinician for diagnostic testing.",
    }


@router.get("/history")
def list_assessment_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the authenticated user's saved deficiency assessments ordered newest first."""
    rows = (
        db.query(DeficiencyAssessment)
        .filter(DeficiencyAssessment.user_id == current_user.id)
        .order_by(DeficiencyAssessment.created_at.desc(), DeficiencyAssessment.id.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": r.id,
            "created_at": r.created_at.isoformat(),
            "top_risk_level": r.top_risk_level,
            "data_snapshot": r.data_snapshot,
            "predictions": r.predictions,
            "recommendations": r.recommendations,
        }
        for r in rows
    ]


@router.get("/history/{assessment_id}")
def get_assessment_by_id(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return a single saved deficiency assessment owned by the current user."""
    row = (
        db.query(DeficiencyAssessment)
        .filter(DeficiencyAssessment.id == assessment_id, DeficiencyAssessment.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return {
        "id": row.id,
        "created_at": row.created_at.isoformat(),
        "top_risk_level": row.top_risk_level,
        "data_snapshot": row.data_snapshot,
        "predictions": row.predictions,
        "recommendations": row.recommendations,
    }
