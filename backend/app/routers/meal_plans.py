"""
Meal Plan Router.
Handles endpoints for generating, retrieving, and activating 7-day personalized meal plans.
"""

from datetime import date
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.meal_plan import MealPlan, MealPlanDay
from app.auth import get_current_user
from app.schemas.meal_plan import MealPlanResponse, MealPlanGenerateRequest
from app.services.meal_planner_service import generate_7_day_plan

router = APIRouter(prefix="/meal-plans", tags=["Meal Planner"])


@router.get("/current", response_model=Optional[MealPlanResponse])
@router.get("/api/meal-plans/current", response_model=Optional[MealPlanResponse])
def get_current_meal_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the user's latest active 7-day meal plan."""
    plan = (
        db.query(MealPlan)
        .filter(MealPlan.user_id == current_user.id, MealPlan.status == "active")
        .order_by(MealPlan.created_at.desc())
        .first()
    )
    return plan


@router.post("/generate", response_model=MealPlanResponse)
@router.post("/api/meal-plans/generate", response_model=MealPlanResponse)
def generate_meal_plan(
    request: Optional[MealPlanGenerateRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and store a new personalized 7-day meal plan for the authenticated user."""
    req = request or MealPlanGenerateRequest()

    # Load health profile for preferences and allergies if not explicitly supplied
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    dietary_pref = req.dietary_preference or (profile.dietary_preference if profile else "omnivore") or "omnivore"
    allergies = req.allergies or (profile.allergies if profile else None)

    # Archive previous active plans
    db.query(MealPlan).filter(MealPlan.user_id == current_user.id, MealPlan.status == "active").update(
        {"status": "archived"}
    )
    db.commit()

    # Generate plan payload
    plan_data = generate_7_day_plan(
        dietary_preference=dietary_pref,
        allergies=allergies,
        target_deficiencies=req.target_deficiencies,
        start_date=req.target_date or date.today(),
        calorie_target=req.calorie_target or 2000,
    )

    new_plan = MealPlan(
        user_id=current_user.id,
        start_date=req.target_date or date.today(),
        target_deficiencies=plan_data["target_deficiencies"],
        dietary_preference=dietary_pref,
        allergies=allergies,
        status="active",
        notes=plan_data["notes"],
    )
    db.add(new_plan)
    db.commit()
    db.refresh(new_plan)

    # Insert days
    for day_item in plan_data["days"]:
        day_record = MealPlanDay(
            meal_plan_id=new_plan.id,
            day_number=day_item["day_number"],
            day_name=day_item["day_name"],
            breakfast=day_item["breakfast"],
            lunch=day_item["lunch"],
            dinner=day_item["dinner"],
            snack=day_item["snack"],
            daily_nutrients=day_item["daily_nutrients"],
        )
        db.add(day_record)

    db.commit()
    db.refresh(new_plan)
    return new_plan

