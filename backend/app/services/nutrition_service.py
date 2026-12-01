"""Nutrition service — USDA FoodData Central + OpenFoodFacts integration with persistent food_items caching and local USDA fallback."""

import time
import httpx
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models.food_item import FoodItem

# In-memory query cache with TTL (15 minutes)
_CACHE: Dict[str, Dict[str, Any]] = {}
_CACHE_TTL_SECONDS = 900

OPENFOODFACTS_SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"

# Curated USDA-reference baseline used when external APIs are unavailable or rate-limited
_FALLBACK_FOODS: List[Dict[str, Any]] = [
    {
        "food_name": "Apple (raw)",
        "calories_100g": 52.0, "protein_100g": 0.3, "carbs_100g": 13.8,
        "fat_100g": 0.2, "fiber_100g": 2.4, "vitamin_a_100g": 3.0,
        "iron_100g": 0.12, "calcium_100g": 6.0, "vitamin_c_100g": 4.6,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 3.0,
        "magnesium_100g": 5.0, "zinc_100g": 0.04, "vitamin_b6_100g": 0.041,
        "default_serving_g": 182.0, "serving_unit": "medium apple",
        "source": "USDA", "source_id": "09003", "image_url": "",
    },
    {
        "food_name": "Banana (raw)",
        "calories_100g": 89.0, "protein_100g": 1.1, "carbs_100g": 22.8,
        "fat_100g": 0.3, "fiber_100g": 2.6, "vitamin_a_100g": 3.0,
        "iron_100g": 0.26, "calcium_100g": 5.0, "vitamin_c_100g": 8.7,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 20.0,
        "magnesium_100g": 27.0, "zinc_100g": 0.15, "vitamin_b6_100g": 0.367,
        "default_serving_g": 118.0, "serving_unit": "medium banana",
        "source": "USDA", "source_id": "09040", "image_url": "",
    },
    {
        "food_name": "Chicken Breast (cooked)",
        "calories_100g": 165.0, "protein_100g": 31.0, "carbs_100g": 0.0,
        "fat_100g": 3.6, "fiber_100g": 0.0, "vitamin_a_100g": 6.0,
        "iron_100g": 1.04, "calcium_100g": 15.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.1, "vitamin_b12_100g": 0.34, "folate_100g": 4.0,
        "magnesium_100g": 29.0, "zinc_100g": 1.0, "vitamin_b6_100g": 0.6,
        "default_serving_g": 100.0, "serving_unit": "g",
        "source": "USDA", "source_id": "05064", "image_url": "",
    },
    {
        "food_name": "Egg (whole, boiled)",
        "calories_100g": 155.0, "protein_100g": 12.6, "carbs_100g": 1.1,
        "fat_100g": 10.6, "fiber_100g": 0.0, "vitamin_a_100g": 149.0,
        "iron_100g": 1.83, "calcium_100g": 50.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 2.0, "vitamin_b12_100g": 1.11, "folate_100g": 44.0,
        "magnesium_100g": 10.0, "zinc_100g": 1.05, "vitamin_b6_100g": 0.121,
        "default_serving_g": 50.0, "serving_unit": "large egg",
        "source": "USDA", "source_id": "01129", "image_url": "",
    },
    {
        "food_name": "White Rice (cooked)",
        "calories_100g": 130.0, "protein_100g": 2.7, "carbs_100g": 28.2,
        "fat_100g": 0.3, "fiber_100g": 0.4, "vitamin_a_100g": 0.0,
        "iron_100g": 0.2, "calcium_100g": 10.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 2.0,
        "magnesium_100g": 12.0, "zinc_100g": 0.49, "vitamin_b6_100g": 0.093,
        "default_serving_g": 186.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "20045", "image_url": "",
    },
    {
        "food_name": "Oatmeal (cooked)",
        "calories_100g": 68.0, "protein_100g": 2.4, "carbs_100g": 12.0,
        "fat_100g": 1.4, "fiber_100g": 1.7, "vitamin_a_100g": 0.0,
        "iron_100g": 1.1, "calcium_100g": 20.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 4.0,
        "magnesium_100g": 27.0, "zinc_100g": 1.0, "vitamin_b6_100g": 0.005,
        "default_serving_g": 234.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "08120", "image_url": "",
    },
    {
        "food_name": "Whole Milk",
        "calories_100g": 61.0, "protein_100g": 3.2, "carbs_100g": 4.8,
        "fat_100g": 3.3, "fiber_100g": 0.0, "vitamin_a_100g": 46.0,
        "iron_100g": 0.03, "calcium_100g": 120.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 1.2, "vitamin_b12_100g": 0.45, "folate_100g": 5.0,
        "magnesium_100g": 10.0, "zinc_100g": 0.37, "vitamin_b6_100g": 0.036,
        "default_serving_g": 244.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "01077", "image_url": "",
    },
    {
        "food_name": "Salmon (cooked)",
        "calories_100g": 208.0, "protein_100g": 20.4, "carbs_100g": 0.0,
        "fat_100g": 13.4, "fiber_100g": 0.0, "vitamin_a_100g": 12.0,
        "iron_100g": 0.5, "calcium_100g": 12.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 14.2, "vitamin_b12_100g": 3.18, "folate_100g": 25.0,
        "magnesium_100g": 29.0, "zinc_100g": 0.64, "vitamin_b6_100g": 0.64,
        "default_serving_g": 100.0, "serving_unit": "g",
        "source": "USDA", "source_id": "15236", "image_url": "",
    },
    {
        "food_name": "Broccoli (raw)",
        "calories_100g": 34.0, "protein_100g": 2.8, "carbs_100g": 6.6,
        "fat_100g": 0.4, "fiber_100g": 2.6, "vitamin_a_100g": 31.0,
        "iron_100g": 0.73, "calcium_100g": 47.0, "vitamin_c_100g": 89.2,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 63.0,
        "magnesium_100g": 21.0, "zinc_100g": 0.41, "vitamin_b6_100g": 0.175,
        "default_serving_g": 91.0, "serving_unit": "cup chopped",
        "source": "USDA", "source_id": "11090", "image_url": "",
    },
    {
        "food_name": "Almonds",
        "calories_100g": 579.0, "protein_100g": 21.2, "carbs_100g": 21.6,
        "fat_100g": 49.9, "fiber_100g": 12.5, "vitamin_a_100g": 0.0,
        "iron_100g": 3.71, "calcium_100g": 269.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 50.0,
        "magnesium_100g": 270.0, "zinc_100g": 3.12, "vitamin_b6_100g": 0.137,
        "default_serving_g": 28.0, "serving_unit": "oz (28 g)",
        "source": "USDA", "source_id": "12061", "image_url": "",
    },
    {
        "food_name": "Lentils (cooked)",
        "calories_100g": 116.0, "protein_100g": 9.0, "carbs_100g": 20.1,
        "fat_100g": 0.4, "fiber_100g": 7.9, "vitamin_a_100g": 0.0,
        "iron_100g": 3.33, "calcium_100g": 19.0, "vitamin_c_100g": 1.5,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 181.0,
        "magnesium_100g": 36.0, "zinc_100g": 1.27, "vitamin_b6_100g": 0.178,
        "default_serving_g": 198.0, "serving_unit": "cup cooked",
        "source": "USDA", "source_id": "16070", "image_url": "",
    },
    {
        "food_name": "Spinach (raw)",
        "calories_100g": 23.0, "protein_100g": 2.9, "carbs_100g": 3.6,
        "fat_100g": 0.4, "fiber_100g": 2.2, "vitamin_a_100g": 469.0,
        "iron_100g": 2.71, "calcium_100g": 99.0, "vitamin_c_100g": 28.1,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 194.0,
        "magnesium_100g": 79.0, "zinc_100g": 0.53, "vitamin_b6_100g": 0.195,
        "default_serving_g": 30.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "11457", "image_url": "",
    },
    {
        "food_name": "Greek Yogurt (plain, full-fat)",
        "calories_100g": 97.0, "protein_100g": 9.0, "carbs_100g": 3.6,
        "fat_100g": 5.0, "fiber_100g": 0.0, "vitamin_a_100g": 0.0,
        "iron_100g": 0.08, "calcium_100g": 110.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.75, "folate_100g": 7.0,
        "magnesium_100g": 11.0, "zinc_100g": 0.52, "vitamin_b6_100g": 0.063,
        "default_serving_g": 227.0, "serving_unit": "cup",
        "source": "USDA", "source_id": "01256", "image_url": "",
    },
    {
        "food_name": "Sweet Potato (baked)",
        "calories_100g": 90.0, "protein_100g": 2.0, "carbs_100g": 20.7,
        "fat_100g": 0.1, "fiber_100g": 3.3, "vitamin_a_100g": 961.0,
        "iron_100g": 0.69, "calcium_100g": 38.0, "vitamin_c_100g": 19.6,
        "vitamin_d_100g": 0.0, "vitamin_b12_100g": 0.0, "folate_100g": 6.0,
        "magnesium_100g": 27.0, "zinc_100g": 0.32, "vitamin_b6_100g": 0.286,
        "default_serving_g": 200.0, "serving_unit": "medium",
        "source": "USDA", "source_id": "11508", "image_url": "",
    },
    {
        "food_name": "Cheddar Cheese",
        "calories_100g": 402.0, "protein_100g": 25.0, "carbs_100g": 1.3,
        "fat_100g": 33.1, "fiber_100g": 0.0, "vitamin_a_100g": 265.0,
        "iron_100g": 0.14, "calcium_100g": 721.0, "vitamin_c_100g": 0.0,
        "vitamin_d_100g": 0.3, "vitamin_b12_100g": 0.83, "folate_100g": 18.0,
        "magnesium_100g": 28.0, "zinc_100g": 3.11, "vitamin_b6_100g": 0.074,
        "default_serving_g": 28.0, "serving_unit": "oz (28 g)",
        "source": "USDA", "source_id": "01009", "image_url": "",
    },
]


def _extract_usda_nutrients(food: Dict[str, Any]) -> Dict[str, float]:
    """Normalize USDA FoodData Central nutrient list into per-100g values."""
    by_id: Dict[int, float] = {}
    for n in food.get("foodNutrients", []):
        nid = n.get("nutrientId")
        val = n.get("value")
        if nid is not None and val is not None:
            try:
                by_id[int(nid)] = max(0.0, float(val))
            except (TypeError, ValueError):
                pass

    vit_a = by_id.get(1106)
    if vit_a is None and 1104 in by_id:
        vit_a = round(by_id[1104] * 0.3, 3)

    vit_d = by_id.get(1114)
    if vit_d is None and 1110 in by_id:
        vit_d = round(by_id[1110] * 0.025, 3)

    folate = by_id.get(1177)
    if folate is None:
        folate = by_id.get(1190, 0.0)

    return {
        "calories_100g": round(by_id.get(1008, 0.0), 1),
        "protein_100g": round(by_id.get(1003, 0.0), 1),
        "carbs_100g": round(by_id.get(1005, 0.0), 1),
        "fat_100g": round(by_id.get(1004, 0.0), 1),
        "fiber_100g": round(by_id.get(1079, 0.0), 1),
        "vitamin_a_100g": round(vit_a or 0.0, 3),
        "vitamin_c_100g": round(by_id.get(1162, 0.0), 3),
        "vitamin_d_100g": round(vit_d or 0.0, 3),
        "vitamin_b12_100g": round(by_id.get(1178, 0.0), 3),
        "folate_100g": round(folate or 0.0, 3),
        "calcium_100g": round(by_id.get(1087, 0.0), 3),
        "iron_100g": round(by_id.get(1089, 0.0), 3),
        "magnesium_100g": round(by_id.get(1090, 0.0), 3),
        "zinc_100g": round(by_id.get(1095, 0.0), 3),
        "vitamin_b6_100g": round(by_id.get(1175, 0.0), 3),
    }


def _off_to_mg(nutriments: Dict[str, Any], key: str) -> float:
    """Extract an OpenFoodFacts nutriment value converted to milligrams per 100g."""
    val = nutriments.get(f"{key}_100g")
    if val is None:
        return 0.0
    try:
        num = max(0.0, float(val))
    except (TypeError, ValueError):
        return 0.0
    unit = str(nutriments.get(f"{key}_unit") or "g").lower().strip()
    if unit == "g":
        return round(num * 1000.0, 3)
    if unit in ("mcg", "ug", "µg"):
        return round(num * 0.001, 3)
    return round(num, 3)


def _off_to_mcg(nutriments: Dict[str, Any], key: str) -> float:
    """Extract an OpenFoodFacts nutriment value converted to micrograms per 100g."""
    val = nutriments.get(f"{key}_100g")
    if val is None:
        return 0.0
    try:
        num = max(0.0, float(val))
    except (TypeError, ValueError):
        return 0.0
    unit = str(nutriments.get(f"{key}_unit") or "g").lower().strip()
    if unit == "g":
        return round(num * 1_000_000.0, 3)
    if unit == "mg":
        return round(num * 1000.0, 3)
    return round(num, 3)


def _extract_off_nutrients(product: Dict[str, Any]) -> Dict[str, float]:
    """Normalize an OpenFoodFacts product dictionary into per-100g values."""
    nut = product.get("nutriments") or {}
    kcal = nut.get("energy-kcal_100g")
    if kcal is None and nut.get("energy_100g") is not None:
        try:
            kcal = float(nut["energy_100g"]) / 4.184
        except (TypeError, ValueError):
            kcal = 0.0
    return {
        "calories_100g": round(max(0.0, float(kcal or 0.0)), 1),
        "protein_100g": round(max(0.0, float(nut.get("proteins_100g") or 0.0)), 1),
        "carbs_100g": round(max(0.0, float(nut.get("carbohydrates_100g") or 0.0)), 1),
        "fat_100g": round(max(0.0, float(nut.get("fat_100g") or 0.0)), 1),
        "fiber_100g": round(max(0.0, float(nut.get("fiber_100g") or 0.0)), 1),
        "vitamin_a_100g": _off_to_mcg(nut, "vitamin-a"),
        "vitamin_c_100g": _off_to_mg(nut, "vitamin-c"),
        "vitamin_d_100g": _off_to_mcg(nut, "vitamin-d"),
        "vitamin_b12_100g": _off_to_mcg(nut, "vitamin-b12"),
        "folate_100g": _off_to_mcg(nut, "vitamin-b9"),
        "calcium_100g": _off_to_mg(nut, "calcium"),
        "iron_100g": _off_to_mg(nut, "iron"),
        "magnesium_100g": _off_to_mg(nut, "magnesium"),
        "zinc_100g": _off_to_mg(nut, "zinc"),
        "vitamin_b6_100g": _off_to_mg(nut, "vitamin-b6"),
    }


class NutritionService:
    @staticmethod
    def _food_item_to_dict(item: FoodItem) -> Dict[str, Any]:
        return {
            "food_item_id": item.id,
            "food_name": item.name,
            "calories_100g": item.calories,
            "protein_100g": item.protein_g,
            "carbs_100g": item.carbs_g,
            "fat_100g": item.fat_g,
            "fiber_100g": item.fiber_g,
            "vitamin_a_100g": item.vitamin_a_mcg,
            "iron_100g": item.iron_mg,
            "calcium_100g": item.calcium_mg,
            "vitamin_c_100g": item.vitamin_c_mg,
            "vitamin_d_100g": item.vitamin_d_mcg,
            "vitamin_b12_100g": item.vitamin_b12_mcg,
            "folate_100g": item.folate_mcg,
            "magnesium_100g": float(getattr(item, "magnesium_mg", 0.0) or 0.0),
            "zinc_100g": float(getattr(item, "zinc_mg", 0.0) or 0.0),
            "vitamin_b6_100g": float(getattr(item, "vitamin_b6_mg", 0.0) or 0.0),
            "default_serving_g": item.serving_size_g,
            "serving_unit": item.serving_unit,
            "source": item.source,
            "source_id": item.source_id,
            "image_url": "",
        }

    @staticmethod
    def _upsert_food_items(db: Session, items: List[Dict[str, Any]]) -> None:
        """Persist normalized USDA or OpenFoodFacts food items into food_items table."""
        if not items:
            return
        try:
            persisted: List[tuple] = []
            for item in items:
                source = str(item.get("source") or "USDA")[:50]
                source_id = str(item.get("source_id") or item.get("food_name", ""))[:100]
                if not source_id:
                    continue
                existing = (
                    db.query(FoodItem)
                    .filter(FoodItem.source == source, FoodItem.source_id == source_id)
                    .first()
                )
                if existing:
                    item["food_item_id"] = existing.id
                    continue
                record = FoodItem(
                    name=str(item["food_name"])[:255],
                    source=source,
                    source_id=source_id,
                    serving_unit=str(item.get("serving_unit") or "g")[:50],
                    serving_size_g=float(item.get("default_serving_g") or 100.0),
                    calories=float(item.get("calories_100g") or 0.0),
                    protein_g=float(item.get("protein_100g") or 0.0),
                    carbs_g=float(item.get("carbs_100g") or 0.0),
                    fat_g=float(item.get("fat_100g") or 0.0),
                    fiber_g=float(item.get("fiber_100g") or 0.0),
                    vitamin_a_mcg=float(item.get("vitamin_a_100g") or 0.0),
                    vitamin_c_mg=float(item.get("vitamin_c_100g") or 0.0),
                    vitamin_d_mcg=float(item.get("vitamin_d_100g") or 0.0),
                    vitamin_b12_mcg=float(item.get("vitamin_b12_100g") or 0.0),
                    folate_mcg=float(item.get("folate_100g") or 0.0),
                    calcium_mg=float(item.get("calcium_100g") or 0.0),
                    iron_mg=float(item.get("iron_100g") or 0.0),
                    magnesium_mg=float(item.get("magnesium_100g") or 0.0),
                    zinc_mg=float(item.get("zinc_100g") or 0.0),
                    vitamin_b6_mg=float(item.get("vitamin_b6_100g") or 0.0),
                )
                db.add(record)
                persisted.append((item, record))
            db.commit()
            for item, record in persisted:
                db.refresh(record)
                item["food_item_id"] = record.id
        except Exception:
            db.rollback()

    @staticmethod
    async def search_food(
        query: str, limit: int = 10, db: Optional[Session] = None
    ) -> List[Dict[str, Any]]:
        """
        Search food_items in PostgreSQL first; if fewer than `limit` matches exist,
        query USDA FoodData Central, fallback to OpenFoodFacts API, and finally
        curated local reference foods, upserting new items into food_items.
        """
        results: List[Dict[str, Any]] = []
        clean_query = query.strip()
        if not clean_query:
            return results

        # 1. Query persistent food_items table first
        if db is not None:
            db_matches = (
                db.query(FoodItem)
                .filter(FoodItem.name.ilike(f"%{clean_query}%"))
                .limit(limit)
                .all()
            )
            for m in db_matches:
                results.append(NutritionService._food_item_to_dict(m))
            if len(results) >= limit:
                return results[:limit]

        cache_key = f"{clean_query.lower()}:{limit}"
        now = time.time()

        if cache_key in _CACHE and not results:
            cached_entry = _CACHE[cache_key]
            if now - cached_entry["timestamp"] < _CACHE_TTL_SECONDS:
                return cached_entry["data"]

        newly_fetched: List[Dict[str, Any]] = []

        # 2. Query USDA FoodData Central search API
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                response = await client.get(
                    settings.USDA_API_URL,
                    params={
                        "api_key": settings.USDA_API_KEY,
                        "query": clean_query,
                        "pageSize": min(limit * 2, 25),
                    },
                )

            if response.status_code == 200:
                data = response.json()
                for food in data.get("foods", []):
                    name = (food.get("description") or "").strip()
                    if not name:
                        continue
                    nutrients = _extract_usda_nutrients(food)
                    serving_size = food.get("servingSize")
                    serving_unit = (food.get("servingSizeUnit") or "g").strip()
                    entry = {
                        "food_name": name,
                        **nutrients,
                        "default_serving_g": float(serving_size) if serving_size else 100.0,
                        "serving_unit": serving_unit or "g",
                        "source": "USDA",
                        "source_id": str(food.get("fdcId") or name),
                        "image_url": "",
                    }
                    if not any(r["food_name"].lower() == name.lower() for r in results):
                        results.append(entry)
                        newly_fetched.append(entry)
                    if len(results) >= limit:
                        break
        except Exception:
            pass

        # 3. OpenFoodFacts fallback search when USDA returns fewer than `limit`
        if len(results) < limit:
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    off_resp = await client.get(
                        OPENFOODFACTS_SEARCH_URL,
                        params={
                            "search_terms": clean_query,
                            "search_simple": 1,
                            "action": "process",
                            "json": 1,
                            "page_size": limit,
                        },
                        headers={"User-Agent": "NutriWise/1.0 (https://nutriwise.local)"},
                    )
                if off_resp.status_code == 200:
                    off_data = off_resp.json()
                    for prod in off_data.get("products", []):
                        name = (prod.get("product_name") or "").strip()
                        if not name:
                            continue
                        nutrients = _extract_off_nutrients(prod)
                        if nutrients["calories_100g"] == 0.0 and nutrients["protein_100g"] == 0.0:
                            continue
                        entry = {
                            "food_name": name,
                            **nutrients,
                            "default_serving_g": 100.0,
                            "serving_unit": "g",
                            "source": "openfoodfacts",
                            "source_id": str(prod.get("code") or name),
                            "image_url": prod.get("image_front_small_url") or "",
                        }
                        if not any(r["food_name"].lower() == name.lower() for r in results):
                            results.append(entry)
                            newly_fetched.append(entry)
                        if len(results) >= limit:
                            break
            except Exception:
                pass

        # 4. Fallback to curated USDA reference foods if external APIs failed or returned too few
        if len(results) < limit:
            q_lower = clean_query.lower()
            q_words = set(q_lower.split())
            for food in _FALLBACK_FOODS:
                name_lower = food["food_name"].lower()
                if any(w in name_lower for w in q_words) or q_lower in name_lower:
                    if not any(r["food_name"].lower() == food["food_name"].lower() for r in results):
                        item_copy = dict(food)
                        results.append(item_copy)
                        newly_fetched.append(item_copy)
                if len(results) >= limit:
                    break

        # 5. Upsert newly fetched items into food_items
        if db is not None and newly_fetched:
            NutritionService._upsert_food_items(db, newly_fetched)

        final_results = results[:limit]
        _CACHE[cache_key] = {"timestamp": now, "data": final_results}
        return final_results
