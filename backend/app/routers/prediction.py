"""ML Prediction router proxying requests to the NutriWise ML microservice with strict auth and user isolation."""

import os
from datetime import date
from typing import Any, Dict, List, Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom
from app.auth import get_current_user

router = APIRouter(tags=["ML Predictions"])

ML_SERVICE_URL = os.getenv("ML_SERVICE_URL", "http://127.0.0.1:8001")


async def forward_to_ml(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{ML_SERVICE_URL.rstrip('/')}/{endpoint.lstrip('/')}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=resp.json() if "application/json" in resp.headers.get("content-type", "") else resp.text,
                )
            return resp.json()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail=(
                f"NutriWise ML prediction service is offline at {ML_SERVICE_URL}. "
                "Please start it with: 'cd ml/src && python -m uvicorn api:app --port 8001 --reload'"
            ),
        )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="ML prediction service timed out.")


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
async def predict_direct(request: Request):
    """Direct ML prediction endpoint using raw ML feature payload."""
    payload = await request.json()
    return await forward_to_ml("predict", payload)


@router.post("/predict/from-app")
@router.post("/api/predict/from-app")
async def predict_from_app(request: Request):
    """
    Forward application data structures directly to the ML microservice.
    Does not access or expose any user's database records.
    """
    payload = await request.json()
    return await forward_to_ml("predict/from-app", payload)
