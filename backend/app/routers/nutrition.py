"""Nutrition integration router."""

from fastapi import APIRouter, Depends, Query, HTTPException
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.nutrition_service import NutritionService
from app.auth import get_current_user
from app.models.user import User

router = APIRouter(prefix="/api/nutrition", tags=["Nutrition Integration"])


class NutritionSearchResult(BaseModel):
    food_item_id: Optional[int] = None
    food_name: str
    calories_100g: float
    protein_100g: float
    carbs_100g: float
    fat_100g: float
    fiber_100g: float
    vitamin_a_100g: Optional[float] = 0.0
    iron_100g: Optional[float] = 0.0
    calcium_100g: Optional[float] = 0.0
    vitamin_c_100g: Optional[float] = 0.0
    vitamin_d_100g: Optional[float] = 0.0
    vitamin_b12_100g: Optional[float] = 0.0
    folate_100g: Optional[float] = 0.0
    magnesium_100g: Optional[float] = 0.0
    zinc_100g: Optional[float] = 0.0
    vitamin_b6_100g: Optional[float] = 0.0
    default_serving_g: float
    serving_unit: Optional[str] = "g"
    source: Optional[str] = None
    source_id: Optional[str] = None
    image_url: str = ""


@router.get("/search", response_model=List[NutritionSearchResult])
async def search_nutrition(
    query: str = Query(..., min_length=1, max_length=100),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Search the nutrition database (persistent PostgreSQL food_items cache,
    USDA FoodData Central API, and curated USDA fallback) for food items.
    Returns normalized nutritional data per 100g.
    """
    try:
        results = await NutritionService.search_food(query, limit, db=db)
        return results
    except Exception as e:
        # Gracefully handle API failures
        raise HTTPException(
            status_code=503,
            detail="External nutrition service is currently unavailable. Please enter food manually."
        )
