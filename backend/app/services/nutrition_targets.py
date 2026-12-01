"""Shared daily macro and micronutrient target calculations from HealthProfile."""

from typing import Any, Dict, Optional

from app.models.health_profile import HealthProfile

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def compute_daily_targets(profile: Optional[HealthProfile]) -> Dict[str, Any]:
    """Calculate personalized daily macro and all 10 micronutrient targets from HealthProfile."""
    age = profile.age if profile and profile.age else 30
    gender = profile.gender.lower().strip() if profile and profile.gender else "female"
    weight_kg = profile.weight_kg if profile and profile.weight_kg else 65.0
    height_cm = profile.height_cm if profile and profile.height_cm else 168.0
    activity = profile.activity_level.lower().strip() if profile and profile.activity_level else "moderate"
    goal_raw = profile.health_goals.strip() if profile and profile.health_goals else "General Wellness"
    preg_text = (profile.pregnancy_status or "").lower() if profile else ""
    is_pregnant = gender == "female" and ("pregnant" in preg_text and "not" not in preg_text)

    # Mifflin-St Jeor BMR
    s = 5.0 if gender in ("male", "m") else -161.0
    bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + s
    tdee = bmr * ACTIVITY_MULTIPLIERS.get(activity, 1.55)

    goal_lower = goal_raw.lower()
    if "loss" in goal_lower or "lose" in goal_lower or "cut" in goal_lower:
        calories_target = max(1200.0, tdee - 400.0)
    elif "gain" in goal_lower or "muscle" in goal_lower or "bulk" in goal_lower:
        calories_target = tdee + 300.0
    else:
        calories_target = tdee

    calories_target = float(int(round(calories_target / 10.0) * 10))
    protein_target = round((calories_target * 0.25) / 4.0, 1)
    carbs_target = round((calories_target * 0.45) / 4.0, 1)
    fat_target = round((calories_target * 0.30) / 9.0, 1)
    fiber_target = 38.0 if gender in ("male", "m") else 25.0

    # Gender/age/pregnancy-aware micronutrient RDAs across all 10 target nutrients
    is_male = gender in ("male", "m")
    iron_target = 27.0 if is_pregnant else (8.0 if (is_male or age > 50) else 18.0)
    calcium_target = 1200.0 if ((not is_male and age > 50) or (is_male and age > 70)) else 1000.0
    vit_a_target = 900.0 if is_male else (770.0 if is_pregnant else 700.0)
    vit_c_target = 90.0 if is_male else (85.0 if is_pregnant else 75.0)
    vit_d_target = 20.0 if age > 70 else 15.0
    vit_b12_target = 2.6 if is_pregnant else 2.4
    folate_target = 600.0 if is_pregnant else 400.0
    if is_pregnant:
        magnesium_target = 350.0
    elif is_male:
        magnesium_target = 400.0 if age <= 30 else 420.0
    else:
        magnesium_target = 310.0 if age <= 30 else 320.0
    zinc_target = 11.0 if (is_male or is_pregnant) else 8.0
    vit_b6_target = 1.9 if is_pregnant else (1.3 if age <= 50 else (1.7 if is_male else 1.5))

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
        "magnesium_mg": magnesium_target,
        "zinc_mg": zinc_target,
        "vitamin_b6_mg": vit_b6_target,
    }
    return {"targets": targets, "active_health_goal": goal_raw}
