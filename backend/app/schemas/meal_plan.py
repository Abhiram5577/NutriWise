"""Pydantic schemas for 7-Day Meal Plans."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class MealItemSchema(BaseModel):
    name: str
    portion: str
    calories: Optional[float] = None
    target_nutrients: List[str] = []
    recipe_query: str
    notes: Optional[str] = None


class MealPlanDayResponse(BaseModel):
    id: Optional[int] = None
    day_number: int
    day_name: str
    breakfast: Dict[str, Any]
    lunch: Dict[str, Any]
    dinner: Dict[str, Any]
    snack: Dict[str, Any]
    daily_nutrients: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class MealPlanResponse(BaseModel):
    id: int
    user_id: int
    start_date: date
    target_deficiencies: List[str]
    dietary_preference: Optional[str]
    allergies: Optional[str]
    status: str
    notes: Optional[str]
    created_at: datetime
    days: List[MealPlanDayResponse] = []

    class Config:
        from_attributes = True


class MealPlanGenerateRequest(BaseModel):
    target_date: Optional[date] = None
    dietary_preference: Optional[str] = None
    allergies: Optional[str] = None
    target_deficiencies: Optional[List[str]] = None
    calorie_target: Optional[int] = Field(default=2000, ge=1200, le=4500)

