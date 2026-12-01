"""User model for authentication and profile ownership."""

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, Text, JSON
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    phone = Column(String(30), nullable=True)
    date_of_birth = Column(String(20), nullable=True)
    avatar_url = Column(Text, nullable=True)
    notification_prefs = Column(JSON, nullable=True)
    read_notification_ids = Column(JSON, nullable=True)
    token_version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    health_profile = relationship("HealthProfile", back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    food_diary_entries = relationship("FoodDiaryEntry", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    symptoms = relationship("Symptom", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    lab_results = relationship("LabResult", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    meal_plans = relationship("MealPlan", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
