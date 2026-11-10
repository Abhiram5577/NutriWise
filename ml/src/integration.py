"""
integration.py
==============
Day 20 - Milestone 1 -> Milestone 2 Integration Bridge
ML Nutritional Deficiency Detection Engine

Maps Milestone 1 application data (food diary, symptoms, health profile, lab results)
into the ML prediction service input format.

FIELD MAPPING DOCUMENTATION
----------------------------
Milestone 1 stores data in these models:
  - HealthProfile: age (int), gender (str: "male"/"female"), height_cm, weight_kg,
                   activity_level (str: "sedentary"...), dietary_preference (str: "omnivore"...)
  - FoodDiaryEntry: calories, protein_g, carbs_g, fat_g, fiber_g,
                    vitamin_a_mcg, vitamin_c_mg, calcium_mg, iron_mg
  - Symptom: symptom_name (str), severity (str: "mild"/"moderate"/"severe")
  - LabResult: test_name (str), result_value (float), unit (str)

ML model expects:
  - age (int), gender (int: 0/1), bmi (float), is_pregnant (int: 0/1), is_smoker (int: 0/1)
  - activity_level (int: 0-4), dietary_preference (int: 0-2)
  - dietary_* (9 float fields from food diary totals)
  - symptom_* (8 binary fields + symptom_count)

GAPS IDENTIFIED:
  - Food diary in M1 tracks: calories, protein, carbs, fat, fiber, vitamin_a, vitamin_c, calcium, iron
  - ML model needs additionally: vitamin_d, vitamin_b12, folate
  - These 3 dietary micronutrients are NOT in M1's FoodDiaryEntry model
  - Resolution: Set to 0.0 with a documented gap; flag in the response as "unavailable_inputs"
  - is_pregnant and is_smoker are not in M1 HealthProfile; default to 0 with gap noted
"""

from typing import Dict, Any, List, Optional


# ─── Mapping Constants ────────────────────────────────────────────────────────

GENDER_MAP = {
    "female": 0,
    "male": 1,
    "other": 1,              # Default to male encoding for model (no separate category)
    "prefer_not_to_say": 1,  # Default
}

ACTIVITY_LEVEL_MAP = {
    "sedentary": 0,
    "light": 1,
    "moderate": 2,
    "active": 3,
    "very_active": 4,
}

DIETARY_PREFERENCE_MAP = {
    "omnivore": 0,
    "vegetarian": 1,
    "vegan": 2,
    "pescatarian": 0,   # Closest to omnivore for model purposes
    "keto": 0,
    "paleo": 0,
    "gluten_free": 0,
    "dairy_free": 0,
    "other": 0,
}

import re
from datetime import date, datetime
from typing import Dict, Any, List, Optional, Tuple, Set


# ─── Mapping Constants ────────────────────────────────────────────────────────

GENDER_MAP = {
    "female": 0,
    "male": 1,
    "other": 1,              # Default to male encoding for model (no separate category)
    "prefer_not_to_say": 1,  # Default
}

ACTIVITY_LEVEL_MAP = {
    "sedentary": 0,
    "light": 1,
    "moderate": 2,
    "active": 3,
    "very_active": 4,
}

DIETARY_PREFERENCE_MAP = {
    "omnivore": 0,
    "vegetarian": 1,
    "vegan": 2,
    "pescatarian": 0,   # Closest to omnivore for model purposes
    "keto": 0,
    "paleo": 0,
    "gluten_free": 0,
    "dairy_free": 0,
    "other": 0,
}

# Maps Milestone 1 symptom_name strings and clinical aliases to ML feature names
SYMPTOM_NAME_MAP = {
    # Fatigue
    "fatigue": "symptom_fatigue",
    "tiredness": "symptom_fatigue",
    "exhaustion": "symptom_fatigue",
    "lethargy": "symptom_fatigue",
    "low energy": "symptom_fatigue",
    "feeling tired": "symptom_fatigue",

    # Hair loss
    "hair loss": "symptom_hair_loss",
    "hair_loss": "symptom_hair_loss",
    "hair thinning": "symptom_hair_loss",
    "thinning hair": "symptom_hair_loss",
    "alopecia": "symptom_hair_loss",
    "hair shedding": "symptom_hair_loss",
    "brittle hair": "symptom_hair_loss",

    # Skin conditions / issues
    "skin issues": "symptom_skin_issues",
    "skin_issues": "symptom_skin_issues",
    "skin conditions": "symptom_skin_issues",
    "skin_conditions": "symptom_skin_issues",
    "dry skin": "symptom_skin_issues",
    "eczema": "symptom_skin_issues",
    "rash": "symptom_skin_issues",
    "rashes": "symptom_skin_issues",
    "pale skin": "symptom_skin_issues",
    "slow healing": "symptom_skin_issues",

    # Muscle weakness
    "muscle weakness": "symptom_muscle_weakness",
    "muscle_weakness": "symptom_muscle_weakness",
    "muscle aches": "symptom_muscle_weakness",
    "muscle cramps": "symptom_muscle_weakness",
    "cramps": "symptom_muscle_weakness",
    "weakness": "symptom_muscle_weakness",

    # Mood-related / low mood
    "mood-related symptoms": "symptom_mood_low",
    "mood_related_symptoms": "symptom_mood_low",
    "mood related symptoms": "symptom_mood_low",
    "low mood": "symptom_mood_low",
    "mood_low": "symptom_mood_low",
    "depression": "symptom_mood_low",
    "mood changes": "symptom_mood_low",
    "anxiety": "symptom_mood_low",
    "brain fog": "symptom_mood_low",
    "irritability": "symptom_mood_low",

    # Bone & joint pain
    "bone pain": "symptom_bone_pain",
    "bone_pain": "symptom_bone_pain",
    "joint pain": "symptom_bone_pain",
    "joint_pain": "symptom_bone_pain",
    "aches": "symptom_bone_pain",

    # Tingling / Neuropathy
    "tingling": "symptom_tingling",
    "numbness": "symptom_tingling",
    "tingling/numbness": "symptom_tingling",
    "tingling numbness": "symptom_tingling",
    "pins and needles": "symptom_tingling",
    "paresthesia": "symptom_tingling",

    # Cold intolerance
    "cold intolerance": "symptom_cold_intolerance",
    "cold_intolerance": "symptom_cold_intolerance",
    "feeling cold": "symptom_cold_intolerance",
    "sensitivity to cold": "symptom_cold_intolerance",
    "cold hands/feet": "symptom_cold_intolerance",
    "cold hands feet": "symptom_cold_intolerance",
}


def normalize_symptom_name(name: str) -> str:
    """Normalize symptom string: lowercase, strip, convert hyphens/underscores/slashes to spaces."""
    cleaned = re.sub(r"[\-_/]+", " ", (name or "").lower().strip())
    return re.sub(r"\s+", " ", cleaned).strip()


def transform_health_profile(profile: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Transform Milestone 1 HealthProfile data into ML input features.
    """
    result = {}
    gaps = []

    # Age
    result["age"] = profile.get("age", 30)  # Default 30 if missing

    # Gender
    gender_str = (profile.get("gender") or "male").lower().strip()
    result["gender"] = GENDER_MAP.get(gender_str, 1)

    # BMI (computed)
    height_cm = profile.get("height_cm")
    weight_kg = profile.get("weight_kg")
    if height_cm and weight_kg and height_cm > 0:
        height_m = height_cm / 100.0
        result["bmi"] = round(weight_kg / (height_m ** 2), 1)
    else:
        result["bmi"] = 25.0  # Population average default
        gaps.append("bmi: computed from default (height/weight missing)")

    # Activity level
    activity_str = (profile.get("activity_level") or "sedentary").lower().strip()
    result["activity_level"] = ACTIVITY_LEVEL_MAP.get(activity_str, 0)

    # Dietary preference
    diet_str = (profile.get("dietary_preference") or "omnivore").lower().strip()
    result["dietary_preference"] = DIETARY_PREFERENCE_MAP.get(diet_str, 0)

    # Fields NOT in Milestone 1 HealthProfile
    result["is_pregnant"] = 0
    gaps.append("is_pregnant: not available in Milestone 1 HealthProfile; defaulted to 0")
    result["is_smoker"] = 0
    gaps.append("is_smoker: not available in Milestone 1 HealthProfile; defaulted to 0")

    return result, gaps


DIETARY_NUTRIENT_MAP = {
    "iron_mg": "dietary_iron_mg",
    "calcium_mg": "dietary_calcium_mg",
    "vitamin_d_mcg": "dietary_vitamin_d_mcg",
    "vitamin_b12_mcg": "dietary_vitamin_b12_mcg",
    "folate_mcg": "dietary_folate_mcg",
    "vitamin_c_mg": "dietary_vitamin_c_mg",
    "protein_g": "dietary_protein_g",
    "calories": "dietary_calories_kcal",
    "fiber_g": "dietary_fiber_g",
}


def transform_food_diary(
    entries: List[Dict[str, Any]],
    target_date: Optional[str] = None
) -> Tuple[Dict[str, Any], List[str], Set[str], Set[str], bool, Optional[str]]:
    """
    Aggregate single-day food diary entries into ML dietary features.

    Ensures daily predictions use entries from the correct date and NEVER
    combines multiple days into one day's intake. Distinguishes genuine zeros from unknown values.

    Returns:
      (result_dict, gaps_list, known_nutrients_set, unknown_nutrients_set, has_food_entries_bool, evaluated_date_str)
    """
    result = {
        "dietary_iron_mg": 0.0,
        "dietary_calcium_mg": 0.0,
        "dietary_vitamin_d_mcg": 0.0,
        "dietary_vitamin_b12_mcg": 0.0,
        "dietary_folate_mcg": 0.0,
        "dietary_vitamin_c_mg": 0.0,
        "dietary_protein_g": 0.0,
        "dietary_calories_kcal": 0.0,
        "dietary_fiber_g": 0.0,
    }
    gaps = []
    known_nutrients: Set[str] = set()
    unknown_nutrients: Set[str] = set(DIETARY_NUTRIENT_MAP.values())

    if not entries:
        gaps.append("food_diary: 0 entries provided for evaluation; all dietary intake marked unknown")
        return result, gaps, known_nutrients, unknown_nutrients, False, target_date

    def _iso_date(val: Any) -> Optional[str]:
        if val is None:
            return None
        if isinstance(val, (date, datetime)):
            return val.strftime("%Y-%m-%d")
        s = str(val).strip()
        if len(s) >= 10 and s[4] == '-' and s[7] == '-':
            return s[:10]
        return s

    target_iso = _iso_date(target_date)

    # 1. Daily Aggregation & Multi-day Isolation
    filtered_entries = list(entries)
    evaluated_date = target_iso

    # Check distinct entry dates
    entry_dates = sorted(list({_iso_date(e.get("entry_date")) for e in entries if e.get("entry_date")}))
    if target_iso:
        filtered_entries = [e for e in entries if not e.get("entry_date") or _iso_date(e.get("entry_date")) == target_iso]
        evaluated_date = target_iso
    elif len(entry_dates) > 1:
        # Never combine multiple days into one! Isolate to latest active date.
        latest_date = entry_dates[-1]
        filtered_entries = [e for e in entries if _iso_date(e.get("entry_date")) == latest_date]
        evaluated_date = latest_date
        gaps.append(
            f"Multi-day entries detected ({', '.join(entry_dates)}). "
            f"Isolated evaluation to single date ({latest_date}) to prevent multi-day over-aggregation."
        )
    elif len(entry_dates) == 1:
        evaluated_date = entry_dates[0]

    if not filtered_entries:
        gaps.append(f"food_diary: 0 entries matched date {evaluated_date}; all dietary intake marked unknown")
        return result, gaps, known_nutrients, unknown_nutrients, False, evaluated_date

    # 2. Sum entries, strictly distinguishing genuine zeros vs untracked (None)
    for entry in filtered_entries:
        for raw_col, ml_col in DIETARY_NUTRIENT_MAP.items():
            val = entry.get(raw_col)
            # Also check direct ML key name if passed in demo/test
            if val is None:
                val = entry.get(ml_col)

            if val is not None:
                known_nutrients.add(ml_col)
                result[ml_col] += float(val)

    # Any nutrient not found in any entry is unknown
    unknown_nutrients = set(DIETARY_NUTRIENT_MAP.values()) - known_nutrients
    for unk in unknown_nutrients:
        result[unk] = None

    # Record data gaps for unknown nutrients
    for unk in sorted(unknown_nutrients):
        gaps.append(f"{unk}: not recorded in food diary entries for this date")

    return result, gaps, known_nutrients, unknown_nutrients, True, evaluated_date


def transform_symptoms(symptoms: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Transform Milestone 1 Symptom records into ML binary symptom features.
    Handles clinical aliases, whitespace, and punctuation variations.
    """
    ml_symptoms = {
        "symptom_fatigue": 0,
        "symptom_hair_loss": 0,
        "symptom_skin_issues": 0,
        "symptom_muscle_weakness": 0,
        "symptom_mood_low": 0,
        "symptom_bone_pain": 0,
        "symptom_tingling": 0,
        "symptom_cold_intolerance": 0,
    }
    unmapped = []

    for s in symptoms:
        raw_name = s.get("symptom_name") or ""
        exact_clean = raw_name.lower().strip()
        normalized = normalize_symptom_name(raw_name)

        ml_key = (
            SYMPTOM_NAME_MAP.get(exact_clean)
            or SYMPTOM_NAME_MAP.get(normalized)
            or SYMPTOM_NAME_MAP.get(normalized.replace(" ", "_"))
        )

        if ml_key:
            ml_symptoms[ml_key] = 1
        else:
            if exact_clean:
                unmapped.append(raw_name.strip())

    ml_symptoms["symptom_count"] = sum(v for k, v in ml_symptoms.items() if k != "symptom_count")

    gaps = []
    if unmapped:
        gaps.append(f"Unmapped symptoms (not in ML model): {', '.join(unmapped)}")

    return ml_symptoms, gaps


def build_prediction_request(
    health_profile: Dict[str, Any],
    food_diary_entries: List[Dict[str, Any]],
    symptoms: List[Dict[str, Any]],
    requested_targets: Optional[List[str]] = None,
    target_date: Optional[str] = None,
    allow_zero_baseline: bool = False,
) -> Tuple[Dict[str, Any], List[str], Dict[str, Any]]:
    """
    Build a complete ML prediction request from Milestone 1 data.

    Returns:
      - request_payload: dict ready for ML predictor
      - data_gaps: list of documented gaps/defaults
      - field_mapping: dict documenting each field's source
    """
    profile_data, profile_gaps = transform_health_profile(health_profile)
    (
        dietary_data,
        dietary_gaps,
        known_nutrients,
        unknown_nutrients,
        has_food_entries,
        evaluated_date,
    ) = transform_food_diary(food_diary_entries, target_date=target_date)
    symptom_data, symptom_gaps = transform_symptoms(symptoms)

    # Merge all into one payload
    payload = {**profile_data, **dietary_data, **symptom_data}
    if requested_targets:
        payload["requested_targets"] = requested_targets

    # Attach metadata for missing nutrient tracking & isolation
    payload["_has_food_entries"] = has_food_entries
    payload["_known_nutrients"] = list(known_nutrients)
    payload["_unknown_nutrients"] = list(unknown_nutrients)
    payload["_allow_zero_baseline"] = allow_zero_baseline
    payload["_evaluated_date"] = evaluated_date

    all_gaps = profile_gaps + dietary_gaps + symptom_gaps

    # Field mapping documentation
    field_mapping = {
        "age": "HealthProfile.age",
        "gender": "HealthProfile.gender -> encoded (0=F, 1=M)",
        "bmi": "Computed from HealthProfile.height_cm / weight_kg",
        "is_pregnant": "NOT IN M1 (defaulted to 0)",
        "is_smoker": "NOT IN M1 (defaulted to 0)",
        "activity_level": "HealthProfile.activity_level -> encoded (0-4)",
        "dietary_preference": "HealthProfile.dietary_preference -> encoded (0-2)",
        "dietary_iron_mg": f"SUM(FoodDiaryEntry.iron_mg) for date {evaluated_date}",
        "dietary_calcium_mg": f"SUM(FoodDiaryEntry.calcium_mg) for date {evaluated_date}",
        "dietary_vitamin_d_mcg": f"FoodDiaryEntry.vitamin_d_mcg for date {evaluated_date}",
        "dietary_vitamin_b12_mcg": f"FoodDiaryEntry.vitamin_b12_mcg for date {evaluated_date}",
        "dietary_folate_mcg": f"FoodDiaryEntry.folate_mcg for date {evaluated_date}",
        "dietary_vitamin_c_mg": f"SUM(FoodDiaryEntry.vitamin_c_mg) for date {evaluated_date}",
        "dietary_protein_g": f"SUM(FoodDiaryEntry.protein_g) for date {evaluated_date}",
        "dietary_calories_kcal": f"SUM(FoodDiaryEntry.calories) for date {evaluated_date}",
        "dietary_fiber_g": f"SUM(FoodDiaryEntry.fiber_g) for date {evaluated_date}",
        "symptom_*": "Symptom.symptom_name mapped via normalized SYMPTOM_NAME_MAP",
        "symptom_count": "Derived: sum of all active symptom flags",
        "evaluated_date": str(evaluated_date),
    }

    return payload, all_gaps, field_mapping


if __name__ == "__main__":
    import json

    # Simulate Milestone 1 data
    profile = {
        "age": 28,
        "gender": "female",
        "height_cm": 165,
        "weight_kg": 58,
        "activity_level": "light",
        "dietary_preference": "vegan",
    }

    diary = [
        {"food_name": "Oatmeal", "calories": 300, "protein_g": 10, "carbs_g": 50,
         "fat_g": 5, "fiber_g": 8, "vitamin_c_mg": 0, "calcium_mg": 100, "iron_mg": 3},
        {"food_name": "Salad", "calories": 200, "protein_g": 5, "carbs_g": 20,
         "fat_g": 10, "fiber_g": 6, "vitamin_c_mg": 30, "calcium_mg": 80, "iron_mg": 2},
        {"food_name": "Lentil Soup", "calories": 350, "protein_g": 18, "carbs_g": 45,
         "fat_g": 3, "fiber_g": 12, "vitamin_c_mg": 10, "calcium_mg": 50, "iron_mg": 4},
    ]

    symptoms = [
        {"symptom_name": "fatigue", "severity": "moderate", "symptom_date": "2026-10-01"},
        {"symptom_name": "tingling", "severity": "mild", "symptom_date": "2026-10-01"},
        {"symptom_name": "headache", "severity": "mild", "symptom_date": "2026-10-01"},  # unmapped
    ]

    payload, gaps, mapping = build_prediction_request(profile, diary, symptoms)

    print("=== PREDICTION REQUEST PAYLOAD ===")
    print(json.dumps(payload, indent=2))
    print("\n=== DATA GAPS ===")
    for g in gaps:
        print(f"  - {g}")
    print("\n=== FIELD MAPPING ===")
    for k, v in mapping.items():
        print(f"  {k}: {v}")
