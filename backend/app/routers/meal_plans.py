"""7-Day Personalized Meal Plan Router."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.meal_planner_service import (
    generate_and_save_meal_plan,
    get_current_meal_plan_for_user,
    log_meal_item_to_diary,
    replace_meal_item,
    toggle_meal_item_completion,
)

router = APIRouter(prefix="/api/meal-plans", tags=["Meal Plans"])


@router.post("/generate")
def generate_meal_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and persist a new active 7-day restriction-aware meal plan."""
    return generate_and_save_meal_plan(db=db, user_id=current_user.id)


@router.get("/current")
def get_current_meal_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated user's active 7-day meal plan and adherence stats."""
    return get_current_meal_plan_for_user(db=db, user_id=current_user.id)


@router.patch("/items/{item_id}/toggle")
def toggle_meal_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Toggle meal completion status and return updated 7-day adherence."""
    result = toggle_meal_item_completion(db=db, user_id=current_user.id, item_id=item_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Meal plan item not found.")
    return result


@router.patch("/items/{item_id}/replace")
def replace_meal_plan_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Replace a meal item in the active 7-day plan with a restriction-safe alternative."""
    result = replace_meal_item(db=db, user_id=current_user.id, item_id=item_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Active meal plan item not found or no alternative available.")
    return result


@router.post("/items/{item_id}/log-diary")
def log_meal_plan_item_to_diary(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Log a planned meal item directly into today's Food Diary with duplicate protection."""
    result = log_meal_item_to_diary(db=db, user_id=current_user.id, item_id=item_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Active meal plan item not found.")
    return result
