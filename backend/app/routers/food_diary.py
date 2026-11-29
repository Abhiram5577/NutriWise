"""Food diary CRUD router with date-boundary enforcement, server-side nutrient scaling, and daily summary."""

from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_diary import FoodDiaryEntry
from app.models.food_item import FoodItem
from app.models.health_profile import HealthProfile
from app.models.user import User
from app.schemas.food_diary import FoodDiaryCreate, FoodDiaryUpdate, FoodDiaryResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/food-diary", tags=["Food Diary"])

NUTRIENT_FIELDS = (
    "calories",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "vitamin_a_mcg",
    "vitamin_c_mg",
    "vitamin_d_mcg",
    "vitamin_b12_mcg",
    "folate_mcg",
    "calcium_mg",
    "iron_mg",
)

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def _validate_read_date(entry_date: date, current_user: User) -> None:
    """Validate that entry_date is between the user's signup date and today."""
    today = date.today()
    signup_date = current_user.created_at.date() if current_user.created_at else today
    if entry_date < signup_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date cannot be before your signup date ({signup_date.isoformat()}).",
        )
    if entry_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date cannot be in the future (today is {today.isoformat()}).",
        )


def _require_today(entry_date: date, action: str = "modify") -> None:
    """Enforce that create/update/delete operations only occur on today's date."""
    today = date.today()
    if entry_date != today:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot {action} food diary entries for {entry_date.isoformat()}. Only today's entries ({today.isoformat()}) can be modified.",
        )


def _lookup_food_item(
    db: Session,
    food_item_id: Optional[int] = None,
    food_source_id: Optional[str] = None,
) -> Optional[FoodItem]:
    """Find a FoodItem by primary key or source_id."""
    if food_item_id is not None:
        item = db.query(FoodItem).filter(FoodItem.id == food_item_id).first()
        if item:
            return item
    if food_source_id:
        return db.query(FoodItem).filter(FoodItem.source_id == str(food_source_id)).first()
    return None


def _scale_nutrients_from_food_item(food_item: FoodItem, quantity_g: float) -> Dict[str, float]:
    """Scale per-100g nutrients in FoodItem to the consumed quantity_g."""
    factor = quantity_g / 100.0
    return {
        "calories": round(food_item.calories * factor, 1),
        "protein_g": round(food_item.protein_g * factor, 1),
        "carbs_g": round(food_item.carbs_g * factor, 1),
        "fat_g": round(food_item.fat_g * factor, 1),
        "fiber_g": round(food_item.fiber_g * factor, 1),
        "vitamin_a_mcg": round(food_item.vitamin_a_mcg * factor, 3),
        "vitamin_c_mg": round(food_item.vitamin_c_mg * factor, 3),
        "vitamin_d_mcg": round(food_item.vitamin_d_mcg * factor, 3),
        "vitamin_b12_mcg": round(food_item.vitamin_b12_mcg * factor, 3),
        "folate_mcg": round(food_item.folate_mcg * factor, 3),
        "calcium_mg": round(food_item.calcium_mg * factor, 3),
        "iron_mg": round(food_item.iron_mg * factor, 3),
    }


def _compute_daily_targets(profile: Optional[HealthProfile]) -> Dict[str, Any]:
    """Calculate personalized daily macro and micronutrient targets from HealthProfile."""
    age = (profile.age if profile and profile.age else 30)
    gender = (profile.gender.lower() if profile and profile.gender else "female")
    weight_kg = (profile.weight_kg if profile and profile.weight_kg else 65.0)
    height_cm = (profile.height_cm if profile and profile.height_cm else 168.0)
    activity = (profile.activity_level.lower() if profile and profile.activity_level else "moderate")
    goal_raw = (profile.health_goals.strip() if profile and profile.health_goals else "General Wellness")

    # Mifflin-St Jeor BMR
    s = 5.0 if gender == "male" else -161.0
    bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + s
    tdee = bmr * ACTIVITY_MULTIPLIERS.get(activity, 1.55)

    goal_lower = goal_raw.lower()
    if "loss" in goal_lower or "lose" in goal_lower or "cut" in goal_lower:
        calories_target = max(1200.0, tdee - 400.0)
    elif "gain" in goal_lower or "muscle" in goal_lower or "bulk" in goal_lower:
        calories_target = tdee + 300.0
    else:
        calories_target = tdee

    calories_target = round(calories_target, 0)
    protein_target = round((calories_target * 0.25) / 4.0, 1)
    carbs_target = round((calories_target * 0.45) / 4.0, 1)
    fat_target = round((calories_target * 0.30) / 9.0, 1)
    fiber_target = 38.0 if gender == "male" else 25.0

    # Gender/age-aware micronutrient RDAs
    is_female_repro = gender == "female" and age <= 50
    iron_target = 18.0 if is_female_repro else 8.0
    calcium_target = 1200.0 if age > 50 else 1000.0
    vit_a_target = 900.0 if gender == "male" else 700.0
    vit_c_target = 90.0 if gender == "male" else 75.0
    vit_d_target = 20.0 if age > 70 else 15.0
    vit_b12_target = 2.4
    folate_target = 400.0

    targets = {
        "calories": calories_target,
        "protein_g": protein_target,
        "carbs_g": carbs_target,
        "fat_g": fat_target,
        "fiber_g": fiber_target,
        "vitamin_a_mcg": vit_a_target,
        "vitamin_c_mg": vit_c_target,
        "vitamin_d_mcg": vit_d_target,
        "vitamin_b12_mcg": vit_b12_target,
        "folate_mcg": folate_target,
        "calcium_mg": calcium_target,
        "iron_mg": iron_target,
    }
    return {"targets": targets, "active_health_goal": goal_raw}


@router.get("/", response_model=List[FoodDiaryResponse])
def list_entries(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all food diary entries for the current user, newest first."""
    entries = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.user_id == current_user.id)
        .order_by(FoodDiaryEntry.logged_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return entries


@router.get("/date/{entry_date}", response_model=List[FoodDiaryResponse])
def list_entries_by_date(
    entry_date: date,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all food diary entries for a valid date (signup date through today), ordered by meal type."""
    _validate_read_date(entry_date, current_user)
    meal_order = {"breakfast": 0, "lunch": 1, "dinner": 2, "snack": 3}
    entries = (
        db.query(FoodDiaryEntry)
        .filter(
            FoodDiaryEntry.user_id == current_user.id,
            FoodDiaryEntry.entry_date == entry_date,
        )
        .all()
    )
    entries.sort(key=lambda e: meal_order.get(e.meal_type, 99))
    return entries


@router.get("/summary/{entry_date}")
def get_daily_summary(
    entry_date: date,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return consumed totals, personalized daily targets, percentage progress, and active health goal."""
    _validate_read_date(entry_date, current_user)

    entries = (
        db.query(FoodDiaryEntry)
        .filter(
            FoodDiaryEntry.user_id == current_user.id,
            FoodDiaryEntry.entry_date == entry_date,
        )
        .all()
    )

    consumed: Dict[str, float] = {field: 0.0 for field in NUTRIENT_FIELDS}
    for e in entries:
        for field in NUTRIENT_FIELDS:
            consumed[field] += float(getattr(e, field) or 0.0)
    consumed = {k: round(v, 2) for k, v in consumed.items()}

    profile = db.query(HealthProfile).filter(HealthProfile.user_id == current_user.id).first()
    target_info = _compute_daily_targets(profile)
    targets = target_info["targets"]

    progress_pct = {
        field: round((consumed[field] / targets[field]) * 100.0, 1) if targets[field] > 0 else 0.0
        for field in NUTRIENT_FIELDS
    }

    return {
        "date": entry_date.isoformat(),
        "entry_count": len(entries),
        "consumed": consumed,
        "targets": targets,
        "progress_pct": progress_pct,
        "active_health_goal": target_info["active_health_goal"],
    }


@router.get("/{entry_id}", response_model=FoodDiaryResponse)
def get_entry(entry_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get a single food diary entry by ID."""
    entry = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.id == entry_id, FoodDiaryEntry.user_id == current_user.id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Food diary entry not found")
    return entry


@router.post("/", response_model=FoodDiaryResponse, status_code=status.HTTP_201_CREATED)
def create_entry(data: FoodDiaryCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Create a new food diary entry (today only), scaling nutrients server-side when linked to food_items."""
    target_date = data.entry_date or date.today()
    _require_today(target_date, action="add")

    payload = data.model_dump(exclude={"entry_date", "food_item_id"})
    food_item = _lookup_food_item(db, food_item_id=data.food_item_id, food_source_id=data.food_source_id)
    if food_item:
        scaled = _scale_nutrients_from_food_item(food_item, data.quantity_g)
        payload.update(scaled)
        payload["food_source"] = food_item.source
        payload["food_source_id"] = food_item.source_id
        if not payload.get("serving_unit"):
            payload["serving_unit"] = food_item.serving_unit

    entry = FoodDiaryEntry(
        user_id=current_user.id,
        entry_date=target_date,
        **payload,
    )
    try:
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to record food diary entry: {str(exc)}")


@router.put("/{entry_id}", response_model=FoodDiaryResponse)
def update_entry(entry_id: int, data: FoodDiaryUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Update an existing food diary entry (today only), rescaling nutrients server-side when linked to food_items."""
    entry = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.id == entry_id, FoodDiaryEntry.user_id == current_user.id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Food diary entry not found")

    _require_today(entry.entry_date, action="edit")

    update_data = data.model_dump(exclude_unset=True, exclude={"food_item_id"})
    new_quantity = update_data.get("quantity_g", entry.quantity_g)
    source_id_to_check = update_data.get("food_source_id", entry.food_source_id)

    food_item = _lookup_food_item(db, food_item_id=data.food_item_id, food_source_id=source_id_to_check)
    if food_item and ("quantity_g" in update_data or data.food_item_id is not None or "food_source_id" in update_data):
        scaled = _scale_nutrients_from_food_item(food_item, new_quantity)
        update_data.update(scaled)
        update_data["food_source"] = food_item.source
        update_data["food_source_id"] = food_item.source_id

    for field, value in update_data.items():
        setattr(entry, field, value)

    try:
        db.commit()
        db.refresh(entry)
        return entry
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update food diary entry: {str(exc)}")


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete a food diary entry (today only)."""
    entry = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.id == entry_id, FoodDiaryEntry.user_id == current_user.id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Food diary entry not found")

    _require_today(entry.entry_date, action="delete")

    try:
        db.delete(entry)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete food diary entry: {str(exc)}")
