"""Meal plan and daily meal item models for personalized 7-day schedules."""

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class MealPlan(Base):
    __tablename__ = "meal_plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=utc_now, nullable=False, index=True)
    start_date = Column(Date, default=date.today, nullable=False)
    target_deficiencies = Column(JSON, nullable=False, default=list)
    applied_filters = Column(JSON, nullable=False, default=dict)
    daily_calorie_target = Column(Integer, nullable=False, default=2000)
    is_active = Column(Boolean, nullable=False, default=True, index=True)

    user = relationship("User", back_populates="meal_plans")
    items = relationship(
        "MealPlanItem",
        back_populates="meal_plan",
        cascade="all, delete-orphan",
        order_by="MealPlanItem.day_number, MealPlanItem.id",
    )


class MealPlanItem(Base):
    __tablename__ = "meal_plan_items"

    id = Column(Integer, primary_key=True, index=True)
    meal_plan_id = Column(Integer, ForeignKey("meal_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number = Column(Integer, nullable=False)
    day_label = Column(String(40), nullable=False)
    meal_slot = Column(String(20), nullable=False)  # Breakfast, Lunch, Dinner, Snack
    meal_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    ingredients = Column(JSON, nullable=False, default=list)
    target_nutrients = Column(JSON, nullable=False, default=list)
    calories = Column(Float, nullable=False, default=0.0)
    protein_g = Column(Float, nullable=False, default=0.0)
    carbs_g = Column(Float, nullable=False, default=0.0)
    fat_g = Column(Float, nullable=False, default=0.0)
    dietary_tags = Column(JSON, nullable=False, default=list)
    is_completed = Column(Boolean, nullable=False, default=False)
    completed_at = Column(DateTime, nullable=True)

    meal_plan = relationship("MealPlan", back_populates="items")
