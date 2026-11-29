"""ML Prediction router proxying requests to the NutriWise ML microservice with strict auth, user isolation, and in-process fallback."""

import os
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom
from app.auth import get_current_user

router = APIRouter(tags=["ML Predictions"])

# Request schemas for strict validation across both microservice and in-process execution
class PredictionRequestSchema(BaseModel):
    age: int = Field(..., ge=18, le=110, description="Age in years (18-110)")
    gender: int = Field(..., description="0=Female, 1=Male")
    bmi: float = Field(..., ge=10, le=80, description="Body Mass Index")
    is_pregnant: int = Field(0, description="0=No, 1=Yes")
    is_smoker: int = Field(0, description="0=No, 1=Yes")
    activity_level: int = Field(0, ge=0, le=4, description="0=sedentary to 4=very_active")
    dietary_preference: int = Field(0, ge=0, le=2, description="0=omnivore, 1=vegetarian, 2=vegan")
    dietary_iron_mg: float = Field(0.0)
    dietary_calcium_mg: float = Field(0.0)
    dietary_vitamin_d_mcg: float = Field(0.0)
    dietary_vitamin_b12_mcg: float = Field(0.0)
    dietary_folate_mcg: float = Field(0.0)
    dietary_vitamin_c_mg: float = Field(0.0)
    dietary_protein_g: float = Field(0.0)
    dietary_calories_kcal: float = Field(0.0)
    dietary_fiber_g: float = Field(0.0)
    symptom_fatigue: int = Field(0)
    symptom_hair_loss: int = Field(0)
    symptom_skin_issues: int = Field(0)
    symptom_muscle_weakness: int = Field(0)
    symptom_mood_low: int = Field(0)
    symptom_bone_pain: int = Field(0)
    symptom_tingling: int = Field(0)
    symptom_cold_intolerance: int = Field(0)
    requested_targets: Optional[List[str]] = None

class FoodDiaryItemSchema(BaseModel):
    food_name: Optional[str] = None
    entry_date: Optional[str] = None
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    vitamin_a_mcg: Optional[float] = None
    vitamin_c_mg: Optional[float] = None
    calcium_mg: Optional[float] = None
    iron_mg: Optional[float] = None
    vitamin_d_mcg: Optional[float] = None
    vitamin_b12_mcg: Optional[float] = None
    folate_mcg: Optional[float] = None

class SymptomItemSchema(BaseModel):
    symptom_name: str
    severity: str = "moderate"

class HealthProfileDataSchema(BaseModel):
    age: Optional[int] = 30
    gender: Optional[str] = "male"
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    activity_level: Optional[str] = "sedentary"
    dietary_preference: Optional[str] = "omnivore"

class IntegrationRequestSchema(BaseModel):
    health_profile: HealthProfileDataSchema
    food_diary_entries: List[FoodDiaryItemSchema] = []
    symptoms: List[SymptomItemSchema] = []
    requested_targets: Optional[List[str]] = None
    target_date: Optional[str] = None
    allow_zero_baseline: Optional[bool] = False

ML_SERVICE_URL = os.getenv("ML_SERVICE_URL", "http://127.0.0.1:8001")

# Lazy-loaded in-process predictor fallback
_in_process_predictor = None

def _get_in_process_predictor():
    global _in_process_predictor
    if _in_process_predictor is None:
        ml_src_path = str((Path(__file__).resolve().parent.parent.parent.parent / "ml" / "src").resolve())
        if ml_src_path not in sys.path:
            sys.path.insert(0, ml_src_path)
        from predictor import NutritionalRiskPredictor
        _in_process_predictor = NutritionalRiskPredictor()
    return _in_process_predictor


def _predict_in_process(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Execute prediction in-process when the standalone HTTP microservice is unreachable."""
    predictor = _get_in_process_predictor()
    ml_src_path = str((Path(__file__).resolve().parent.parent.parent.parent / "ml" / "src").resolve())
    if ml_src_path not in sys.path:
        sys.path.insert(0, ml_src_path)
    
    clean_endpoint = endpoint.lstrip("/")
    if clean_endpoint in ("predict/from-app", "api/predict/from-app"):
        from integration import build_prediction_request
        feature_payload, data_gaps, field_mapping = build_prediction_request(
            health_profile=payload.get("health_profile", {}),
            food_diary_entries=payload.get("food_diary_entries", []),
            symptoms=payload.get("symptoms", []),
            requested_targets=payload.get("requested_targets"),
            target_date=payload.get("target_date"),
            allow_zero_baseline=bool(payload.get("allow_zero_baseline", False)),
        )
        targets = feature_payload.pop("requested_targets", None)
        results = predictor.predict(feature_payload, requested_targets=targets)
        return {
            "status": "success",
            "message": "Risk estimates generated from application data (in-process fallback)",
            "data": results,
            "data_gaps": data_gaps,
            "field_mapping": field_mapping,
        }
    elif clean_endpoint in ("predict", "api/predict"):
        req_payload = dict(payload)
        targets = req_payload.pop("requested_targets", None)
        results = predictor.predict(req_payload, requested_targets=targets)
        return {
            "status": "success",
            "message": "Deficiency predictions generated (in-process fallback)",
            "data": results,
        }
    else:
        raise ValueError(f"Unknown in-process prediction endpoint: {endpoint}")


async def forward_to_ml(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{ML_SERVICE_URL.rstrip('/')}/{endpoint.lstrip('/')}"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=resp.json() if "application/json" in resp.headers.get("content-type", "") else resp.text,
                )
            return resp.json()
    except (httpx.ConnectError, httpx.TimeoutException):
        # Fallback to direct in-process ML predictor
        try:
            return _predict_in_process(endpoint, payload)
        except Exception as in_proc_err:
            raise HTTPException(
                status_code=503,
                detail=f"ML service unreachable and in-process fallback failed: {in_proc_err}",
            )


class PersonalPredictionRequest(BaseModel):
    target_date: Optional[date] = None
    requested_targets: Optional[List[str]] = None
    allow_zero_baseline: Optional[bool] = False


# ── Protected Personal Predictions (Derived from Authenticated Session) ──────

@router.post("/predict/me")
@router.post("/api/predict/me")
async def predict_for_current_user(
    body: Optional[PersonalPredictionRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Secure personal risk prediction for the authenticated user.
    - Strictly derives user identity from JWT session/token (never trusts client user ID).
    - Prevents cross-user access.
    - Isolates dietary evaluation to a single target date (never combines multiple days).
    """
    req = body or PersonalPredictionRequest()
    eval_date = req.target_date or date.today()

    # 1. Fetch user health profile from DB (isolated to current_user.id)
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()

    # 2. Fetch user food entries strictly for the target date (single-day isolation)
    food_entries = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.user_id == current_user.id, FoodDiaryEntry.entry_date == eval_date)
        .all()
    )

    # 3. Fetch active symptoms for the user
    symptoms = (
        db.query(Symptom)
        .filter(Symptom.user_id == current_user.id)
        .order_by(Symptom.symptom_date.desc())
        .all()
    )

    # 4. Construct server-side ML payload without client tampering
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
                "vitamin_d_mcg": e.vitamin_d_mcg,
                "vitamin_b12_mcg": e.vitamin_b12_mcg,
                "folate_mcg": e.folate_mcg,
                "calcium_mg": e.calcium_mg,
                "iron_mg": e.iron_mg,
            }
            for e in food_entries
        ],
        "symptoms": [
            {
                "symptom_name": s.symptom_name,
                "severity": s.severity,
            }
            for s in symptoms
        ],
        "target_date": str(eval_date),
        "requested_targets": req.requested_targets,
        "allow_zero_baseline": bool(req.allow_zero_baseline),
    }

    res = await forward_to_ml("predict/from-app", ml_payload)
    res["mode"] = "live_user"
    res["evaluated_date"] = str(eval_date)
    res["user_id"] = current_user.id
    return res


# ── Demo / Simulation Endpoints (Explicitly Isolated from Real User Data) ─────

@router.post("/predict/demo")
@router.post("/api/predict/demo")
async def predict_demo_scenario(request: Request):
    """
    Public demonstration endpoint for simulated clinical scenarios.
    Explicitly labeled as demo mode and separate from real-user data.
    """
    payload = await request.json()
    # Force allow_zero_baseline for demo archetypes if requested
    res = await forward_to_ml("predict/from-app", payload)
    res["mode"] = "demo"
    return res


# ── Direct & Integration Endpoints ───────────────────────────────────────────

@router.post("/predict")
@router.post("/api/predict")
async def predict_direct(body: PredictionRequestSchema):
    """Direct ML prediction endpoint using raw ML feature payload (strictly validated)."""
    payload = body.model_dump()
    return await forward_to_ml("predict", payload)


@router.post("/predict/from-app")
@router.post("/api/predict/from-app")
async def predict_from_app(body: IntegrationRequestSchema):
    """
    Forward application data structures directly to the ML microservice (strictly validated).
    Does not access or expose any user's database records.
    """
    payload = body.model_dump()
    return await forward_to_ml("predict/from-app", payload)
