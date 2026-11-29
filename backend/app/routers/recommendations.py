"""
Recommendations router for personalized food suggestions based on ML deficiency risks,
dietary preferences, and allergen exclusions.
"""

from datetime import date
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom
from app.auth import get_current_user
from app.routers.prediction import forward_to_ml
from app.services.recommendation_service import (
    get_recommendations,
    FOOD_CATALOG,
    _SUPPORTED_TARGETS,
    _RDA,
    _RDA_LABEL,
)

router = APIRouter(tags=["Recommendations"])


class DemoRecommendationRequest(BaseModel):
    dietary_preference: Optional[str] = "omnivore"
    allergies: Optional[str] = None
    risk_results: Optional[Dict[str, Any]] = None
    max_results: Optional[int] = 8


class MeRecommendationRequest(BaseModel):
    target_date: Optional[date] = None
    max_results: Optional[int] = 8


async def _fetch_user_risk_results(
    user_id: int,
    eval_date: date,
    profile: Optional[HealthProfile],
    db: Session,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Helper to query user data, invoke ML microservice, and return (risk_data, data_gaps)."""
    data_gaps: List[str] = []

    # Food diary entries for target date
    food_entries = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.user_id == user_id, FoodDiaryEntry.entry_date == eval_date)
        .all()
    )
    if not food_entries:
        data_gaps.append(f"No food diary entries logged for {eval_date}.")

    # Symptoms
    symptoms = (
        db.query(Symptom)
        .filter(Symptom.user_id == user_id)
        .order_by(Symptom.symptom_date.desc())
        .all()
    )

    ml_payload = {
        "health_profile": {
            "age": profile.age if (profile and profile.age is not None) else 30,
            "gender": profile.gender if (profile and profile.gender) else "male",
            "height_cm": profile.height_cm if profile else None,
            "weight_kg": profile.weight_kg if profile else None,
            "activity_level": profile.activity_level if (profile and profile.activity_level) else "sedentary",
            "dietary_preference": profile.dietary_preference if (profile and profile.dietary_preference) else "omnivore",
        },
        "food_diary_entries": [
            {
                "food_name": e.food_name,
                "entry_date": str(e.entry_date),
                "calories": e.calories,
                "protein_g": e.protein_g,
                "carbs_g": e.carbs_g,
                "fat_g": e.fat_g,
                "fiber_g": e.fiber_g,
                "vitamin_a_mcg": e.vitamin_a_mcg,
                "vitamin_c_mg": e.vitamin_c_mg,
                "calcium_mg": e.calcium_mg,
                "iron_mg": e.iron_mg,
                # ML-004 FIX: include Vitamin D, B12, Folate so the ML model
                # receives real diary data instead of silently treating them as unknown
                "vitamin_d_mcg": e.vitamin_d_mcg,
                "vitamin_b12_mcg": e.vitamin_b12_mcg,
                "folate_mcg": e.folate_mcg,
            }
            for e in food_entries
        ],
        "symptoms": [
            {"symptom_name": s.symptom_name, "severity": s.severity}
            for s in symptoms
        ],
        "target_date": str(eval_date),
        "requested_targets": list(_SUPPORTED_TARGETS),
        "allow_zero_baseline": True,
    }

    try:
        ml_resp = await forward_to_ml("predict/from-app", ml_payload)
        risk_data = ml_resp.get("data") if isinstance(ml_resp, dict) else None
        return risk_data, data_gaps
    except Exception as exc:
        data_gaps.append(f"ML risk prediction service unavailable ({type(exc).__name__}). Using nutrient density fallback.")
        return None, data_gaps


@router.get("/recommendations/me")
@router.get("/api/recommendations/me")
@router.post("/recommendations/me")
@router.post("/api/recommendations/me")
async def get_my_recommendations(
    request: Request,
    target_date: Optional[date] = Query(None),
    max_results: int = Query(8, ge=1, le=25),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Authenticated endpoint returning personalized food recommendations for the current user.
    - Uses user's health profile (dietary preferences, allergies).
    - Queries ML predictions for the target date to identify high-risk nutrients.
    - Ranks food catalog items to address deficits while strictly filtering out allergens.
    """
    # If POST with JSON body, check for overrides
    eval_date = target_date
    limit = max_results
    if request.method == "POST":
        try:
            body = await request.json()
            if body.get("target_date"):
                eval_date = date.fromisoformat(body["target_date"])
            if body.get("max_results"):
                limit = int(body["max_results"])
        except Exception:
            pass

    if not eval_date:
        eval_date = date.today()

    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    dietary_pref = profile.dietary_preference if profile else "omnivore"
    allergies = profile.allergies if profile else None

    risk_results, data_gaps = await _fetch_user_risk_results(
        user_id=current_user.id,
        eval_date=eval_date,
        profile=profile,
        db=db,
    )

    rec_result = get_recommendations(
        risk_results=risk_results,
        dietary_preference=dietary_pref,
        allergies_raw=allergies,
        max_results=limit,
        data_gaps=data_gaps,
    )

    rec_result["target_date"] = str(eval_date)
    rec_result["user_id"] = current_user.id
    return rec_result


@router.post("/recommendations/demo")
@router.post("/api/recommendations/demo")
async def get_demo_recommendations(body: DemoRecommendationRequest):
    """
    Public demonstration endpoint to compute food recommendations for arbitrary
    clinical scenarios or simulated ML risk outputs without requiring a saved profile.
    """
    return get_recommendations(
        risk_results=body.risk_results,
        dietary_preference=body.dietary_preference,
        allergies_raw=body.allergies,
        max_results=body.max_results or 8,
    )


@router.get("/recommendations/catalog")
@router.get("/api/recommendations/catalog")
def get_recommendation_catalog():
    """Returns the verified food catalog items and their nutrient profiles."""
    foods = []
    for f in FOOD_CATALOG:
        foods.append({
            "id": f["id"],
            "food_name": f["food_name"],
            "serving_label": f["serving_label"],
            "serving_g": f["serving_g"],
            "diet_tags": sorted(f["diet_tags"]),
            "allergens": sorted(f["allergens"]),
            "nutrients": f["nutrients"],
        })
    return {
        "catalog_size": len(foods),
        "supported_targets": sorted(_SUPPORTED_TARGETS),
        "rda_benchmarks": {
            k: {"rda": _RDA[k], "name": _RDA_LABEL[k][0], "unit": _RDA_LABEL[k][1]}
            for k in _SUPPORTED_TARGETS
        },
        "foods": foods,
    }
