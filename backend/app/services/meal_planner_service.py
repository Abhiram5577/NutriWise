"""
Restriction-Aware 7-Day Personalized Meal Planner Service.

Integrates with HealthProfile, DeficiencyAssessment, and food_recommendation_service
to generate balanced, locally available 7-day meal plans prioritized by each user's
detected micronutrient deficiencies, dietary preferences, and allergies.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app.models.deficiency_assessment import DeficiencyAssessment
from app.models.food_diary import FoodDiaryEntry
from app.models.health_profile import HealthProfile
from app.models.meal_plan import MealPlan, MealPlanItem
from app.services.food_recommendation_service import (
    build_deficiency_food_recommendations,
    normalize_dietary_preference,
    parse_allergens,
)
from app.services.nutrition_targets import compute_daily_targets

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEAL_SLOTS = ["Breakfast", "Lunch", "Dinner", "Snack"]

# Balanced, locally available Indian & everyday whole-food meal catalog.
# At least 4 strictly-vegan options per slot ensure zero consecutive-day repeats even for vegans.
MEAL_CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "Breakfast": [
        {
            "meal_name": "Ragi & Sesame Energy Porridge with Fortified Soy Milk",
            "description": "Warm finger-millet porridge cooked in fortified soy milk, topped with roasted sesame seeds and banana.",
            "ingredients": ["ragi flour", "fortified soy milk", "sesame seeds (til)", "banana", "cardamom"],
            "target_nutrients": ["calcium", "iron", "vitamin_d", "vitamin_b12", "magnesium", "vitamin_b6"],
            "calories": 390.0,
            "protein_g": 14.0,
            "carbs_g": 58.0,
            "fat_g": 11.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["soy", "sesame"],
        },
        {
            "meal_name": "Moong Dal Chilla with Moringa & Tomato Chutney",
            "description": "Savory split green-gram crepes folded with chopped moringa leaves, served with fresh tomato-amla chutney.",
            "ingredients": ["yellow moong dal", "moringa leaves", "tomato", "amla", "ginger", "cumin"],
            "target_nutrients": ["folate", "iron", "vitamin_c", "vitamin_a", "magnesium", "vitamin_b6"],
            "calories": 360.0,
            "protein_g": 18.0,
            "carbs_g": 50.0,
            "fat_g": 8.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Fortified Oats Bowl with Pumpkin Seeds & Guava",
            "description": "Rolled oats simmered with fortified oat milk, topped with pumpkin seeds, chia, and fresh vitamin-C-rich guava.",
            "ingredients": ["rolled oats", "fortified oat milk", "pumpkin seeds", "guava", "cinnamon"],
            "target_nutrients": ["iron", "zinc", "magnesium", "vitamin_c", "vitamin_d", "vitamin_b6"],
            "calories": 400.0,
            "protein_g": 15.0,
            "carbs_g": 56.0,
            "fat_g": 13.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Poha with Green Peas, Curry Leaves & Lemon",
            "description": "Flattened rice sauteed with green peas, carrots, turmeric, curry leaves, and fresh lemon juice for iron uptake.",
            "ingredients": ["thick poha", "green peas", "carrots", "curry leaves", "lemon juice", "mustard seeds"],
            "target_nutrients": ["iron", "vitamin_c", "vitamin_a", "folate", "vitamin_b6"],
            "calories": 350.0,
            "protein_g": 9.0,
            "carbs_g": 62.0,
            "fat_g": 7.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Curd & Berry Chia Bowl with Roasted Almonds",
            "description": "Probiotic plain dahi layered with soaked chia seeds, seasonal berries, and toasted almonds.",
            "ingredients": ["plain curd (dahi)", "chia seeds", "almonds", "berries", "honey"],
            "target_nutrients": ["calcium", "vitamin_b12", "magnesium", "vitamin_c"],
            "calories": 380.0,
            "protein_g": 16.0,
            "carbs_g": 42.0,
            "fat_g": 16.0,
            "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free"],
            "allergens": ["dairy", "tree_nuts"],
        },
        {
            "meal_name": "Spinach & Herb Masala Omelette with Whole-Grain Toast",
            "description": "Two whole eggs whisked with baby spinach, red bell pepper, and turmeric alongside whole-wheat toast.",
            "ingredients": ["whole eggs", "spinach (palak)", "red bell pepper", "whole-wheat bread", "olive oil"],
            "target_nutrients": ["vitamin_b12", "vitamin_d", "vitamin_a", "folate", "iron", "vitamin_c"],
            "calories": 410.0,
            "protein_g": 22.0,
            "carbs_g": 34.0,
            "fat_g": 20.0,
            "dietary_tags": ["eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "nut_free"],
            "allergens": ["egg", "gluten"],
        },
    ],
    "Lunch": [
        {
            "meal_name": "Palak Rajma Masala with Brown Rice & Lemon Salad",
            "description": "Slow-cooked red kidney beans and spinach curry served with brown rice and lemon-dressed cucumber-pepper salad.",
            "ingredients": ["rajma (red kidney beans)", "spinach (palak)", "brown rice", "red bell pepper", "lemon juice"],
            "target_nutrients": ["iron", "folate", "vitamin_c", "magnesium", "zinc", "vitamin_a"],
            "calories": 540.0,
            "protein_g": 22.0,
            "carbs_g": 86.0,
            "fat_g": 10.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Chole & Moringa Bowl with Millet Roti",
            "description": "Spiced chickpea curry paired with moringa-infused bajra/jowar roti and raw carrot-coriander slaw.",
            "ingredients": ["chole (chickpeas)", "moringa leaves", "millet flour", "carrots", "amchur", "cumin"],
            "target_nutrients": ["folate", "zinc", "vitamin_b6", "iron", "calcium", "vitamin_a"],
            "calories": 550.0,
            "protein_g": 21.0,
            "carbs_g": 84.0,
            "fat_g": 12.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Masoor Dal Tadka with Nutritional Yeast & Steamed Greens",
            "description": "Red lentil dal finished with fortified nutritional yeast for B12, garlic-spinach sabzi, and steamed rice.",
            "ingredients": ["masoor dal", "fortified nutritional yeast", "spinach (palak)", "rice", "garlic", "turmeric"],
            "target_nutrients": ["vitamin_b12", "folate", "iron", "magnesium", "zinc"],
            "calories": 510.0,
            "protein_g": 23.0,
            "carbs_g": 80.0,
            "fat_g": 9.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Calcium-Set Tofu & Sesame Stir-Fry with Quinoa",
            "description": "Crispy calcium-set tofu tossed with broccoli, red bell pepper, UV mushrooms, and toasted sesame over quinoa.",
            "ingredients": ["calcium-set tofu", "broccoli", "red bell pepper", "UV-exposed mushrooms", "sesame seeds", "quinoa"],
            "target_nutrients": ["calcium", "vitamin_d", "vitamin_c", "iron", "magnesium"],
            "calories": 530.0,
            "protein_g": 26.0,
            "carbs_g": 54.0,
            "fat_g": 22.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["soy", "sesame"],
        },
        {
            "meal_name": "Palak Paneer with Whole-Wheat Roti & Dahi",
            "description": "Homemade paneer simmered in iron-rich spinach puree, served with two rotis and probiotic curd.",
            "ingredients": ["paneer", "spinach (palak)", "whole-wheat flour", "curd (dahi)", "ginger", "garlic"],
            "target_nutrients": ["calcium", "vitamin_b12", "iron", "zinc", "folate"],
            "calories": 560.0,
            "protein_g": 26.0,
            "carbs_g": 56.0,
            "fat_g": 24.0,
            "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "nut_free"],
            "allergens": ["dairy", "gluten"],
        },
        {
            "meal_name": "Grilled Rohu Fish Curry with Brown Rice & Carrot Salad",
            "description": "Light mustard-turmeric rohu fish curry served with brown rice and grated carrot-lemon salad.",
            "ingredients": ["rohu fish", "brown rice", "carrots", "mustard oil", "turmeric", "lemon"],
            "target_nutrients": ["vitamin_d", "vitamin_b12", "vitamin_b6", "vitamin_a", "zinc"],
            "calories": 540.0,
            "protein_g": 34.0,
            "carbs_g": 58.0,
            "fat_g": 17.0,
            "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["fish"],
        },
    ],
    "Dinner": [
        {
            "meal_name": "Baked Sweet Potato & Black Chickpea Bowl with Tahini",
            "description": "Roasted sweet potato stuffed with spiced chickpeas, wilted greens, and calcium-rich sesame tahini drizzle.",
            "ingredients": ["sweet potato", "chole (chickpeas)", "spinach", "sesame tahini", "lemon juice"],
            "target_nutrients": ["vitamin_a", "calcium", "folate", "iron", "vitamin_b6", "vitamin_c"],
            "calories": 520.0,
            "protein_g": 19.0,
            "carbs_g": 78.0,
            "fat_g": 14.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["sesame"],
        },
        {
            "meal_name": "Moringa & Yellow Lentil Khichdi with Roasted Mushrooms",
            "description": "Comforting moong-rice khichdi enriched with drumstick leaves, carrots, and UV-exposed mushrooms.",
            "ingredients": ["yellow moong dal", "rice", "moringa leaves", "carrots", "UV-exposed mushrooms", "cumin"],
            "target_nutrients": ["vitamin_d", "folate", "iron", "vitamin_a", "calcium", "magnesium"],
            "calories": 490.0,
            "protein_g": 19.0,
            "carbs_g": 76.0,
            "fat_g": 10.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Ragi Dosa with Sambar & Nutritional Yeast Chutney",
            "description": "Crisp fermented finger-millet crepes served with drumstick sambar and B12-fortified roasted-gram chutney.",
            "ingredients": ["ragi flour", "toor dal", "drumstick", "fortified nutritional yeast", "roasted chana dal"],
            "target_nutrients": ["calcium", "vitamin_b12", "iron", "folate", "magnesium"],
            "calories": 500.0,
            "protein_g": 18.0,
            "carbs_g": 79.0,
            "fat_g": 11.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Sprouted Moong & Bell Pepper Pulao with Pumpkin Seeds",
            "description": "Aromatic basmati rice tossed with sprouted moong, red bell peppers, carrots, and toasted pumpkin seeds.",
            "ingredients": ["sprouted moong", "red bell pepper", "carrots", "pumpkin seeds", "basmati rice"],
            "target_nutrients": ["zinc", "vitamin_c", "vitamin_a", "magnesium", "iron", "folate"],
            "calories": 510.0,
            "protein_g": 20.0,
            "carbs_g": 75.0,
            "fat_g": 13.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Paneer & Bell Pepper Tikka Bowl with Mint Dahi",
            "description": "Char-grilled paneer, red bell peppers, and onions over millet rice with cooling mint yogurt.",
            "ingredients": ["paneer", "red bell pepper", "curd (dahi)", "millet", "mint", "coriander"],
            "target_nutrients": ["calcium", "vitamin_b12", "vitamin_c", "zinc"],
            "calories": 550.0,
            "protein_g": 27.0,
            "carbs_g": 48.0,
            "fat_g": 26.0,
            "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
            "allergens": ["dairy"],
        },
        {
            "meal_name": "Herb-Baked Sardines with Roasted Sweet Potato & Kale",
            "description": "Omega-3 and Vitamin D rich sardines baked with garlic and herbs alongside sweet potato and sauteed greens.",
            "ingredients": ["sardines", "sweet potato", "kale / spinach", "olive oil", "garlic", "lemon"],
            "target_nutrients": ["vitamin_d", "vitamin_b12", "calcium", "vitamin_a", "iron"],
            "calories": 530.0,
            "protein_g": 36.0,
            "carbs_g": 42.0,
            "fat_g": 22.0,
            "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["fish"],
        },
    ],
    "Snack": [
        {
            "meal_name": "Fresh Guava & Roasted Pumpkin Seeds",
            "description": "Sliced vitamin-C-dense guava paired with a handful of roasted pumpkin seeds.",
            "ingredients": ["guava (amrood)", "pumpkin seeds", "black salt"],
            "target_nutrients": ["vitamin_c", "zinc", "magnesium", "iron"],
            "calories": 220.0,
            "protein_g": 9.0,
            "carbs_g": 20.0,
            "fat_g": 12.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Fortified Soy Milk & Banana Smoothie with Nutritional Yeast",
            "description": "Creamy plant smoothie delivering B12, Vitamin D, calcium, and potassium.",
            "ingredients": ["fortified soy milk", "banana", "fortified nutritional yeast", "cinnamon"],
            "target_nutrients": ["vitamin_b12", "vitamin_d", "calcium", "vitamin_b6"],
            "calories": 230.0,
            "protein_g": 11.0,
            "carbs_g": 34.0,
            "fat_g": 5.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["soy"],
        },
        {
            "meal_name": "Roasted Chana & Til (Sesame) Chikki Bite with Orange",
            "description": "Crunchy roasted Bengal gram and sesame bar paired with a fresh orange.",
            "ingredients": ["roasted chana", "sesame seeds (til)", "jaggery", "orange"],
            "target_nutrients": ["calcium", "iron", "vitamin_c", "folate"],
            "calories": 240.0,
            "protein_g": 8.0,
            "carbs_g": 36.0,
            "fat_g": 8.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": ["sesame"],
        },
        {
            "meal_name": "Amla-Carrot Vitality Shots with Sprouted Chickpea Chaat",
            "description": "Fresh amla-carrot juice alongside lemon-tossed sprouted chickpeas.",
            "ingredients": ["amla", "carrots", "sprouted chickpeas", "lemon juice"],
            "target_nutrients": ["vitamin_c", "vitamin_a", "folate", "zinc", "vitamin_b6"],
            "calories": 210.0,
            "protein_g": 9.0,
            "carbs_g": 34.0,
            "fat_g": 4.0,
            "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
            "allergens": [],
        },
        {
            "meal_name": "Spiced Chaas (Buttermilk) & Roasted Almonds",
            "description": "Cooling cumin-mint buttermilk paired with raw almonds.",
            "ingredients": ["curd (dahi)", "almonds", "roasted cumin", "mint"],
            "target_nutrients": ["calcium", "vitamin_b12", "magnesium"],
            "calories": 220.0,
            "protein_g": 9.0,
            "carbs_g": 12.0,
            "fat_g": 15.0,
            "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free"],
            "allergens": ["dairy", "tree_nuts"],
        },
    ],
}


def _estimate_calorie_target(profile: Optional[HealthProfile]) -> int:
    """Compute practical daily calorie target using shared NutritionTargets helper."""
    targets = compute_daily_targets(profile)["targets"]
    return max(1200, min(3200, int(round(targets["calories"]))))


def _meal_allowed(meal: Dict[str, Any], diet_tag: str, excluded_allergens: Set[str]) -> bool:
    tags = set(meal.get("dietary_tags", []))
    if diet_tag != "omnivore" and diet_tag not in tags:
        return False
    if set(meal.get("allergens", [])) & excluded_allergens:
        return False
    if "gluten" in excluded_allergens and "gluten_free" not in tags:
        return False
    if "dairy" in excluded_allergens and "dairy_free" not in tags:
        return False
    if ("peanuts" in excluded_allergens or "tree_nuts" in excluded_allergens) and "nut_free" not in tags:
        return False
    text = f"{meal['meal_name']} {' '.join(meal.get('ingredients', []))}".lower()
    for alg in excluded_allergens:
        if alg in text:
            return False
    return True


def _score_meal(meal: Dict[str, Any], nutrient_weights: Dict[str, float]) -> float:
    return sum(nutrient_weights.get(n, 0.1) for n in meal.get("target_nutrients", []))


def compute_adherence(items: List[MealPlanItem]) -> Dict[str, Any]:
    total = len(items)
    completed = sum(1 for it in items if it.is_completed)
    pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
    return {
        "completed_meals": completed,
        "total_meals": total,
        "adherence_pct": pct,
    }


DAILY_MICRONUTRIENT_REF: Dict[str, tuple] = {
    "vitamin_a": ("vitamin_a_mcg", 750.0),
    "vitamin_c": ("vitamin_c_mg", 80.0),
    "vitamin_d": ("vitamin_d_mcg", 15.0),
    "vitamin_b12": ("vitamin_b12_mcg", 2.4),
    "folate": ("folate_mcg", 400.0),
    "calcium": ("calcium_mg", 1000.0),
    "iron": ("iron_mg", 18.0),
    "magnesium": ("magnesium_mg", 350.0),
    "zinc": ("zinc_mg", 9.5),
    "vitamin_b6": ("vitamin_b6_mg", 1.4),
}


def _estimate_meal_nutrients(item: MealPlanItem) -> Dict[str, float]:
    """
    Estimate all 10 micronutrients plus dietary fiber for a MealPlanItem based
    on its target_nutrients, calorie scale, and ingredients.
    """
    cal_ratio = min(1.5, max(0.25, float(item.calories or 350.0) / 500.0))
    targets = [t.lower() for t in (item.target_nutrients or [])]
    ing_text = " ".join(str(x).lower() for x in (item.ingredients or []))
    tags_text = " ".join(str(x).lower() for x in (item.dietary_tags or []))

    has_b12_source = any(
        kw in ing_text or kw in tags_text
        for kw in ("fortified", "milk", "curd", "yogurt", "paneer", "egg", "fish", "salmon", "sardine", "chicken", "meat")
    )
    has_vitd_source = any(
        kw in ing_text
        for kw in ("fortified", "salmon", "sardine", "mackerel", "egg", "mushroom")
    )

    micros: Dict[str, float] = {
        "fiber_g": round(max(1.5, float(item.carbs_g or 30.0) * 0.16), 1),
    }
    for nut_key, (col_name, daily_ref) in DAILY_MICRONUTRIENT_REF.items():
        if nut_key in targets:
            idx = targets.index(nut_key)
            share = 0.35 if idx < 2 else 0.24
        elif nut_key == "vitamin_b12":
            share = 0.08 if has_b12_source else 0.0
        elif nut_key == "vitamin_d":
            share = 0.08 if has_vitd_source else 0.0
        else:
            share = 0.10
        micros[col_name] = round(daily_ref * share * cal_ratio, 2)

    return micros


def _get_today_logged_meal_item_ids(db: Session, user_id: int) -> Set[int]:
    """Return MealPlanItem IDs already logged to today's FoodDiaryEntry."""
    today = date.today()
    rows = (
        db.query(FoodDiaryEntry.food_source_id)
        .filter(
            FoodDiaryEntry.user_id == user_id,
            FoodDiaryEntry.entry_date == today,
            FoodDiaryEntry.food_source == "meal_plan",
            FoodDiaryEntry.food_source_id.isnot(None),
        )
        .all()
    )
    logged: Set[int] = set()
    for (src_id,) in rows:
        try:
            logged.add(int(src_id))
        except (TypeError, ValueError):
            continue
    return logged


def serialize_meal_plan(
    plan: MealPlan,
    logged_item_ids: Optional[Set[int]] = None,
) -> Dict[str, Any]:
    """Serialize a MealPlan and its 28 items grouped by day (1-7)."""
    logged_set = logged_item_ids or set()
    days_map: Dict[int, Dict[str, Any]] = {}
    for item in plan.items:
        d = days_map.setdefault(
            item.day_number,
            {
                "day_number": item.day_number,
                "day_label": item.day_label,
                "total_calories": 0.0,
                "meals": [],
            },
        )
        d["total_calories"] = round(d["total_calories"] + float(item.calories or 0.0), 1)
        d["meals"].append({
            "id": item.id,
            "meal_slot": item.meal_slot,
            "meal_name": item.meal_name,
            "description": item.description,
            "ingredients": item.ingredients,
            "target_nutrients": item.target_nutrients,
            "calories": item.calories,
            "protein_g": item.protein_g,
            "carbs_g": item.carbs_g,
            "fat_g": item.fat_g,
            "dietary_tags": item.dietary_tags,
            "is_completed": item.is_completed,
            "is_logged_today": item.id in logged_set,
            "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        })

    days = [days_map[k] for k in sorted(days_map.keys())]
    cal_target = plan.daily_calorie_target or 2000
    return {
        "has_plan": True,
        "plan_id": plan.id,
        "created_at": plan.created_at.isoformat(),
        "start_date": str(plan.start_date),
        "daily_calorie_target": cal_target,
        "macro_targets": {
            "protein_g": round((cal_target * 0.25) / 4.0, 1),
            "carbs_g": round((cal_target * 0.45) / 4.0, 1),
            "fat_g": round((cal_target * 0.30) / 9.0, 1),
        },
        "target_deficiencies": plan.target_deficiencies,
        "applied_filters": plan.applied_filters,
        "adherence": compute_adherence(plan.items),
        "days": days,
    }


def generate_and_save_meal_plan(db: Session, user_id: int) -> Dict[str, Any]:
    """Generate a personalized 7-day meal plan in PostgreSQL and return serialized output."""
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == user_id).first()
    latest_assessment = (
        db.query(DeficiencyAssessment)
        .filter(DeficiencyAssessment.user_id == user_id)
        .order_by(DeficiencyAssessment.created_at.desc(), DeficiencyAssessment.id.desc())
        .first()
    )

    raw_pref = profile.dietary_preference if profile else "omnivore"
    raw_allergies = profile.allergies if profile else None
    diet_tag = normalize_dietary_preference(raw_pref)
    excluded_allergens = parse_allergens(raw_allergies, raw_pref)
    calorie_target = _estimate_calorie_target(profile)

    # Determine prioritized target deficiencies from latest DeficiencyAssessment
    nutrient_weights: Dict[str, float] = {}
    target_deficiencies: List[str] = []
    if latest_assessment and latest_assessment.predictions:
        rec_summary = build_deficiency_food_recommendations(
            predictions=latest_assessment.predictions,
            dietary_preference=raw_pref,
            allergies=raw_allergies,
        )
        for rec in rec_summary.get("deficiency_recommendations", []):
            nut = rec["nutrient"]
            target_deficiencies.append(nut)
            base_w = 3.0 if rec["risk_level"] == "High" else 1.5
            nutrient_weights[nut] = base_w + float(rec.get("updated_risk") or 0.0)
    else:
        target_deficiencies = ["iron", "vitamin_d", "vitamin_b12", "calcium", "folate"]
        nutrient_weights = {n: 1.5 for n in target_deficiencies}

    # Deactivate existing active plans for this user
    db.query(MealPlan).filter(MealPlan.user_id == user_id, MealPlan.is_active.is_(True)).update(
        {"is_active": False}, synchronize_session=False
    )

    today = date.today()
    plan = MealPlan(
        user_id=user_id,
        start_date=today,
        target_deficiencies=target_deficiencies,
        applied_filters={
            "dietary_preference": diet_tag,
            "raw_dietary_preference": raw_pref or "omnivore",
            "excluded_allergens": sorted(excluded_allergens),
        },
        daily_calorie_target=calorie_target,
        is_active=True,
    )
    db.add(plan)
    db.flush()

    # Select 7 days x 4 slots without consecutive-day repeats
    last_selected_by_slot: Dict[str, Optional[str]] = {slot: None for slot in MEAL_SLOTS}
    for day_idx in range(7):
        day_num = day_idx + 1
        day_date = today + timedelta(days=day_idx)
        day_label = f"Day {day_num} ({DAY_NAMES[day_date.weekday()]})"

        # Pre-filter and score candidates per slot
        slot_picks: List[Dict[str, Any]] = []
        for slot in MEAL_SLOTS:
            candidates = [
                m for m in MEAL_CATALOG[slot]
                if _meal_allowed(m, diet_tag, excluded_allergens)
            ]
            if not candidates:
                # Fallback to allergen-safe vegan items if extreme combination leaves none
                candidates = [
                    m for m in MEAL_CATALOG[slot]
                    if _meal_allowed(m, "vegan", excluded_allergens)
                ]
            if not candidates:
                candidates = [
                    m for m in MEAL_CATALOG[slot]
                    if _meal_allowed(m, "omnivore", excluded_allergens)
                ]

            ranked = sorted(candidates, key=lambda m: _score_meal(m, nutrient_weights), reverse=True)
            prev_name = last_selected_by_slot[slot]
            non_repeat = [m for m in ranked if m["meal_name"] != prev_name]
            pool = non_repeat if non_repeat else ranked
            chosen = pool[day_idx % min(len(pool), 3)]
            last_selected_by_slot[slot] = chosen["meal_name"]
            slot_picks.append({"slot": slot, **chosen})

        raw_day_cal = sum(p["calories"] for p in slot_picks)
        scale = (calorie_target / raw_day_cal) if raw_day_cal > 0 else 1.0

        for pick in slot_picks:
            item = MealPlanItem(
                meal_plan_id=plan.id,
                day_number=day_num,
                day_label=day_label,
                meal_slot=pick["slot"],
                meal_name=pick["meal_name"],
                description=pick["description"],
                ingredients=pick["ingredients"],
                target_nutrients=pick["target_nutrients"],
                calories=round((pick["calories"] * scale) / 5.0) * 5.0,
                protein_g=round(pick["protein_g"] * scale, 1),
                carbs_g=round(pick["carbs_g"] * scale, 1),
                fat_g=round(pick["fat_g"] * scale, 1),
                dietary_tags=pick["dietary_tags"],
                is_completed=False,
            )
            db.add(item)

    db.commit()
    db.refresh(plan)
    return serialize_meal_plan(plan, _get_today_logged_meal_item_ids(db, user_id))


def get_current_meal_plan_for_user(db: Session, user_id: int) -> Dict[str, Any]:
    """Return active 7-day meal plan or has_plan: false."""
    plan = (
        db.query(MealPlan)
        .filter(MealPlan.user_id == user_id, MealPlan.is_active.is_(True))
        .order_by(MealPlan.created_at.desc(), MealPlan.id.desc())
        .first()
    )
    if not plan:
        return {
            "has_plan": False,
            "message": "No active 7-day meal plan yet. Generate one to get started.",
            "adherence": {"completed_meals": 0, "total_meals": 0, "adherence_pct": 0.0},
            "days": [],
        }
    return serialize_meal_plan(plan, _get_today_logged_meal_item_ids(db, user_id))


def toggle_meal_item_completion(db: Session, user_id: int, item_id: int) -> Optional[Dict[str, Any]]:
    """Toggle is_completed on a MealPlanItem owned by user_id and return updated stats."""
    item = (
        db.query(MealPlanItem)
        .join(MealPlan, MealPlanItem.meal_plan_id == MealPlan.id)
        .filter(MealPlanItem.id == item_id, MealPlan.user_id == user_id)
        .first()
    )
    if not item:
        return None

    item.is_completed = not item.is_completed
    item.completed_at = datetime.now(timezone.utc) if item.is_completed else None
    db.commit()
    db.refresh(item)

    plan = db.query(MealPlan).filter(MealPlan.id == item.meal_plan_id).first()
    adherence = compute_adherence(plan.items) if plan else {"completed_meals": 0, "total_meals": 0, "adherence_pct": 0.0}

    return {
        "item_id": item.id,
        "is_completed": item.is_completed,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "adherence": adherence,
    }


def replace_meal_item(db: Session, user_id: int, item_id: int) -> Optional[Dict[str, Any]]:
    """
    Replace a MealPlanItem in the user's active MealPlan with a restriction-safe
    alternative from the same meal_slot, prioritizing target_deficiencies and
    avoiding adjacent-day duplicates.
    """
    item = (
        db.query(MealPlanItem)
        .join(MealPlan, MealPlanItem.meal_plan_id == MealPlan.id)
        .filter(
            MealPlanItem.id == item_id,
            MealPlan.user_id == user_id,
            MealPlan.is_active.is_(True),
        )
        .first()
    )
    if not item:
        return None

    plan = db.query(MealPlan).filter(MealPlan.id == item.meal_plan_id).first()
    if not plan:
        return None

    profile = db.query(HealthProfile).filter(HealthProfile.user_id == user_id).first()
    raw_pref = profile.dietary_preference if profile else "omnivore"
    raw_allergies = profile.allergies if profile else None
    diet_tag = normalize_dietary_preference(raw_pref)
    excluded_allergens = parse_allergens(raw_allergies, raw_pref)

    # Adjacent days' meal names in the same slot
    adjacent_names = {
        other.meal_name
        for other in plan.items
        if other.meal_slot == item.meal_slot and other.day_number in (item.day_number - 1, item.day_number + 1)
    }

    slot_catalog = MEAL_CATALOG.get(item.meal_slot, [])
    compliant = [
        m for m in slot_catalog
        if _meal_allowed(m, diet_tag, excluded_allergens) and m["meal_name"] != item.meal_name
    ]
    if not compliant:
        compliant = [
            m for m in slot_catalog
            if _meal_allowed(m, "vegan", excluded_allergens) and m["meal_name"] != item.meal_name
        ]
    if not compliant:
        return None

    target_weights = {n: 2.0 for n in (plan.target_deficiencies or [])}
    non_adjacent = [m for m in compliant if m["meal_name"] not in adjacent_names]
    pool = non_adjacent if non_adjacent else compliant
    pool.sort(key=lambda m: _score_meal(m, target_weights), reverse=True)
    chosen = pool[0]

    # Scale macros proportionally to plan's daily_calorie_target (~2000 baseline)
    scale = (plan.daily_calorie_target / 1950.0) if plan.daily_calorie_target else 1.0

    item.meal_name = chosen["meal_name"]
    item.description = chosen["description"]
    item.ingredients = chosen["ingredients"]
    item.target_nutrients = chosen["target_nutrients"]
    item.calories = round((chosen["calories"] * scale) / 5.0) * 5.0
    item.protein_g = round(chosen["protein_g"] * scale, 1)
    item.carbs_g = round(chosen["carbs_g"] * scale, 1)
    item.fat_g = round(chosen["fat_g"] * scale, 1)
    item.dietary_tags = chosen["dietary_tags"]
    item.is_completed = False
    item.completed_at = None

    db.commit()
    db.refresh(item)
    db.refresh(plan)

    day_items = [it for it in plan.items if it.day_number == item.day_number]
    day_total_calories = round(sum(float(it.calories or 0.0) for it in day_items), 1)

    return {
        "item": {
            "id": item.id,
            "day_number": item.day_number,
            "day_label": item.day_label,
            "meal_slot": item.meal_slot,
            "meal_name": item.meal_name,
            "description": item.description,
            "ingredients": item.ingredients,
            "target_nutrients": item.target_nutrients,
            "calories": item.calories,
            "protein_g": item.protein_g,
            "carbs_g": item.carbs_g,
            "fat_g": item.fat_g,
            "dietary_tags": item.dietary_tags,
            "is_completed": item.is_completed,
            "is_logged_today": False,
            "completed_at": None,
        },
        "day_total_calories": day_total_calories,
        "adherence": compute_adherence(plan.items),
    }


def log_meal_item_to_diary(db: Session, user_id: int, item_id: int) -> Optional[Dict[str, Any]]:
    """
    Log a planned MealPlanItem into today's FoodDiaryEntry with full macros and all
    10 micronutrients, preventing duplicate logs for the same meal item on the same day.
    Also marks the meal item as completed in the active plan.
    """
    item = (
        db.query(MealPlanItem)
        .join(MealPlan, MealPlanItem.meal_plan_id == MealPlan.id)
        .filter(
            MealPlanItem.id == item_id,
            MealPlan.user_id == user_id,
            MealPlan.is_active.is_(True),
        )
        .first()
    )
    if not item:
        return None

    today = date.today()
    existing = (
        db.query(FoodDiaryEntry)
        .filter(
            FoodDiaryEntry.user_id == user_id,
            FoodDiaryEntry.entry_date == today,
            FoodDiaryEntry.food_source == "meal_plan",
            FoodDiaryEntry.food_source_id == str(item.id),
        )
        .first()
    )
    if existing:
        if not item.is_completed:
            item.is_completed = True
            item.completed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(item)
        plan = db.query(MealPlan).filter(MealPlan.id == item.meal_plan_id).first()
        return {
            "already_logged": True,
            "is_logged_today": True,
            "is_completed": item.is_completed,
            "entry_id": existing.id,
            "item_id": item.id,
            "meal_name": item.meal_name,
            "message": f"{item.meal_name} is already logged in today's Food Diary.",
            "adherence": compute_adherence(plan.items if plan else []),
        }

    micros = _estimate_meal_nutrients(item)
    quantity_g = round(max(100.0, float(item.calories or 300.0) * 0.7), 0)
    entry = FoodDiaryEntry(
        user_id=user_id,
        food_name=item.meal_name,
        quantity_g=quantity_g,
        meal_type=(item.meal_slot or "lunch").lower(),
        food_source="meal_plan",
        food_source_id=str(item.id),
        serving_unit="1 planned serving",
        entry_date=today,
        calories=float(item.calories or 0.0),
        protein_g=float(item.protein_g or 0.0),
        carbs_g=float(item.carbs_g or 0.0),
        fat_g=float(item.fat_g or 0.0),
        **micros,
    )
    db.add(entry)

    if not item.is_completed:
        item.is_completed = True
        item.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(entry)
    db.refresh(item)
    plan = db.query(MealPlan).filter(MealPlan.id == item.meal_plan_id).first()

    return {
        "already_logged": False,
        "is_logged_today": True,
        "is_completed": item.is_completed,
        "entry_id": entry.id,
        "item_id": item.id,
        "meal_name": item.meal_name,
        "message": f"Logged {item.meal_name} to today's Food Diary.",
        "adherence": compute_adherence(plan.items if plan else []),
    }
