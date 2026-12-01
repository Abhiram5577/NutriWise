"""FoodItem model for persistent caching of Open Food Facts and USDA food nutrition data."""

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint, Index
from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class FoodItem(Base):
    __tablename__ = "food_items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    source = Column(String(50), nullable=False)  # "OpenFoodFacts" or "USDA"
    source_id = Column(String(100), nullable=False)

    serving_unit = Column(String(50), nullable=False, default="g")
    serving_size_g = Column(Float, nullable=False, default=100.0)

    # Per-100g macronutrients
    calories = Column(Float, nullable=False, default=0.0)
    protein_g = Column(Float, nullable=False, default=0.0)
    carbs_g = Column(Float, nullable=False, default=0.0)
    fat_g = Column(Float, nullable=False, default=0.0)
    fiber_g = Column(Float, nullable=False, default=0.0)

    # Per-100g micronutrients (all 10 target micronutrients)
    vitamin_a_mcg = Column(Float, nullable=False, default=0.0)
    vitamin_c_mg = Column(Float, nullable=False, default=0.0)
    vitamin_d_mcg = Column(Float, nullable=False, default=0.0)
    vitamin_b12_mcg = Column(Float, nullable=False, default=0.0)
    folate_mcg = Column(Float, nullable=False, default=0.0)
    calcium_mg = Column(Float, nullable=False, default=0.0)
    iron_mg = Column(Float, nullable=False, default=0.0)
    magnesium_mg = Column(Float, nullable=False, default=0.0)
    zinc_mg = Column(Float, nullable=False, default=0.0)
    vitamin_b6_mg = Column(Float, nullable=False, default=0.0)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_food_items_source_source_id"),
        Index("ix_food_items_name_lower", "name"),
    )
