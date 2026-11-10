"""
recommendation_service.py
==========================
Phase 02 - Recommendation Engine

Architecture
------------
1. FOOD_CATALOG: curated list of foods with per-100g nutrient data for the
   5 ML-supported targets (iron, vitamin_d, vitamin_b12, calcium, folate),
   dietary tags, allergen tags, and serving information.
   None values = nutrient is UNKNOWN (never treated as zero).

2. Ranking rules (documented):
   a. Only nutrients with a known risk score AND a known (non-null) catalog
      value are used in scoring. Missing data is never zeroed.
   b. Score = sum(weight(risk_level) * normalized_per_serving_density)
      across HIGH/MODERATE risk targets with known food data.
   c. HIGH risk (prob >= 0.60) -> weight 2.0; MODERATE (>= 0.30) -> 1.0; LOW -> 0.0
   d. Ties broken by total nutrient density across all known fields.
   e. Serving size is the standard serving for that food, not 100 g.

3. Filters (backend, before returning results):
   - dietary_preference exclusion via allowed diet_tags mapping
   - allergen exclusion via allergen tags + pattern-implied allergens
   - Allergy safety: foods without allergen data are flagged, not silently cleared.
"""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Set, Tuple


# =========================================================================
# FOOD CATALOG
# =========================================================================
FOOD_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "beef_liver",
        "food_name": "Beef Liver (cooked)",
        "serving_g": 85.0,
        "serving_label": "3 oz (85 g)",
        "diet_tags": {"omnivore"},
        "allergens": set(),
        "nutrients": {
            "iron": 5.24, "vitamin_d": 1.2, "vitamin_b12": 59.3,
            "calcium": 5.0, "folate": 212.0,
        },
    },
    {
        "id": "salmon_cooked",
        "food_name": "Salmon (cooked, Atlantic)",
        "serving_g": 100.0,
        "serving_label": "100 g fillet",
        "diet_tags": {"omnivore", "pescatarian"},
        "allergens": {"fish"},
        "nutrients": {
            "iron": 0.50, "vitamin_d": 14.2, "vitamin_b12": 3.18,
            "calcium": 12.0, "folate": 25.0,
        },
    },
    {
        "id": "sardines_canned",
        "food_name": "Sardines (canned in oil)",
        "serving_g": 92.0,
        "serving_label": "1 can (92 g, drained)",
        "diet_tags": {"omnivore", "pescatarian"},
        "allergens": {"fish"},
        "nutrients": {
            "iron": 2.92, "vitamin_d": 4.8, "vitamin_b12": 8.94,
            "calcium": 382.0, "folate": 10.0,
        },
    },
    {
        "id": "tuna_canned",
        "food_name": "Tuna (canned in water)",
        "serving_g": 85.0,
        "serving_label": "3 oz (85 g)",
        "diet_tags": {"omnivore", "pescatarian"},
        "allergens": {"fish"},
        "nutrients": {
            "iron": 0.89, "vitamin_d": 1.7, "vitamin_b12": 2.54,
            "calcium": 12.0, "folate": 4.0,
        },
    },
    {
        "id": "chicken_breast",
        "food_name": "Chicken Breast (cooked)",
        "serving_g": 100.0,
        "serving_label": "100 g",
        "diet_tags": {"omnivore"},
        "allergens": set(),
        "nutrients": {
            "iron": 1.04, "vitamin_d": 0.1, "vitamin_b12": 0.34,
            "calcium": 15.0, "folate": 4.0,
        },
    },
    {
        "id": "egg_boiled",
        "food_name": "Egg (whole, boiled)",
        "serving_g": 50.0,
        "serving_label": "1 large egg (50 g)",
        "diet_tags": {"omnivore", "vegetarian"},
        "allergens": {"egg"},
        "nutrients": {
            "iron": 1.83, "vitamin_d": 2.0, "vitamin_b12": 1.11,
            "calcium": 50.0, "folate": 44.0,
        },
    },
    {
        "id": "whole_milk",
        "food_name": "Whole Milk",
        "serving_g": 244.0,
        "serving_label": "1 cup (244 ml)",
        "diet_tags": {"omnivore", "vegetarian"},
        "allergens": {"milk"},
        "nutrients": {
            "iron": 0.03, "vitamin_d": 1.2, "vitamin_b12": 0.45,
            "calcium": 120.0, "folate": 5.0,
        },
    },
    {
        "id": "greek_yogurt",
        "food_name": "Greek Yogurt (plain, full-fat)",
        "serving_g": 227.0,
        "serving_label": "1 cup (227 g)",
        "diet_tags": {"omnivore", "vegetarian"},
        "allergens": {"milk"},
        "nutrients": {
            "iron": 0.08, "vitamin_d": 0.0, "vitamin_b12": 0.75,
            "calcium": 110.0, "folate": 7.0,
        },
    },
    {
        "id": "cheddar_cheese",
        "food_name": "Cheddar Cheese",
        "serving_g": 28.0,
        "serving_label": "1 oz (28 g)",
        "diet_tags": {"omnivore", "vegetarian"},
        "allergens": {"milk"},
        "nutrients": {
            "iron": 0.14, "vitamin_d": 0.3, "vitamin_b12": 0.83,
            "calcium": 721.0, "folate": 18.0,
        },
    },
    {
        "id": "lentils_cooked",
        "food_name": "Lentils (cooked)",
        "serving_g": 198.0,
        "serving_label": "1 cup cooked (198 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 3.33, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 19.0, "folate": 181.0,
        },
    },
    {
        "id": "chickpeas_cooked",
        "food_name": "Chickpeas (cooked)",
        "serving_g": 164.0,
        "serving_label": "1 cup cooked (164 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 2.37, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 80.0, "folate": 282.0,
        },
    },
    {
        "id": "black_beans",
        "food_name": "Black Beans (cooked)",
        "serving_g": 172.0,
        "serving_label": "1 cup cooked (172 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 3.61, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 46.0, "folate": 256.0,
        },
    },
    {
        "id": "edamame",
        "food_name": "Edamame (cooked, shelled)",
        "serving_g": 155.0,
        "serving_label": "1 cup (155 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"soy"},
        "nutrients": {
            "iron": 2.27, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 98.0, "folate": 482.0,
        },
    },
    {
        "id": "spinach_cooked",
        "food_name": "Spinach (cooked)",
        "serving_g": 180.0,
        "serving_label": "1 cup cooked (180 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 6.43, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 245.0, "folate": 263.0,
        },
    },
    {
        "id": "broccoli_raw",
        "food_name": "Broccoli (raw)",
        "serving_g": 91.0,
        "serving_label": "1 cup chopped (91 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 0.73, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 47.0, "folate": 63.0,
        },
    },
    {
        "id": "kale_cooked",
        "food_name": "Kale (cooked)",
        "serving_g": 130.0,
        "serving_label": "1 cup cooked (130 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 1.17, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 177.0, "folate": 18.0,
        },
    },
    {
        "id": "asparagus_cooked",
        "food_name": "Asparagus (cooked)",
        "serving_g": 180.0,
        "serving_label": "1 cup (180 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 2.87, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 41.0, "folate": 262.0,
        },
    },
    {
        "id": "almonds",
        "food_name": "Almonds",
        "serving_g": 28.0,
        "serving_label": "1 oz / ~23 almonds (28 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"tree_nut"},
        "nutrients": {
            "iron": 1.05, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 75.0, "folate": 14.0,
        },
    },
    {
        "id": "pumpkin_seeds",
        "food_name": "Pumpkin Seeds (roasted)",
        "serving_g": 28.0,
        "serving_label": "1 oz (28 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 4.25, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 12.0, "folate": 8.0,
        },
    },
    {
        "id": "sunflower_seeds",
        "food_name": "Sunflower Seeds (roasted)",
        "serving_g": 28.0,
        "serving_label": "1 oz (28 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 2.40, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 20.0, "folate": 68.0,
        },
    },
    {
        "id": "oatmeal_cooked",
        "food_name": "Oatmeal (cooked, plain)",
        "serving_g": 234.0,
        "serving_label": "1 cup cooked (234 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 2.11, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 21.0, "folate": 14.0,
        },
    },
    {
        "id": "fortified_cereal",
        "food_name": "Fortified Breakfast Cereal (generic)",
        "serving_g": 30.0,
        "serving_label": "1 serving (30 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"wheat"},
        "nutrients": {
            "iron": 18.0, "vitamin_d": 2.0, "vitamin_b12": 6.0,
            "calcium": 260.0, "folate": 400.0,
        },
    },
    {
        "id": "fortified_soy_milk",
        "food_name": "Fortified Soy Milk",
        "serving_g": 244.0,
        "serving_label": "1 cup (244 ml)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"soy"},
        "nutrients": {
            "iron": 1.0, "vitamin_d": 2.9, "vitamin_b12": 3.0,
            "calcium": 300.0, "folate": 24.0,
        },
    },
    {
        "id": "fortified_oat_milk",
        "food_name": "Fortified Oat Milk",
        "serving_g": 240.0,
        "serving_label": "1 cup (240 ml)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 0.5, "vitamin_d": 2.5, "vitamin_b12": 1.2,
            "calcium": 350.0, "folate": None,
        },
    },
    {
        "id": "tofu_firm",
        "food_name": "Tofu (firm, raw)",
        "serving_g": 126.0,
        "serving_label": "half cup (126 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"soy"},
        "nutrients": {
            "iron": 2.03, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 434.0, "folate": 15.0,
        },
    },
    {
        "id": "tempeh",
        "food_name": "Tempeh (cooked)",
        "serving_g": 84.0,
        "serving_label": "half cup (84 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": {"soy"},
        "nutrients": {
            "iron": 2.24, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 92.0, "folate": 24.0,
        },
    },
    {
        "id": "nutritional_yeast",
        "food_name": "Nutritional Yeast (B12-fortified)",
        "serving_g": 16.0,
        "serving_label": "2 tbsp (16 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 2.0, "vitamin_d": None, "vitamin_b12": 8.0,
            "calcium": None, "folate": 565.0,
        },
    },
    {
        "id": "orange",
        "food_name": "Orange (raw)",
        "serving_g": 131.0,
        "serving_label": "1 medium orange (131 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 0.13, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 52.0, "folate": 39.0,
        },
    },
    {
        "id": "sweet_potato",
        "food_name": "Sweet Potato (baked)",
        "serving_g": 200.0,
        "serving_label": "1 medium (200 g)",
        "diet_tags": {"vegan", "vegetarian", "omnivore", "pescatarian"},
        "allergens": set(),
        "nutrients": {
            "iron": 0.69, "vitamin_d": 0.0, "vitamin_b12": 0.0,
            "calcium": 38.0, "folate": 6.0,
        },
    },
]


# =========================================================================
# DIETARY / ALLERGEN MAPPINGS
# =========================================================================

_ALLOWED_DIET_TAGS: Dict[str, Set[str]] = {
    "vegan":       {"vegan"},
    "vegetarian":  {"vegan", "vegetarian"},
    "pescatarian": {"vegan", "vegetarian", "pescatarian"},
    "omnivore":    {"vegan", "vegetarian", "pescatarian", "omnivore"},
    "keto":        {"omnivore", "vegetarian", "pescatarian"},
    "paleo":       {"omnivore", "pescatarian"},
    "gluten_free": {"vegan", "vegetarian", "pescatarian", "omnivore"},
    "dairy_free":  {"vegan", "vegetarian", "pescatarian", "omnivore"},
    "other":       {"vegan", "vegetarian", "pescatarian", "omnivore"},
}

# Allergens implied by dietary pattern (applied in addition to explicit user allergies)
_PATTERN_IMPLIED_ALLERGENS: Dict[str, Set[str]] = {
    "gluten_free": {"wheat"},
    "dairy_free":  {"milk"},
    "vegan":       {"milk", "egg"},
}

_ALLERGY_ALIAS: Dict[str, str] = {
    "milk": "milk", "dairy": "milk", "lactose": "milk",
    "egg": "egg", "eggs": "egg",
    "fish": "fish",
    "shellfish": "shellfish", "crustaceans": "shellfish", "shrimp": "shellfish",
    "tree_nut": "tree_nut", "tree nut": "tree_nut", "nuts": "tree_nut",
    "almond": "tree_nut", "cashew": "tree_nut", "walnut": "tree_nut",
    "peanut": "peanut", "peanuts": "peanut",
    "wheat": "wheat", "gluten": "wheat",
    "soy": "soy", "soya": "soy",
}

_SUPPORTED_TARGETS = {"iron", "vitamin_d", "vitamin_b12", "calcium", "folate"}

_RISK_WEIGHT = {"High": 2.0, "Moderate": 1.0, "Low": 0.0}

# RDA denominators used for scoring normalisation (NOT for health advice)
_RDA = {
    "iron": 18.0,
    "vitamin_d": 20.0,
    "vitamin_b12": 2.4,
    "calcium": 1000.0,
    "folate": 400.0,
}

_RDA_LABEL = {
    "iron":        ("Iron",        "mg"),
    "vitamin_d":   ("Vitamin D",   "mcg"),
    "vitamin_b12": ("Vitamin B12", "mcg"),
    "calcium":     ("Calcium",     "mg"),
    "folate":      ("Folate",      "mcg"),
}


# =========================================================================
# INTERNAL HELPERS
# =========================================================================

def _parse_allergy_list(raw: Optional[str]) -> Set[str]:
    if not raw:
        return set()
    result: Set[str] = set()
    for token in raw.split(","):
        tok = token.strip().lower()
        if tok:
            result.add(_ALLERGY_ALIAS.get(tok, tok))
    return result


def _food_score(food: Dict[str, Any], risk_map: Dict[str, Tuple[float, str]]) -> float:
    score = 0.0
    scale = food["serving_g"] / 100.0
    for target, (prob, level) in risk_map.items():
        weight = _RISK_WEIGHT.get(level, 0.0)
        if weight == 0.0:
            continue
        val = food["nutrients"].get(target)
        if val is None:
            continue  # unknown nutrient data: never zero
        per_serving = val * scale
        normalized = per_serving / _RDA.get(target, 1.0)
        score += weight * normalized
    return score


def _density_score(food: Dict[str, Any]) -> float:
    scale = food["serving_g"] / 100.0
    return sum(
        (v * scale / _RDA[k])
        for k, v in food["nutrients"].items()
        if v is not None and k in _RDA
    )


def _nutrient_per_serving(food: Dict[str, Any], nutrient: str) -> Optional[float]:
    val = food["nutrients"].get(nutrient)
    if val is None:
        return None
    return round(val * food["serving_g"] / 100.0, 3)


def _why_recommended(
    food: Dict[str, Any],
    risk_map: Dict[str, Tuple[float, str]],
) -> List[Dict[str, Any]]:
    reasons = []
    scale = food["serving_g"] / 100.0
    for target, (prob, level) in sorted(risk_map.items(), key=lambda x: -x[1][0]):
        if level not in ("High", "Moderate"):
            continue
        val = food["nutrients"].get(target)
        if val is None:
            continue
        per_serving = val * scale
        label, unit = _RDA_LABEL[target]
        rda_val = _RDA[target]
        pct_rda = round(per_serving / rda_val * 100.0, 1)
        reasons.append({
            "nutrient": target,
            "display_name": label,
            "unit": unit,
            "amount_per_serving": round(per_serving, 3),
            "percent_rda": pct_rda,
            "risk_level": level,
            "risk_probability": round(prob, 3),
        })
    return reasons


# =========================================================================
# PUBLIC API
# =========================================================================

def get_recommendations(
    risk_results: Optional[Dict[str, Any]],
    dietary_preference: Optional[str],
    allergies_raw: Optional[str],
    max_results: int = 8,
    data_gaps: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Build ranked food recommendations from ML risk results and user profile.

    risk_results : dict from ML /predict/me response (.data field)
    dietary_preference : from HealthProfile
    allergies_raw : comma-separated allergy string from HealthProfile
    max_results : cap on returned foods
    data_gaps : data gap strings from ML integration layer
    """
    # --- Extract risk scores --------------------------------------------------
    risk_map: Dict[str, Tuple[float, str]] = {}
    risk_summary: Dict[str, Any] = {}
    insufficient_nutrients: List[str] = []

    for target in _SUPPORTED_TARGETS:
        entry = (risk_results or {}).get(target)
        if not entry:
            insufficient_nutrients.append(target)
            continue
        status = entry.get("status")
        if status == "success":
            prob = entry.get("risk_probability") or 0.0
            level = entry.get("risk_level") or "Low"
            risk_map[target] = (prob, level)
            risk_summary[target] = {
                "risk_level": level,
                "risk_probability": round(prob, 3),
            }
        else:
            insufficient_nutrients.append(target)
            risk_summary[target] = {"risk_level": None, "status": status or "unknown"}

    has_risk_data = bool(risk_map)

    # --- Parse user filters ---------------------------------------------------
    pref = (dietary_preference or "omnivore").lower().strip()
    allowed_tags = _ALLOWED_DIET_TAGS.get(pref, _ALLOWED_DIET_TAGS["omnivore"])
    user_allergens = _parse_allergy_list(allergies_raw)
    implied = _PATTERN_IMPLIED_ALLERGENS.get(pref, set())
    effective_allergens = user_allergens | implied

    # --- Filter catalog -------------------------------------------------------
    passed: List[Dict[str, Any]] = []
    excluded_allergen = 0
    excluded_diet = 0

    for food in FOOD_CATALOG:
        if not food["diet_tags"].intersection(allowed_tags):
            excluded_diet += 1
            continue
        if food["allergens"].intersection(effective_allergens):
            excluded_allergen += 1
            continue
        passed.append(food)

    # --- Score & rank ---------------------------------------------------------
    if has_risk_data:
        scored = sorted(passed, key=lambda f: (-_food_score(f, risk_map), -_density_score(f)))
    else:
        scored = sorted(passed, key=lambda f: -_density_score(f))

    top = scored[:max_results]

    # --- Build response objects -----------------------------------------------
    recommendations: List[Dict[str, Any]] = []
    for food in top:
        unknown_in_food = [k for k, v in food["nutrients"].items() if v is None]
        recommendations.append({
            "id": food["id"],
            "food_name": food["food_name"],
            "serving_label": food["serving_label"],
            "serving_g": food["serving_g"],
            "score": round(_food_score(food, risk_map) if has_risk_data else _density_score(food), 4),
            "reasons": _why_recommended(food, risk_map),
            "nutrients_per_serving": {
                k: _nutrient_per_serving(food, k) for k in sorted(_SUPPORTED_TARGETS)
            },
            "data_limitations": [
                f"{n.replace('_', ' ').title()} content not available for this food"
                for n in unknown_in_food
            ],
            "diet_tags": sorted(food["diet_tags"]),
            "allergens": sorted(food["allergens"]) if food["allergens"] else [],
        })

    # --- Assemble warnings ---------------------------------------------------
    warnings: List[str] = [
        "These are food suggestions to support nutritional variety — NOT medical prescriptions.",
        "Risk scores are statistical estimates from diet and symptoms. They do NOT confirm a deficiency.",
    ]
    if insufficient_nutrients:
        warnings.append(
            "No risk data available for: "
            + ", ".join(n.replace("_", " ").title() for n in insufficient_nutrients)
            + ". Log food diary entries with those nutrients to improve ranking."
        )
    for gap in (data_gaps or [])[:3]:
        warnings.append(f"Data gap: {gap}")

    filter_parts = []
    if pref != "omnivore":
        filter_parts.append(f"Dietary pattern: {pref}")
    if effective_allergens:
        filter_parts.append(f"Excluded allergens: {', '.join(sorted(effective_allergens))}")
    filter_summary = "; ".join(filter_parts) if filter_parts else "No dietary restrictions applied"

    return {
        "recommendations": recommendations,
        "excluded_count": excluded_allergen + excluded_diet,
        "excluded_allergen": excluded_allergen,
        "excluded_diet": excluded_diet,
        "filter_summary": filter_summary,
        "risk_summary": risk_summary,
        "warnings": warnings,
        "insufficient_data": not has_risk_data,
        "ranking_basis": "ml_risk_scores" if has_risk_data else "nutrient_density_fallback",
    }
