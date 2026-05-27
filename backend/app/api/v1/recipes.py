"""Recipe endpoints — CRUD + log-as-meal + AI suggest (proxy ml-worker)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.schemas.meal import MealLogOut
from app.schemas.recipe import (
    AISuggestIn, AISuggestOut, LogRecipeIn,
    RecipeCreate, RecipeListOut, RecipeOut,
)
from app.services.ml_client import MLClient
from app.services.recipe_service import RecipeService

router = APIRouter()


@router.post("", response_model=RecipeOut, status_code=status.HTTP_201_CREATED)
async def create_recipe(
    payload: RecipeCreate,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Build a recipe with auto-summed macros from ingredients."""
    recipe = await RecipeService(db).create_recipe(current, payload)
    return recipe


@router.get("", response_model=list[RecipeListOut])
async def list_recipes(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all recipes (templates) the user has saved."""
    return await RecipeService(db).list_recipes(current)


@router.get("/{recipe_id}", response_model=RecipeOut)
async def get_recipe(
    recipe_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await RecipeService(db).get_recipe(current, recipe_id)


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(
    recipe_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await RecipeService(db).delete_recipe(current, recipe_id)


@router.post("/{recipe_id}/log", response_model=MealLogOut, status_code=status.HTTP_201_CREATED)
async def log_recipe_as_meal(
    recipe_id: int,
    payload: LogRecipeIn,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Convert a saved recipe into a MealLog entry for today (or specified date)."""
    return await RecipeService(db).log_recipe_as_meal(current, recipe_id, payload)


@router.post("/ai-suggest", response_model=AISuggestOut)
async def ai_suggest_ingredients(
    payload: AISuggestIn,
    current: CurrentUser,
):
    """Ask Gemini (via ml-worker) to suggest typical ingredients for a Vietnamese dish."""
    async with MLClient() as ml:
        result = await ml.suggest_recipe(payload.dish_name)
    if result is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "ML Worker chưa sẵn sàng hoặc Gemini lỗi.",
        )
    return result
