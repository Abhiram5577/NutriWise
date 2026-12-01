"""Restriction-Aware Recipe Recommendation Router."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.health_profile import HealthProfile
from app.models.meal_plan import MealPlan, MealPlanItem
from app.models.user import User
from app.services.recipe_service import get_recipe_for_meal, search_recipes_filtered

router = APIRouter(prefix="/api/recipes", tags=["Recipes"])


@router.get("/for-meal/{item_id}")
async def get_recipe_for_meal_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Resolve a restriction-safe recipe with step-by-step instructions for a MealPlanItem."""
    item = (
        db.query(MealPlanItem)
        .join(MealPlan, MealPlanItem.meal_plan_id == MealPlan.id)
        .filter(MealPlanItem.id == item_id, MealPlan.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Meal plan item not found.")

    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    raw_pref = profile.dietary_preference if profile else "omnivore"
    raw_allergies = profile.allergies if profile else None

    recipe = await get_recipe_for_meal(
        meal_name=item.meal_name,
        dietary_preference=raw_pref,
        allergies=raw_allergies,
    )
    if not recipe:
        raise HTTPException(status_code=404, detail="No restriction-compatible recipe found.")

    return {
        "meal_item_id": item.id,
        "meal_slot": item.meal_slot,
        "target_nutrients": item.target_nutrients,
        "recipe": recipe,
    }


@router.get("/search")
async def search_recipes(
    q: Optional[str] = Query("", description="Meal name, ingredient, or target nutrient"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search restriction-filtered recipes across local catalog and TheMealDB."""
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    raw_pref = profile.dietary_preference if profile else "omnivore"
    raw_allergies = profile.allergies if profile else None

    recipes = await search_recipes_filtered(
        query=q or "",
        dietary_preference=raw_pref,
        allergies=raw_allergies,
    )
    return {
        "query": q or "",
        "count": len(recipes),
        "recipes": recipes,
    }
