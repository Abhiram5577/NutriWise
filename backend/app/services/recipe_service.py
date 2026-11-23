"""
Recipe Service for NutriWise.
Integrates with TheMealDB open public API with local fallback catalogue for deficiency-rich recipes.
Provides step-by-step preparation instructions, ingredients, measurements, and cooking tags.
"""

from typing import Any, Dict, List, Optional
import httpx

THEMEALDB_SEARCH_URL = "https://www.themealdb.com/api/json/v1/1/search.php"
THEMEALDB_LOOKUP_URL = "https://www.themealdb.com/api/json/v1/1/lookup.php"

# High-quality fallback curated recipes targeting specific micronutrients
LOCAL_RECIPES: List[Dict[str, Any]] = [
    {
        "id": "spinach_lentil_dal",
        "title": "Spinach & Red Lentil Dal",
        "category": "Main",
        "cuisine": "Indian",
        "diet_tags": ["vegan", "vegetarian"],
        "target_nutrients": ["iron", "folate"],
        "prep_time_minutes": 10,
        "cook_time_minutes": 25,
        "calories_per_serving": 340,
        "ingredients": [
            "1 cup red lentils (rinsed)",
            "3 cups baby spinach (chopped)",
            "1 yellow onion (diced)",
            "2 cloves garlic (minced)",
            "1 tbsp fresh ginger (grated)",
            "1 tsp turmeric powder",
            "1 tsp cumin seeds",
            "1 can (400ml) light coconut milk",
            "1 tbsp olive oil",
            "Salt and black pepper to taste",
        ],
        "instructions": (
            "1. Heat olive oil in a deep pot over medium heat. Add cumin seeds, onions, garlic, and ginger; sauté until golden.\n"
            "2. Stir in turmeric, rinse red lentils, and add to the pot.\n"
            "3. Pour in coconut milk and 2 cups of water. Bring to a boil, then reduce heat and simmer covered for 20 minutes.\n"
            "4. Fold in the chopped baby spinach and cook for 3 minutes until wilted.\n"
            "5. Season with salt, pepper, and a squeeze of fresh lemon juice (vitamin C enhances non-heme iron absorption)."
        ),
        "deficiency_benefit": "Rich in plant-based iron and natural folate. Vitamin C from lemon boosts bioavailability.",
    },
    {
        "id": "baked_salmon_greens",
        "title": "Herb-Crusted Baked Salmon with Wilted Kale",
        "category": "Main",
        "cuisine": "Mediterranean",
        "diet_tags": ["pescatarian", "omnivore"],
        "target_nutrients": ["vitamin_d", "vitamin_b12", "calcium"],
        "prep_time_minutes": 10,
        "cook_time_minutes": 18,
        "calories_per_serving": 420,
        "ingredients": [
            "2 wild salmon fillets (150g each)",
            "4 cups fresh kale leaves (stems removed)",
            "2 tbsp extra virgin olive oil",
            "1 clove garlic (sliced)",
            "1 lemon (sliced)",
            "1 tsp dried dill or rosemary",
            "Sea salt and freshly ground black pepper",
        ],
        "instructions": (
            "1. Preheat oven to 200°C (400°F). Line a baking sheet with parchment paper.\n"
            "2. Place salmon fillets on the sheet, brush with 1 tbsp olive oil, and season with herbs, salt, and pepper.\n"
            "3. Top with lemon slices and bake for 15-18 minutes until flaky.\n"
            "4. In a skillet, heat remaining olive oil and sauté garlic for 30 seconds. Add kale and cook until tender.\n"
            "5. Serve warm salmon over the bed of wilted calcium-rich kale."
        ),
        "deficiency_benefit": "Wild salmon is an exceptional whole-food source of Vitamin D and B12; kale supplies bioavailable calcium.",
    },
    {
        "id": "fortified_berry_oat_bowl",
        "title": "Fortified Chia & Berry Power Porridge",
        "category": "Breakfast",
        "cuisine": "Contemporary",
        "diet_tags": ["vegan", "vegetarian"],
        "target_nutrients": ["calcium", "folate", "iron"],
        "prep_time_minutes": 5,
        "cook_time_minutes": 10,
        "calories_per_serving": 380,
        "ingredients": [
            "1/2 cup rolled oats",
            "1 cup calcium-fortified plant milk (soy or almond)",
            "1 tbsp chia seeds",
            "1/2 cup fresh or frozen mixed berries (blueberries, raspberries)",
            "1 tbsp pumpkin seeds (pepitas)",
            "1 tsp pure maple syrup or honey",
        ],
        "instructions": (
            "1. In a small pot, combine oats, fortified plant milk, and chia seeds.\n"
            "2. Simmer over medium-low heat for 6-8 minutes, stirring frequently until creamy.\n"
            "3. Pour into a bowl and top with mixed berries and iron-rich pumpkin seeds.\n"
            "4. Drizzle with maple syrup and enjoy warm."
        ),
        "deficiency_benefit": "Fortified milk and chia deliver over 40% RDA of Calcium; pumpkin seeds add zinc and iron.",
    },
    {
        "id": "greek_yogurt_parfait",
        "title": "High-Protein Greek Yogurt & Walnut Crunch",
        "category": "Snack",
        "cuisine": "Mediterranean",
        "diet_tags": ["vegetarian", "omnivore"],
        "target_nutrients": ["calcium", "vitamin_b12"],
        "prep_time_minutes": 5,
        "cook_time_minutes": 0,
        "calories_per_serving": 260,
        "ingredients": [
            "1 cup whole Greek yogurt (unsweetened)",
            "2 tbsp chopped walnuts",
            "1 tbsp ground flaxseeds",
            "1/2 cup sliced strawberries",
            "1 tsp raw honey",
        ],
        "instructions": (
            "1. Spoon Greek yogurt into a bowl or parfait glass.\n"
            "2. Layer with sliced strawberries and sprinkle ground flaxseeds and walnuts on top.\n"
            "3. Drizzle with honey and serve immediately as a morning or afternoon snack."
        ),
        "deficiency_benefit": "Greek yogurt provides concentrated calcium and Vitamin B12; flaxseeds contribute anti-inflammatory omega-3s.",
    },
    {
        "id": "tofu_veggie_stirfry",
        "title": "Sesame Ginger Tofu & Bok Choy Stir-Fry",
        "category": "Dinner",
        "cuisine": "Asian",
        "diet_tags": ["vegan", "vegetarian"],
        "target_nutrients": ["calcium", "iron"],
        "prep_time_minutes": 15,
        "cook_time_minutes": 12,
        "calories_per_serving": 360,
        "ingredients": [
            "200g firm tofu (calcium-set, pressed and cubed)",
            "3 heads baby bok choy (halved)",
            "1 red bell pepper (sliced)",
            "1 tbsp toasted sesame oil",
            "2 tbsp low-sodium tamari or soy sauce",
            "1 tbsp sesame seeds",
            "1 clove garlic and 1 tsp grated ginger",
        ],
        "instructions": (
            "1. Heat sesame oil in a wok or large skillet over high heat.\n"
            "2. Add cubed tofu and pan-sear for 6-8 minutes until crisp and golden on all sides; remove.\n"
            "3. Add garlic, ginger, bell pepper, and bok choy to the wok. Stir-fry for 3-4 minutes.\n"
            "4. Return tofu, drizzle with tamari, and toss gently to coat.\n"
            "5. Garnish with toasted sesame seeds and serve with brown rice or quinoa."
        ),
        "deficiency_benefit": "Calcium-set firm tofu and dark leafy bok choy combine for high calcium and non-heme iron content.",
    },
]


async def search_recipes(query: str, target_nutrient: Optional[str] = None) -> List[Dict[str, Any]]:
    """Search recipes through TheMealDB or match local curated catalog."""
    results: List[Dict[str, Any]] = []

    # 1. Check local catalog first
    query_lower = query.lower()
    for recipe in LOCAL_RECIPES:
        if (
            query_lower in recipe["title"].lower()
            or query_lower in recipe["cuisine"].lower()
            or (target_nutrient and target_nutrient.lower() in recipe["target_nutrients"])
        ):
            results.append(recipe)

    # 2. Query TheMealDB open API
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(THEMEALDB_SEARCH_URL, params={"s": query})
            if resp.status_code == 200:
                data = resp.json()
                meals = data.get("meals") or []
                for meal in meals[:4]:
                    # Extract ingredients
                    ingredients = []
                    for i in range(1, 21):
                        ing = meal.get(f"strIngredient{i}")
                        meas = meal.get(f"strMeasure{i}")
                        if ing and ing.strip():
                            ingredients.append(f"{meas.strip() if meas else ''} {ing.strip()}".strip())

                    results.append({
                        "id": f"themealdb_{meal.get('idMeal')}",
                        "title": meal.get("strMeal"),
                        "category": meal.get("strCategory"),
                        "cuisine": meal.get("strArea"),
                        "diet_tags": ["omnivore"],
                        "target_nutrients": [target_nutrient] if target_nutrient else [],
                        "prep_time_minutes": 15,
                        "cook_time_minutes": 30,
                        "calories_per_serving": 450,
                        "ingredients": ingredients,
                        "instructions": meal.get("strInstructions", ""),
                        "thumbnail": meal.get("strMealThumb"),
                        "source_url": meal.get("strSource") or meal.get("strYoutube"),
                        "deficiency_benefit": f"Wholesome meal suited to support balanced nutrient intake.",
                    })
    except Exception:
        # Gracefully handle network/API timeouts
        pass

    # If no results found, return matching local fallback
    if not results:
        results = [LOCAL_RECIPES[0], LOCAL_RECIPES[1]]

    return results


async def get_recipe_by_id(recipe_id: str) -> Optional[Dict[str, Any]]:
    """Fetch recipe details from the local catalog or TheMealDB."""
    for r in LOCAL_RECIPES:
        if r["id"] == recipe_id:
            return r

    prefix = "themealdb_"
    remote_id = recipe_id[len(prefix):] if recipe_id.startswith(prefix) else ""
    if not remote_id.isdigit():
        return None

    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            response = await client.get(THEMEALDB_LOOKUP_URL, params={"i": remote_id})
            if response.status_code != 200:
                return None
            meal = (response.json().get("meals") or [None])[0]
            if not meal:
                return None

            ingredients = []
            for i in range(1, 21):
                ingredient = meal.get(f"strIngredient{i}")
                measure = meal.get(f"strMeasure{i}")
                if ingredient and ingredient.strip():
                    ingredients.append(f"{measure.strip() if measure else ''} {ingredient.strip()}".strip())

            return {
                "id": f"themealdb_{meal.get('idMeal') or remote_id}",
                "title": meal.get("strMeal") or "Recipe",
                "category": meal.get("strCategory"),
                "cuisine": meal.get("strArea"),
                "diet_tags": ["omnivore"],
                "target_nutrients": [],
                "prep_time_minutes": 15,
                "cook_time_minutes": 30,
                "calories_per_serving": 450,
                "ingredients": ingredients,
                "instructions": meal.get("strInstructions") or "",
                "thumbnail": meal.get("strMealThumb"),
                "source_url": meal.get("strSource") or meal.get("strYoutube"),
                "deficiency_benefit": "Wholesome meal suited to support balanced nutrient intake.",
            }
    except Exception:
        return None
    return None

