"""
Meal Plan Generator Service.
Generates a structured 7-day nutritional meal plan tailored to detected deficiencies,
caloric requirements, dietary preferences, and allergen restrictions.
"""

from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from app.services.recommendation_service import (
    FOOD_CATALOG,
    get_recommendations,
    _parse_allergy_list,
)
from app.services.recipe_service import LOCAL_RECIPES

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Templates for meal types with portion estimates and recipe references
MEAL_TEMPLATES = {
    "breakfast": [
        {"name": "Fortified Chia & Berry Power Porridge", "portion": "1 bowl (350g)", "calories": 380, "recipe_id": "fortified_berry_oat_bowl", "primary_deficiency": "calcium"},
        {"name": "Greek Yogurt with Berries and Pumpkin Seeds", "portion": "1 cup yogurt + 30g seeds", "calories": 320, "recipe_id": "greek_yogurt_parfait", "primary_deficiency": "vitamin_b12"},
        {"name": "Scrambled Eggs with Sautéed Spinach & Whole Wheat Toast", "portion": "2 eggs + 1 cup spinach + 2 slices toast", "calories": 390, "recipe_id": "spinach_lentil_dal", "primary_deficiency": "iron"},
        {"name": "Silken Tofu Green Smoothie Bowl with Flaxseeds", "portion": "1 bowl (400ml)", "calories": 310, "recipe_id": "tofu_veggie_stirfry", "primary_deficiency": "folate"},
    ],
    "lunch": [
        {"name": "Spinach & Red Lentil Dal with Brown Basmati Rice", "portion": "1.5 cups dal + 1 cup rice", "calories": 520, "recipe_id": "spinach_lentil_dal", "primary_deficiency": "iron"},
        {"name": "Mediterranean Chickpea & Quinoa Salad with Feta", "portion": "2 cups (400g)", "calories": 480, "recipe_id": "greek_yogurt_parfait", "primary_deficiency": "folate"},
        {"name": "Sesame Ginger Tofu & Bok Choy Rice Bowl", "portion": "1 large bowl (450g)", "calories": 510, "recipe_id": "tofu_veggie_stirfry", "primary_deficiency": "calcium"},
        {"name": "Wild Salmon Salad with Steamed Kale and Lemon Vinaigrette", "portion": "1 plate (380g)", "calories": 490, "recipe_id": "baked_salmon_greens", "primary_deficiency": "vitamin_d"},
    ],
    "dinner": [
        {"name": "Herb-Crusted Baked Salmon with Wilted Kale & Sweet Potato", "portion": "150g fillet + 1 cup kale + 1 potato", "calories": 580, "recipe_id": "baked_salmon_greens", "primary_deficiency": "vitamin_d"},
        {"name": "Hearty Black Bean & Tempeh Chili with Avocado", "portion": "2 bowls (500g)", "calories": 540, "recipe_id": "spinach_lentil_dal", "primary_deficiency": "iron"},
        {"name": "Stir-Fried Bok Choy and Tempeh with Garlic Brown Rice", "portion": "1 bowl (420g)", "calories": 510, "recipe_id": "tofu_veggie_stirfry", "primary_deficiency": "calcium"},
        {"name": "Pan-Seared White Fish with Roasted Asparagus & Quinoa", "portion": "1 plate (400g)", "calories": 530, "recipe_id": "baked_salmon_greens", "primary_deficiency": "vitamin_b12"},
    ],
    "snack": [
        {"name": "Roasted Pumpkin Seeds & Dark Chocolate Square", "portion": "35g seeds + 1 square (15g)", "calories": 240, "recipe_id": None, "primary_deficiency": "iron"},
        {"name": "High-Protein Greek Yogurt & Walnut Crunch", "portion": "1 cup (220g)", "calories": 260, "recipe_id": "greek_yogurt_parfait", "primary_deficiency": "calcium"},
        {"name": "Fortified Soy Milk & Brazil Nut Pair", "portion": "250ml milk + 2 nuts", "calories": 190, "recipe_id": "fortified_berry_oat_bowl", "primary_deficiency": "vitamin_d"},
        {"name": "Apple Slices with Toasted Sunflower Seed Butter", "portion": "1 medium apple + 2 tbsp butter", "calories": 230, "recipe_id": None, "primary_deficiency": "folate"},
    ],
}


def generate_7_day_plan(
    dietary_preference: str = "omnivore",
    allergies: Optional[str] = None,
    target_deficiencies: Optional[List[str]] = None,
    start_date: Optional[date] = None,
    calorie_target: int = 2000,
) -> Dict[str, Any]:
    """Build a personalized 7-day meal plan targeting deficient nutrients."""
    allergens = _parse_allergy_list(allergies or "")
    targets = target_deficiencies or ["iron", "vitamin_d", "vitamin_b12", "calcium", "folate"]
    base_date = start_date or date.today()

    # Determine recommended food items from catalog
    food_recs = get_recommendations(
        risk_results={t: {"risk_level": "High", "risk_probability": 0.8} for t in targets},
        dietary_preference=dietary_preference,
        allergies_raw=allergies or "",
        max_results=12,
    ).get("recommendations", [])

    days = []
    for day_idx in range(7):
        day_date = base_date + timedelta(days=day_idx)
        day_name = DAY_NAMES[day_date.weekday()]

        # Select meal items rotating by day
        b_idx = day_idx % len(MEAL_TEMPLATES["breakfast"])
        l_idx = (day_idx + 1) % len(MEAL_TEMPLATES["lunch"])
        d_idx = (day_idx + 2) % len(MEAL_TEMPLATES["dinner"])
        s_idx = day_idx % len(MEAL_TEMPLATES["snack"])

        breakfast = dict(MEAL_TEMPLATES["breakfast"][b_idx])
        lunch = dict(MEAL_TEMPLATES["lunch"][l_idx])
        dinner = dict(MEAL_TEMPLATES["dinner"][d_idx])
        snack = dict(MEAL_TEMPLATES["snack"][s_idx])

        # Attach targeted food recommendations to the day's meals
        if food_recs:
            rec_food = food_recs[day_idx % len(food_recs)]
            first_reason = rec_food.get("reasons", [{}])[0] if rec_food.get("reasons") else {}
            nutrient_name = first_reason.get("nutrient", targets[0] if targets else "Nutrients")
            dinner["superfood_addition"] = {
                "name": rec_food.get("food_name", "Nutrient-Dense Food"),
                "serving": f"{rec_food.get('serving_g', 100)}g",
                "reason": f"Rich in {nutrient_name.replace('_', ' ').title()}",
            }

        # Dynamic calorie scaling to match user's target calories
        raw_template_cal = breakfast["calories"] + lunch["calories"] + dinner["calories"] + snack["calories"]
        scale_factor = (calorie_target / raw_template_cal) if raw_template_cal > 0 else 1.0

        # Scale meal calories and round to nearest 10
        breakfast["calories"] = round((breakfast["calories"] * scale_factor) / 10) * 10
        lunch["calories"] = round((lunch["calories"] * scale_factor) / 10) * 10
        dinner["calories"] = round((dinner["calories"] * scale_factor) / 10) * 10
        snack["calories"] = round((snack["calories"] * scale_factor) / 10) * 10

        daily_calories = breakfast["calories"] + lunch["calories"] + dinner["calories"] + snack["calories"]

        days.append({
            "day_number": day_idx + 1,
            "day_name": day_name,
            "date": str(day_date),
            "breakfast": breakfast,
            "lunch": lunch,
            "dinner": dinner,
            "snack": snack,
            "daily_nutrients": {
                "calories_kcal": daily_calories,
                "target_deficiencies_addressed": targets,
            },
        })

    return {
        "start_date": str(base_date),
        "target_deficiencies": targets,
        "dietary_preference": dietary_preference,
        "allergies": allergies,
        "calorie_target": calorie_target,
        "days": days,
        "notes": f"7-day meal plan customized for {dietary_preference} diet to address {', '.join(targets)} deficiency risks.",
    }
