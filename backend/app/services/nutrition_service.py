"""Nutrition service — Open Food Facts integration with local fallback."""

import httpx
from typing import List, Dict, Any, Optional


# Unit-conversion helpers
def _to_mg(value: Optional[float]) -> Optional[float]:
    """Convert a value that may be in kg (OFF sometimes returns g or kg) to mg."""
    if value is None:
        return None
    # If the raw value is unreasonably small (< 0.1), assume it is in grams → convert
    if value < 0.1:
        return round(value * 1000.0, 3)
    return round(float(value), 3)


def _to_mcg(value: Optional[float]) -> Optional[float]:
    """Convert a value to micrograms. OFF sometimes returns mg for vitamins."""
    if value is None:
        return None
    # If value < 0.01, assume it is in mg → *1000
    if value < 0.01:
        return round(value * 1000.0, 3)
    return round(float(value), 3)


# Curated USDA-reference baseline used when external API has no hits
_FALLBACK_FOODS: List[Dict[str, Any]] = [
    {
        "food_name": "Apple (raw)",
        "calories_100g": 52.0, "protein_100g": 0.3, "carbs_100g": 13.8,
        "fat_100g": 0.2, "fiber_100g": 2.4,
        "iron_100g": 0.12, "calcium_100g": 6.0, "vitamin_c_100g": 4.6,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 3.0,
        "default_serving_g": 182.0, "serving_unit": "medium apple",
        "source": "USDA", "source_id": "09003", "image_url": "",
    },
    {
        "food_name": "Banana (raw)",
        "calories_100g": 89.0, "protein_100g": 1.1, "carbs_100g": 22.8,
        "fat_100g": 0.3, "fiber_100g": 2.6,
        "iron_100g": 0.26, "calcium_100g": 5.0, "vitamin_c_100g": 8.7,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 20.0,
        "default_serving_g": 118.0, "serving_unit": "medium banana",
        "source": "USDA", "source_id": "09040", "image_url": "",
    },
    {
        "food_name": "Chicken Breast (cooked)",
        "calories_100g": 165.0, "protein_100g": 31.0, "carbs_100g": 0.0,
        "fat_100g": 3.6, "fiber_100g": 0.0,
        "iron_100g": 1.04, "calcium_100g": 15.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.1, "vitamin_b12_100g": 0.34, "folate_100g": 4.0,
        "default_serving_g": 100.0, "serving_unit": "g",
        "source": "USDA", "source_id": "05064", "image_url": "",
    },
    {
        "food_name": "Egg (whole, boiled)",
        "calories_100g": 155.0, "protein_100g": 12.6, "carbs_100g": 1.1,
        "fat_100g": 10.6, "fiber_100g": 0.0,
        "iron_100g": 1.83, "calcium_100g": 50.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 2.0, "vitamin_b12_100g": 1.11, "folate_100g": 44.0,
        "default_serving_g": 50.0, "serving_unit": "large egg",
        "source": "USDA", "source_id": "01129", "image_url": "",
    },
    {
        "food_name": "White Rice (cooked)",
        "calories_100g": 130.0, "protein_100g": 2.7, "carbs_100g": 28.2,
        "fat_100g": 0.3, "fiber_100g": 0.4,
        "iron_100g": 0.2, "calcium_100g": 10.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 2.0,
        "default_serving_g": 186.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "20045", "image_url": "",
    },
    {
        "food_name": "Oatmeal (cooked)",
        "calories_100g": 68.0, "protein_100g": 2.4, "carbs_100g": 12.0,
        "fat_100g": 1.4, "fiber_100g": 1.7,
        "iron_100g": 1.1, "calcium_100g": 20.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 4.0,
        "default_serving_g": 234.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "08120", "image_url": "",
    },
    {
        "food_name": "Whole Milk",
        "calories_100g": 61.0, "protein_100g": 3.2, "carbs_100g": 4.8,
        "fat_100g": 3.3, "fiber_100g": 0.0,
        "iron_100g": 0.03, "calcium_100g": 120.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 1.2, "vitamin_b12_100g": 0.45, "folate_100g": 5.0,
        "default_serving_g": 244.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "01077", "image_url": "",
    },
    {
        "food_name": "Salmon (cooked)",
        "calories_100g": 208.0, "protein_100g": 20.4, "carbs_100g": 0.0,
        "fat_100g": 13.4, "fiber_100g": 0.0,
        "iron_100g": 0.5, "calcium_100g": 12.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 14.2, "vitamin_b12_100g": 3.18, "folate_100g": 25.0,
        "default_serving_g": 100.0, "serving_unit": "g",
        "source": "USDA", "source_id": "15236", "image_url": "",
    },
    {
        "food_name": "Broccoli (raw)",
        "calories_100g": 34.0, "protein_100g": 2.8, "carbs_100g": 6.6,
        "fat_100g": 0.4, "fiber_100g": 2.6,
        "iron_100g": 0.73, "calcium_100g": 47.0, "vitamin_c_100g": 89.2,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 63.0,
        "default_serving_g": 91.0, "serving_unit": "cup chopped",
        "source": "USDA", "source_id": "11090", "image_url": "",
    },
    {
        "food_name": "Almonds",
        "calories_100g": 579.0, "protein_100g": 21.2, "carbs_100g": 21.6,
        "fat_100g": 49.9, "fiber_100g": 12.5,
        "iron_100g": 3.71, "calcium_100g": 269.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 50.0,
        "default_serving_g": 28.0, "serving_unit": "oz (28 g)",
        "source": "USDA", "source_id": "12061", "image_url": "",
    },
    {
        "food_name": "Lentils (cooked)",
        "calories_100g": 116.0, "protein_100g": 9.0, "carbs_100g": 20.1,
        "fat_100g": 0.4, "fiber_100g": 7.9,
        "iron_100g": 3.33, "calcium_100g": 19.0, "vitamin_c_100g": 1.5,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 181.0,
        "default_serving_g": 198.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "16070", "image_url": "",
    },
    {
        "food_name": "Spinach (raw)",
        "calories_100g": 23.0, "protein_100g": 2.9, "carbs_100g": 3.6,
        "fat_100g": 0.4, "fiber_100g": 2.2,
        "iron_100g": 2.71, "calcium_100g": 99.0, "vitamin_c_100g": 28.1,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 194.0,
        "default_serving_g": 30.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "11457", "image_url": "",
    },
    {
        "food_name": "Greek Yogurt (plain, full-fat)",
        "calories_100g": 97.0, "protein_100g": 9.0, "carbs_100g": 3.6,
        "fat_100g": 5.0, "fiber_100g": 0.0,
        "iron_100g": 0.08, "calcium_100g": 110.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.75, "folate_100g": 7.0,
        "default_serving_g": 227.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "01256", "image_url": "",
    },
    {
        "food_name": "Sweet Potato (baked)",
        "calories_100g": 90.0, "protein_100g": 2.0, "carbs_100g": 20.7,
        "fat_100g": 0.1, "fiber_100g": 3.3,
        "iron_100g": 0.69, "calcium_100g": 38.0, "vitamin_c_100g": 19.6,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 6.0,
        "default_serving_g": 200.0, "serving_unit": "medium",
        "source": "USDA", "source_id": "11508", "image_url": "",
    },
    {
        "food_name": "Cheddar Cheese",
        "calories_100g": 402.0, "protein_100g": 25.0, "carbs_100g": 1.3,
        "fat_100g": 33.1, "fiber_100g": 0.0,
        "iron_100g": 0.14, "calcium_100g": 721.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.3, "vitamin_b12_100g": 0.83, "folate_100g": 18.0,
        "default_serving_g": 28.0, "serving_unit": "oz (28 g)",
        "source": "USDA", "source_id": "01009", "image_url": "",
    },
]


class NutritionService:
    @staticmethod
    async def search_food(query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for food items using Open Food Facts API.
        Returns normalized nutritional data per 100g including vitamins D, B12, and folate.
        Falls back to curated USDA reference data if the external API returns no match or is unreachable.
        """
        results: List[Dict[str, Any]] = []
        clean_query = query.strip()
        if not clean_query:
            return results

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.get(
                    "https://world.openfoodfacts.org/cgi/search.pl",
                    params={
                        "search_terms": clean_query,
                        "search_simple": 1,
                        "action": "process",
                        "json": 1,
                        "page_size": min(limit * 3, 50),  # fetch more to filter empties
                    },
                    headers={"User-Agent": "NutriWise - Nutrition Intelligence/1.0"},
                )

                if response.status_code == 200:
                    data = response.json()
                    products = data.get("products", [])
                    for item in products:
                        name = item.get("product_name") or item.get("generic_name")
                        if not name or not name.strip():
                            continue

                        nutriments = item.get("nutriments", {})

                        # Energy
                        kcal = nutriments.get("energy-kcal_100g")
                        if kcal is None:
                            energy_kj = nutriments.get("energy_100g")
                            kcal = float(energy_kj) / 4.184 if energy_kj is not None else 0.0
                        else:
                            kcal = float(kcal)

                        protein = float(nutriments.get("proteins_100g") or 0.0)
                        carbs = float(nutriments.get("carbohydrates_100g") or 0.0)
                        fat = float(nutriments.get("fat_100g") or 0.0)
                        fiber = float(nutriments.get("fiber_100g") or 0.0)

                        # Minerals (may be in g or mg from OFF)
                        iron_raw = nutriments.get("iron_100g") or nutriments.get("iron_value")
                        iron_mg = _to_mg(float(iron_raw)) if iron_raw is not None else 0.0

                        calc_raw = nutriments.get("calcium_100g") or nutriments.get("calcium_value")
                        calc_mg = _to_mg(float(calc_raw)) if calc_raw is not None else 0.0

                        # Vitamins
                        vit_c_raw = nutriments.get("vitamin-c_100g") or nutriments.get("vitamin-c_value")
                        vit_c_mg = _to_mg(float(vit_c_raw)) if vit_c_raw is not None else 0.0

                        vit_d_raw = nutriments.get("vitamin-d_100g") or nutriments.get("vitamin-d_value")
                        vit_d_mcg = _to_mcg(float(vit_d_raw)) if vit_d_raw is not None else 0.0

                        vit_b12_raw = nutriments.get("vitamin-b12_100g") or nutriments.get("vitamin-b12_value")
                        vit_b12_mcg = _to_mcg(float(vit_b12_raw)) if vit_b12_raw is not None else 0.0

                        folate_raw = nutriments.get("folates_100g") or nutriments.get("vitamin-b9_100g") or nutriments.get("folate_100g")
                        folate_mcg = _to_mcg(float(folate_raw)) if folate_raw is not None else 0.0

                        img = item.get("image_front_small_url") or item.get("image_url") or ""
                        source_id = item.get("code") or item.get("id") or ""

                        results.append({
                            "food_name": name.strip(),
                            "calories_100g": round(max(0.0, kcal), 1),
                            "protein_100g": round(max(0.0, protein), 1),
                            "carbs_100g": round(max(0.0, carbs), 1),
                            "fat_100g": round(max(0.0, fat), 1),
                            "fiber_100g": round(max(0.0, fiber), 1),
                            "iron_100g": max(0.0, iron_mg or 0.0),
                            "calcium_100g": max(0.0, calc_mg or 0.0),
                            "vitamin_c_100g": max(0.0, vit_c_mg or 0.0),
                            "vitamin_d_100g": max(0.0, vit_d_mcg or 0.0),
                            "vitamin_b12_100g": max(0.0, vit_b12_mcg or 0.0),
                            "folate_100g": max(0.0, folate_mcg or 0.0),
                            "default_serving_g": 100.0,
                            "serving_unit": "g",
                            "source": "openfoodfacts",
                            "source_id": str(source_id),
                            "image_url": img,
                        })

                        if len(results) >= limit:
                            break
        except Exception:
            # Network failure — fall through to local fallback
            pass

        # Supplement with curated USDA reference foods when needed
        if len(results) < limit:
            q_lower = clean_query.lower()
            q_words = set(q_lower.split())
            for food in _FALLBACK_FOODS:
                name_lower = food["food_name"].lower()
                # Match if any query word appears in the food name (bidirectional partial match)
                if any(w in name_lower for w in q_words) or q_lower in name_lower:
                    # Avoid duplicating names already returned from API
                    if not any(r["food_name"].lower() == food["food_name"].lower() for r in results):
                        results.append(food)
                if len(results) >= limit:
                    break

        return results[:limit]
