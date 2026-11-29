"""
Meal Plan SQLAlchemy Models.
Stores 7-day personalized meal plans and associated daily meal slots.
"""

from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class MealPlan(Base):
    """A generated 7-day nutritional meal plan for a specific user."""
    __tablename__ = "meal_plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    start_date = Column(Date, nullable=False, default=date.today)
    target_deficiencies = Column(JSON, nullable=True)  # List of target deficiencies e.g. ["iron", "vitamin_d"]
    dietary_preference = Column(String(50), nullable=True)
    allergies = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="active")  # active, completed, archived
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    user = relationship("User", back_populates="meal_plans")
    days = relationship("MealPlanDay", back_populates="meal_plan", cascade="all, delete-orphan", order_by="MealPlanDay.day_number")


class MealPlanDay(Base):
    """A single day (1-7) within a meal plan containing meal items and recipes."""
    __tablename__ = "meal_plan_days"

    id = Column(Integer, primary_key=True, index=True)
    meal_plan_id = Column(Integer, ForeignKey("meal_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number = Column(Integer, nullable=False)  # 1 to 7
    day_name = Column(String(20), nullable=False)  # e.g. "Monday", "Day 1"
    
    # Structured JSON for each meal category:
    # [{"name": "...", "portion": "...", "calories": 400, "nutrients": {...}, "recipe_query": "..."}]
    breakfast = Column(JSON, nullable=False, default=dict)
    lunch = Column(JSON, nullable=False, default=dict)
    dinner = Column(JSON, nullable=False, default=dict)
    snack = Column(JSON, nullable=False, default=dict)
    
    daily_nutrients = Column(JSON, nullable=True)  # estimated totals e.g. calories, iron, b12, etc.

    # Relationships
    meal_plan = relationship("MealPlan", back_populates="days")

