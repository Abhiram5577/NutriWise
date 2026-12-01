"""Restriction-Aware Food Recommendations Router."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.deficiency_assessment import DeficiencyAssessment
from app.models.health_profile import HealthProfile
from app.models.user import User
from app.services.food_recommendation_service import (
    build_deficiency_food_recommendations,
    normalize_dietary_preference,
    parse_allergens,
    verify_food_nutrients,
)

router = APIRouter(prefix="/api/food-recommendations", tags=["Food Recommendations"])


@router.get("/")
def get_personalized_food_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Fetch the authenticated user's latest DeficiencyAssessment and HealthProfile,
    and return restriction-filtered, nutrient-dense food recommendations ranked
    by highest deficiency risk.
    """
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    latest_assessment = (
        db.query(DeficiencyAssessment)
        .filter(DeficiencyAssessment.user_id == current_user.id)
        .order_by(DeficiencyAssessment.created_at.desc(), DeficiencyAssessment.id.desc())
        .first()
    )

    raw_pref = profile.dietary_preference if profile else "omnivore"
    raw_allergies = profile.allergies if profile else None

    if not latest_assessment or not latest_assessment.predictions:
        return {
            "has_assessment": False,
            "assessment_id": None,
            "message": "Run a Deficiency Risk Assessment first to receive deficiency-targeted food recommendations.",
            "applied_filters": {
                "dietary_preference": normalize_dietary_preference(raw_pref),
                "raw_dietary_preference": raw_pref or "omnivore",
                "excluded_allergens": sorted(parse_allergens(raw_allergies, raw_pref)),
            },
            "deficiency_recommendations": [],
        }

    result = build_deficiency_food_recommendations(
        predictions=latest_assessment.predictions,
        dietary_preference=raw_pref,
        allergies=raw_allergies,
    )
    return {
        "has_assessment": True,
        "assessment_id": latest_assessment.id,
        "assessment_created_at": latest_assessment.created_at.isoformat(),
        "top_risk_level": latest_assessment.top_risk_level,
        **result,
    }


@router.get("/verify-food")
async def verify_recommended_food(
    q: str = Query(..., min_length=1, description="Recommended or searched food name"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch live per-100g nutrient values from USDA FoodData Central / food_items cache."""
    return await verify_food_nutrients(query=q, db=db)
