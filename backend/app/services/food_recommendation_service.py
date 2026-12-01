"""
Restriction-Aware Deficiency-to-Food Recommendation Engine.

Maps a user's latest DeficiencyAssessment results + HealthProfile dietary
restrictions & allergies to nutrient-dense, locally available Indian and
everyday whole foods across all 10 target micronutrients.
"""

from typing import Any, Dict, List, Optional, Set
from sqlalchemy.orm import Session

from app.services.deficiency_service import SUPPLEMENT_GUIDANCE_CATALOG
from app.services.nutrition_service import NutritionService

# Each food entry:
# - dietary_tags: diets that MAY consume this food
# - allergens: normalized allergen tokens for strict exclusion
FOOD_KNOWLEDGE_BASE: Dict[str, Dict[str, Any]] = {
    "iron": {
        "display_name": "Iron",
        "pairing_tip": "Pair plant (non-heme) iron with Vitamin C (amla, lemon juice, guava) and avoid tea/coffee within 1 hour of meals.",
        "foods": [
            {
                "name": "Moringa (Drumstick) Leaves, cooked",
                "serving_size": "1 cup (100g)",
                "nutrient_amount": 4.0,
                "unit": "mg",
                "bioavailability_note": "Rich plant iron + Vitamin C co-factor; squeeze lemon to boost absorption.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Rajma (Red Kidney Beans), cooked",
                "serving_size": "1 cup (175g)",
                "nutrient_amount": 3.9,
                "unit": "mg",
                "bioavailability_note": "Soak overnight and pressure-cook to reduce phytates and improve iron uptake.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Spinach (Palak), cooked",
                "serving_size": "1 cup (180g)",
                "nutrient_amount": 6.4,
                "unit": "mg",
                "bioavailability_note": "Cooking reduces oxalates; pair with tomato or lemon juice for higher absorption.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Sesame Seeds (Til), roasted",
                "serving_size": "2 tbsp (18g)",
                "nutrient_amount": 2.6,
                "unit": "mg",
                "bioavailability_note": "Concentrated iron + calcium; roast and grind into chutney or sprinkle on meals.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["sesame"],
            },
            {
                "name": "Pumpkin Seeds, roasted",
                "serving_size": "30g (1 handful)",
                "nutrient_amount": 2.5,
                "unit": "mg",
                "bioavailability_note": "Provides iron alongside zinc and magnesium.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Chicken Liver, cooked",
                "serving_size": "85g",
                "nutrient_amount": 9.9,
                "unit": "mg",
                "bioavailability_note": "Highly bioavailable heme iron (15-35% absorption).",
                "dietary_tags": ["non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
        ],
    },
    "vitamin_d": {
        "display_name": "Vitamin D",
        "pairing_tip": "Consume Vitamin D foods with healthy fats (olive oil, nuts, avocado, or ghee) for optimal fat-soluble absorption.",
        "foods": [
            {
                "name": "Fortified Soy Milk (Unsweetened)",
                "serving_size": "1 cup (240ml)",
                "nutrient_amount": 3.0,
                "unit": "mcg",
                "bioavailability_note": "Reliable plant-based Vitamin D2/D3 + Calcium fortification.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["soy"],
            },
            {
                "name": "UV-Exposed Mushrooms (Maitake / Portobello)",
                "serving_size": "1 cup (85g)",
                "nutrient_amount": 9.5,
                "unit": "mcg",
                "bioavailability_note": "Saute lightly in olive oil; Vitamin D2 is fat-soluble.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Fortified Almond / Oat Milk",
                "serving_size": "1 cup (240ml)",
                "nutrient_amount": 2.5,
                "unit": "mcg",
                "bioavailability_note": "Check nutrition label for Vitamin D fortification (100-120 IU/cup).",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free"],
                "allergens": ["tree_nuts"],
            },
            {
                "name": "Whole Eggs (with Yolk)",
                "serving_size": "2 large eggs",
                "nutrient_amount": 2.2,
                "unit": "mcg",
                "bioavailability_note": "Vitamin D is concentrated in the egg yolk.",
                "dietary_tags": ["eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["egg"],
            },
            {
                "name": "Sardines / Rohu Fish, cooked",
                "serving_size": "100g fillet",
                "nutrient_amount": 4.8,
                "unit": "mcg",
                "bioavailability_note": "Naturally rich in bioavailable Vitamin D3 and omega-3 fatty acids.",
                "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["fish"],
            },
        ],
    },
    "vitamin_b12": {
        "display_name": "Vitamin B12",
        "pairing_tip": "Spread Vitamin B12 intake across two meals daily, as intrinsic-factor gut absorption saturates at ~1.5-2 mcg per meal.",
        "foods": [
            {
                "name": "Fortified Nutritional Yeast",
                "serving_size": "2 tbsp (10g)",
                "nutrient_amount": 4.8,
                "unit": "mcg",
                "bioavailability_note": "Top vegan B12 source; sprinkle over dals, pasta, or roasted vegetables.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Fortified Soy Milk",
                "serving_size": "1 cup (240ml)",
                "nutrient_amount": 1.2,
                "unit": "mcg",
                "bioavailability_note": "Provides crystalline B12 with high absorption.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["soy"],
            },
            {
                "name": "Curd (Dahi / Plain Yogurt)",
                "serving_size": "1 cup (245g)",
                "nutrient_amount": 1.1,
                "unit": "mcg",
                "bioavailability_note": "Fermented dairy B12 is highly bioavailable for lacto-vegetarians.",
                "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
                "allergens": ["dairy"],
            },
            {
                "name": "Paneer (Cottage Cheese)",
                "serving_size": "100g",
                "nutrient_amount": 0.8,
                "unit": "mcg",
                "bioavailability_note": "Provides B12, calcium, and complete dairy protein.",
                "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
                "allergens": ["dairy"],
            },
            {
                "name": "Whole Eggs",
                "serving_size": "2 large eggs",
                "nutrient_amount": 1.1,
                "unit": "mcg",
                "bioavailability_note": "B12 is stored in the yolk.",
                "dietary_tags": ["eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["egg"],
            },
            {
                "name": "Sardines / Rohu Fish",
                "serving_size": "100g",
                "nutrient_amount": 8.9,
                "unit": "mcg",
                "bioavailability_note": "Exceptional natural source of bioavailable Vitamin B12.",
                "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["fish"],
            },
        ],
    },
    "calcium": {
        "display_name": "Calcium",
        "pairing_tip": "Spread calcium across 2-3 meals (<=500 mg at once) and pair with adequate Vitamin D for maximum absorption.",
        "foods": [
            {
                "name": "Ragi (Finger Millet) Flour / Porridge",
                "serving_size": "100g dry grain",
                "nutrient_amount": 344.0,
                "unit": "mg",
                "bioavailability_note": "Highest calcium cereal grain; sprouting/fermenting improves mineral uptake.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Sesame Seeds (Til), unhulled",
                "serving_size": "2 tbsp (18g)",
                "nutrient_amount": 176.0,
                "unit": "mg",
                "bioavailability_note": "Unhulled sesame retains the calcium-rich hull.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["sesame"],
            },
            {
                "name": "Calcium-Set Tofu",
                "serving_size": "150g",
                "nutrient_amount": 350.0,
                "unit": "mg",
                "bioavailability_note": "Calcium sulfate-coagulated tofu matches dairy calcium bioavailability (~31%).",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["soy"],
            },
            {
                "name": "Moringa (Drumstick) Leaves, cooked",
                "serving_size": "1 cup (100g)",
                "nutrient_amount": 185.0,
                "unit": "mg",
                "bioavailability_note": "Low-oxalate leafy green with strong calcium bioavailability.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Paneer / Curd (Dahi)",
                "serving_size": "1 cup curd (245g) or 100g paneer",
                "nutrient_amount": 300.0,
                "unit": "mg",
                "bioavailability_note": "Lactose and casein phosphopeptides enhance calcium absorption.",
                "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
                "allergens": ["dairy"],
            },
        ],
    },
    "folate": {
        "display_name": "Folate",
        "pairing_tip": "Lightly steam or stir-fry leafy greens instead of prolonged boiling, as folate is water-soluble and heat-sensitive.",
        "foods": [
            {
                "name": "Chole (Chickpeas), cooked",
                "serving_size": "1 cup (164g)",
                "nutrient_amount": 282.0,
                "unit": "mcg",
                "bioavailability_note": "Provides ~70% of adult daily folate requirement in one serving.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Spinach (Palak), lightly steamed",
                "serving_size": "1 cup (180g)",
                "nutrient_amount": 263.0,
                "unit": "mcg",
                "bioavailability_note": "Avoid discarding cooking water to retain water-soluble folate.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Moong Dal / Masoor Dal, cooked",
                "serving_size": "1 cup (198g)",
                "nutrient_amount": 320.0,
                "unit": "mcg",
                "bioavailability_note": "Everyday Indian staple rich in natural folate and plant protein.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Rajma (Red Kidney Beans), cooked",
                "serving_size": "1 cup (175g)",
                "nutrient_amount": 230.0,
                "unit": "mcg",
                "bioavailability_note": "Pairs folate with iron and soluble fiber.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
        ],
    },
    "magnesium": {
        "display_name": "Magnesium",
        "pairing_tip": "Soak beans, seeds, and millets before cooking to reduce phytic acid and unlock magnesium absorption.",
        "foods": [
            {
                "name": "Pumpkin Seeds, roasted",
                "serving_size": "30g (1 oz)",
                "nutrient_amount": 156.0,
                "unit": "mg",
                "bioavailability_note": "One of the richest natural sources of dietary magnesium.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Spinach (Palak), cooked",
                "serving_size": "1 cup (180g)",
                "nutrient_amount": 157.0,
                "unit": "mg",
                "bioavailability_note": "Chlorophyll in dark greens is naturally rich in magnesium.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Almonds, raw or roasted",
                "serving_size": "30g (~23 almonds)",
                "nutrient_amount": 80.0,
                "unit": "mg",
                "bioavailability_note": "Easy daily snack combining magnesium and vitamin E.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free"],
                "allergens": ["tree_nuts"],
            },
            {
                "name": "Ragi / Whole Millet Porridge",
                "serving_size": "100g dry grain",
                "nutrient_amount": 137.0,
                "unit": "mg",
                "bioavailability_note": "Whole-grain millet supplies steady magnesium and fiber.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
        ],
    },
    "zinc": {
        "display_name": "Zinc",
        "pairing_tip": "Soak, sprout, or ferment legumes and seeds to break down phytates that inhibit plant zinc absorption.",
        "foods": [
            {
                "name": "Pumpkin Seeds, roasted",
                "serving_size": "30g (1 oz)",
                "nutrient_amount": 2.2,
                "unit": "mg",
                "bioavailability_note": "Top nut-free, plant-based zinc source.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Chole (Chickpeas), sprouted/cooked",
                "serving_size": "1 cup (164g)",
                "nutrient_amount": 2.5,
                "unit": "mg",
                "bioavailability_note": "Sprouting increases zinc bioavailability by lowering phytic acid.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Cashews, roasted",
                "serving_size": "30g (1 oz)",
                "nutrient_amount": 1.6,
                "unit": "mg",
                "bioavailability_note": "Convenient zinc + copper + magnesium snack.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free"],
                "allergens": ["tree_nuts"],
            },
            {
                "name": "Paneer / Curd (Dahi)",
                "serving_size": "100g paneer",
                "nutrient_amount": 2.6,
                "unit": "mg",
                "bioavailability_note": "Dairy proteins enhance zinc absorption compared to unrefined grains.",
                "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
                "allergens": ["dairy"],
            },
            {
                "name": "Chicken / Lean Red Meat, cooked",
                "serving_size": "100g",
                "nutrient_amount": 4.8,
                "unit": "mg",
                "bioavailability_note": "Highly bioavailable animal-source zinc.",
                "dietary_tags": ["non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
        ],
    },
    "vitamin_a": {
        "display_name": "Vitamin A",
        "pairing_tip": "Eat beta-carotene vegetables with a small amount of healthy fat (olive oil, nuts, seeds, or ghee) to boost absorption.",
        "foods": [
            {
                "name": "Sweet Potato, baked with skin",
                "serving_size": "1 medium (114g)",
                "nutrient_amount": 1096.0,
                "unit": "mcg RAE",
                "bioavailability_note": "Exceeds 100% daily Vitamin A via safe plant beta-carotene.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Carrots, lightly cooked",
                "serving_size": "1 cup (128g)",
                "nutrient_amount": 1069.0,
                "unit": "mcg RAE",
                "bioavailability_note": "Light cooking + healthy oil increases carotenoid absorption up to 3x.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Moringa (Drumstick) Leaves, cooked",
                "serving_size": "1 cup (100g)",
                "nutrient_amount": 378.0,
                "unit": "mcg RAE",
                "bioavailability_note": "Dense local source of provitamin A carotenoids.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Whole Eggs (with Yolk)",
                "serving_size": "2 large eggs",
                "nutrient_amount": 160.0,
                "unit": "mcg RAE",
                "bioavailability_note": "Provides preformed retinol alongside lutein and zeaxanthin.",
                "dietary_tags": ["eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["egg"],
            },
        ],
    },
    "vitamin_c": {
        "display_name": "Vitamin C",
        "pairing_tip": "Consume Vitamin C foods raw or lightly steamed, ideally alongside iron-rich plant meals to triple non-heme iron uptake.",
        "foods": [
            {
                "name": "Amla (Indian Gooseberry), fresh",
                "serving_size": "2 medium fruits (80g)",
                "nutrient_amount": 480.0,
                "unit": "mg",
                "bioavailability_note": "Extraordinarily rich in natural Vitamin C + polyphenols.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Guava (Amrood), fresh",
                "serving_size": "1 medium fruit (100g)",
                "nutrient_amount": 228.0,
                "unit": "mg",
                "bioavailability_note": "Contains 4x more Vitamin C than an orange.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Red Bell Pepper, raw",
                "serving_size": "1 cup chopped (149g)",
                "nutrient_amount": 190.0,
                "unit": "mg",
                "bioavailability_note": "Raw bell peppers preserve heat-sensitive ascorbic acid.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Oranges / Mosambi, fresh",
                "serving_size": "1 medium fruit (131g)",
                "nutrient_amount": 70.0,
                "unit": "mg",
                "bioavailability_note": "Ideal citrus pairing with rajma, chole, or palak meals.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
        ],
    },
    "vitamin_b6": {
        "display_name": "Vitamin B6",
        "pairing_tip": "Include whole unrefined foods rather than over-processed grains to preserve natural pyridoxine.",
        "foods": [
            {
                "name": "Chole (Chickpeas), cooked",
                "serving_size": "1 cup (164g)",
                "nutrient_amount": 1.1,
                "unit": "mg",
                "bioavailability_note": "Supplies ~85% of adult daily B6 requirement in one cup.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Banana, ripe",
                "serving_size": "1 medium (118g)",
                "nutrient_amount": 0.43,
                "unit": "mg",
                "bioavailability_note": "Accessible everyday source of Vitamin B6 and potassium.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Potatoes (with skin), baked",
                "serving_size": "1 medium (173g)",
                "nutrient_amount": 0.54,
                "unit": "mg",
                "bioavailability_note": "Keep the skin on to retain B6 and potassium.",
                "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": [],
            },
            {
                "name": "Rohu / Salmon Fish, cooked",
                "serving_size": "100g",
                "nutrient_amount": 0.65,
                "unit": "mg",
                "bioavailability_note": "High-bioavailability animal-source pyridoxine.",
                "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
                "allergens": ["fish"],
            },
        ],
    },
}

ALLERGEN_SYNONYMS: Dict[str, Set[str]] = {
    "dairy": {"dairy", "milk", "lactose", "casein", "whey", "paneer", "curd", "yogurt", "cheese"},
    "egg": {"egg", "eggs"},
    "fish": {"fish", "seafood", "sardine", "sardines", "rohu", "salmon"},
    "soy": {"soy", "soya", "soybean", "tofu"},
    "sesame": {"sesame", "til"},
    "tree_nuts": {"tree_nuts", "tree nut", "tree nuts", "nut", "nuts", "almond", "almonds", "cashew", "cashews", "walnut"},
    "peanuts": {"peanut", "peanuts", "groundnut"},
    "gluten": {"gluten", "wheat"},
}


def normalize_dietary_preference(raw_pref: Optional[str]) -> str:
    """Normalize HealthProfile.dietary_preference into a standard diet tag."""
    if not raw_pref:
        return "omnivore"
    p = raw_pref.strip().lower().replace("-", "_").replace(" ", "_")
    if "vegan" in p:
        return "vegan"
    if "eggetarian" in p or "ovo" in p:
        return "eggetarian"
    if "pescatarian" in p:
        return "pescatarian"
    if "vegetarian" in p or p == "veg":
        return "vegetarian"
    return "omnivore"


DIET_KEYWORDS = {
    "vegan", "vegetarian", "eggetarian", "pescatarian", "omnivore",
    "non_vegetarian", "non-vegetarian", "keto", "paleo", "other",
    "dairy_free", "dairy-free", "gluten_free", "gluten-free", "nut_free", "nut-free",
}


def parse_allergens(raw_allergies: Optional[str], raw_pref: Optional[str] = None) -> Set[str]:
    """Parse comma-separated allergies and dietary sub-flags into canonical allergen keys."""
    allergy_tokens: List[str] = []
    if raw_allergies:
        for part in raw_allergies.replace(";", ",").split(","):
            cleaned = part.strip().lower()
            if cleaned and cleaned not in ("none", "no", "nil", "n/a"):
                allergy_tokens.append(cleaned)

    pref_tokens: List[str] = []
    if raw_pref:
        for part in raw_pref.replace(";", ",").split(","):
            cleaned = part.strip().lower()
            if cleaned and cleaned not in ("none", "no", "nil", "n/a"):
                pref_tokens.append(cleaned)

    matched_keys: Set[str] = set()
    for tok in allergy_tokens + pref_tokens:
        if "dairy_free" in tok or "dairy-free" in tok or "lactose" in tok:
            matched_keys.add("dairy")
        if "nut_free" in tok or "nut-free" in tok:
            matched_keys.update({"tree_nuts", "peanuts"})
        if "gluten_free" in tok or "gluten-free" in tok:
            matched_keys.add("gluten")
        for canonical, syns in ALLERGEN_SYNONYMS.items():
            if tok in syns or any(s in tok for s in syns):
                matched_keys.add(canonical)
    for tok in allergy_tokens:
        if tok in DIET_KEYWORDS:
            continue
        matched_synonym = any(
            tok in syns or any(s in tok for s in syns)
            for syns in ALLERGEN_SYNONYMS.values()
        )
        if not matched_synonym:
            matched_keys.add(tok)
    return matched_keys


def _food_allowed(food: Dict[str, Any], diet_tag: str, excluded_allergens: Set[str]) -> bool:
    """Return True iff the food strictly satisfies diet_tag and has zero excluded allergens."""
    if diet_tag != "omnivore":
        if diet_tag not in food.get("dietary_tags", []):
            return False

    food_allergens = set(food.get("allergens", []))
    if food_allergens & excluded_allergens:
        return False

    name_lower = food["name"].lower()
    for alg in excluded_allergens:
        if alg in name_lower:
            return False
    return True


def build_deficiency_food_recommendations(
    predictions: List[Dict[str, Any]],
    dietary_preference: Optional[str] = None,
    allergies: Optional[str] = None,
    top_foods_per_nutrient: int = 3,
    max_nutrients: int = 6,
) -> Dict[str, Any]:
    """
    Rank detected High/Moderate deficiencies by `updated_risk` descending and return
    restriction-filtered, locally available nutrient-dense foods + absorption pairings.
    """
    diet_tag = normalize_dietary_preference(dietary_preference)
    excluded_allergens = parse_allergens(allergies, dietary_preference)

    # Sort predictions by updated_risk descending, prioritizing High and Moderate
    sorted_preds = sorted(
        predictions,
        key=lambda p: float(p.get("updated_risk") or 0.0),
        reverse=True,
    )
    targeted = [p for p in sorted_preds if p.get("risk_level") in ("High", "Moderate")]
    if not targeted:
        targeted = sorted_preds[:3]

    recommendations: List[Dict[str, Any]] = []
    for pred in targeted[:max_nutrients]:
        nutrient = pred.get("nutrient")
        kb_entry = FOOD_KNOWLEDGE_BASE.get(nutrient)
        if not kb_entry:
            continue

        filtered_foods = [
            f for f in kb_entry["foods"]
            if _food_allowed(f, diet_tag, excluded_allergens)
        ]

        # Sort compatible foods by nutrient_amount descending
        filtered_foods.sort(key=lambda x: float(x.get("nutrient_amount") or 0.0), reverse=True)

        recommendations.append({
            "nutrient": nutrient,
            "display_name": kb_entry["display_name"],
            "risk_level": pred.get("risk_level", "Moderate"),
            "risk_pct": pred.get("risk_pct", round(float(pred.get("updated_risk") or 0.0) * 100.0, 1)),
            "updated_risk": pred.get("updated_risk", 0.0),
            "pairing_tip": kb_entry["pairing_tip"],
            "supplement_guidance": SUPPLEMENT_GUIDANCE_CATALOG.get(nutrient),
            "recommended_foods": [
                {
                    "name": f["name"],
                    "lookup_query": f.get("lookup_query") or f["name"].split("(")[0].split(",")[0].strip(),
                    "serving_size": f["serving_size"],
                    "nutrient_amount": f["nutrient_amount"],
                    "unit": f["unit"],
                    "bioavailability_note": f["bioavailability_note"],
                    "dietary_tags": f["dietary_tags"],
                }
                for f in filtered_foods[:top_foods_per_nutrient]
            ],
        })

    return {
        "applied_filters": {
            "dietary_preference": diet_tag,
            "raw_dietary_preference": dietary_preference or "omnivore",
            "excluded_allergens": sorted(excluded_allergens),
        },
        "deficiency_recommendations": recommendations,
    }


async def verify_food_nutrients(query: str, db: Optional[Session] = None) -> Dict[str, Any]:
    """
    Query NutritionService (PostgreSQL food_items + USDA FoodData Central + fallback)
    for live per-100g nutrient values of a recommended or user-searched food.
    """
    clean_q = query.strip()
    matches = await NutritionService.search_food(query=clean_q, limit=5, db=db)
    if not matches:
        return {
            "found": False,
            "query": clean_q,
            "data_source": "USDA FoodData Central",
            "food": None,
            "alternatives": [],
        }

    def _normalize_match(m: Dict[str, Any]) -> Dict[str, Any]:
        src = m.get("source") or "USDA"
        display_src = "USDA FoodData Central" if src.upper() == "USDA" else src
        return {
            "food_item_id": m.get("food_item_id"),
            "food_name": m.get("food_name"),
            "source": display_src,
            "source_id": m.get("source_id"),
            "serving_unit": m.get("serving_unit", "g"),
            "default_serving_g": m.get("default_serving_g", 100.0),
            "per_100g": {
                "calories": m.get("calories_100g", 0.0),
                "protein_g": m.get("protein_100g", 0.0),
                "carbs_g": m.get("carbs_100g", 0.0),
                "fat_g": m.get("fat_100g", 0.0),
                "fiber_g": m.get("fiber_100g", 0.0),
                "iron_mg": m.get("iron_100g", 0.0),
                "vitamin_d_mcg": m.get("vitamin_d_100g", 0.0),
                "vitamin_b12_mcg": m.get("vitamin_b12_100g", 0.0),
                "calcium_mg": m.get("calcium_100g", 0.0),
                "folate_mcg": m.get("folate_100g", 0.0),
                "magnesium_mg": m.get("magnesium_100g", 0.0),
                "zinc_mg": m.get("zinc_100g", 0.0),
                "vitamin_a_mcg": m.get("vitamin_a_100g", 0.0),
                "vitamin_c_mg": m.get("vitamin_c_100g", 0.0),
                "vitamin_b6_mg": m.get("vitamin_b6_100g", 0.0),
            },
        }

    primary = _normalize_match(matches[0])
    return {
        "found": True,
        "query": clean_q,
        "data_source": primary["source"],
        "food": primary,
        "alternatives": [_normalize_match(m) for m in matches[1:4]],
    }
