"""
Recipes Router.
Provides endpoints to search recipes and fetch step-by-step preparation instructions.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from app.services.recipe_service import search_recipes, get_recipe_by_id, LOCAL_RECIPES

router = APIRouter(prefix="/recipes", tags=["Recipes"])


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/api/recipes", response_model=List[Dict[str, Any]])
async def list_recipes(
    q: Optional[str] = Query(None, description="Search term for recipes"),
    nutrient: Optional[str] = Query(None, description="Target nutrient e.g. iron, vitamin_d"),
):
    """Search recipes by name, cuisine, or targeted deficiency nutrient."""
    query = q.strip() if q else ""
    if not query and not nutrient:
        return LOCAL_RECIPES
    return await search_recipes(query=query or nutrient or "healthy", target_nutrient=nutrient)


@router.get("/{recipe_id}", response_model=Dict[str, Any])
@router.get("/api/recipes/{recipe_id}", response_model=Dict[str, Any])
async def get_recipe_details(recipe_id: str):
    """Retrieve full preparation instructions and ingredient lists for a recipe."""
    recipe = await get_recipe_by_id(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe

