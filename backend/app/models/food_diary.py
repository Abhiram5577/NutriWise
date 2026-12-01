"""Food diary entry model with macro and micronutrient tracking."""

from datetime import datetime, date, timezone

from sqlalchemy import Column, Integer, String, Float, DateTime, Date, ForeignKey, Text, Index
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class FoodDiaryEntry(Base):
    __tablename__ = "food_diary_entries"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Food info
    food_name = Column(String(255), nullable=False)
    quantity_g = Column(Float, nullable=False)
    meal_type = Column(String(50), nullable=False)  # breakfast, lunch, dinner, snack
    notes = Column(Text, nullable=True)

    # Source tracking (for deduplication and data quality)
    food_source = Column(String(50), nullable=True)    # e.g. "openfoodfacts", "USDA", "manual"
    food_source_id = Column(String(100), nullable=True)  # e.g. OFF barcode or USDA FDC ID
    serving_unit = Column(String(50), nullable=True)    # e.g. "g", "cup", "medium apple"

    # Date for grouping / date-based queries
    entry_date = Column(Date, default=date.today, nullable=False, index=True)

    # Macronutrients (stored as consumed quantity, not per-100g)
    calories = Column(Float, nullable=True)
    protein_g = Column(Float, nullable=True)
    carbs_g = Column(Float, nullable=True)
    fat_g = Column(Float, nullable=True)
    fiber_g = Column(Float, nullable=True)

    # Micronutrients (all 10 target micronutrients)
    vitamin_a_mcg = Column(Float, nullable=True)
    vitamin_c_mg = Column(Float, nullable=True)
    vitamin_d_mcg = Column(Float, nullable=True)
    vitamin_b12_mcg = Column(Float, nullable=True)
    folate_mcg = Column(Float, nullable=True)
    calcium_mg = Column(Float, nullable=True)
    iron_mg = Column(Float, nullable=True)
    magnesium_mg = Column(Float, nullable=True)
    zinc_mg = Column(Float, nullable=True)
    vitamin_b6_mg = Column(Float, nullable=True)

    logged_at = Column(DateTime, default=utc_now)

    # Composite index for rapid date-based user meal aggregation
    __table_args__ = (
        Index("ix_food_diary_user_date", "user_id", "entry_date"),
    )

    # Relationships
    user = relationship("User", back_populates="food_diary_entries")
