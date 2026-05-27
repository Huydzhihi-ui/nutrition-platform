"""Recipe business logic.

Public surface: 4 methods on RecipeService(db).
  - create_recipe(user, payload)         → Recipe with auto-summed macros
  - list_recipes(user)                   → user's templates
  - get_recipe(user, recipe_id)          → single recipe + ingredients
  - log_recipe_as_meal(user, recipe, meal_type, multiplier) → MealLog
  - delete_recipe(user, recipe_id)
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.allergens import check_allergen_conflict, format_alert
from app.models.food import Food
from app.models.meal_log import MealLog, MealType
from app.models.recipe import Recipe, RecipeIngredient, RecipeSource
from app.models.user import User, UserProfile
from app.schemas.recipe import LogRecipeIn, RecipeCreate, RecipeIngredientIn


def _today() -> date:
    return datetime.now(timezone.utc).date()


class RecipeService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    async def create_recipe(self, user: User, payload: RecipeCreate) -> Recipe:
        """Build recipe + ingredients atomically, auto-sum macros."""
        recipe = Recipe(
            user_id=user.id,
            name=payload.name,
            description=payload.description,
            source=payload.source,
            is_template=payload.is_template,
        )
        # Build ingredients with snapshot macros
        totals = {"cal": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0, "grams": 0.0}
        for ing_in in payload.ingredients:
            ing = await self._build_ingredient(ing_in)
            recipe.ingredients.append(ing)
            totals["cal"] += ing.calories_snapshot
            totals["protein"] += ing.protein_g_snapshot
            totals["fat"] += ing.fat_g_snapshot
            totals["carbs"] += ing.net_carbs_snapshot
            totals["grams"] += ing.grams

        recipe.total_calories = round(totals["cal"], 2)
        recipe.total_protein_g = round(totals["protein"], 2)
        recipe.total_fat_g = round(totals["fat"], 2)
        recipe.total_net_carbs_g = round(totals["carbs"], 2)
        recipe.total_grams = round(totals["grams"], 2)

        self.db.add(recipe)
        await self.db.commit()
        await self.db.refresh(recipe, attribute_names=["ingredients"])
        logger.info(f"Recipe created: user={user.id} '{recipe.name}' ({recipe.total_calories:.0f} cal)")
        return recipe

    async def list_recipes(self, user: User) -> list[Recipe]:
        rows = (await self.db.execute(
            select(Recipe).where(Recipe.user_id == user.id).order_by(Recipe.updated_at.desc())
        )).scalars().all()
        return list(rows)

    async def get_recipe(self, user: User, recipe_id: int) -> Recipe:
        recipe = (await self.db.execute(
            select(Recipe)
            .options(selectinload(Recipe.ingredients))
            .where(Recipe.id == recipe_id, Recipe.user_id == user.id)
        )).scalar_one_or_none()
        if not recipe:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Recipe not found")
        return recipe

    async def delete_recipe(self, user: User, recipe_id: int) -> None:
        recipe = await self.get_recipe(user, recipe_id)
        await self.db.delete(recipe)
        await self.db.commit()

    async def log_recipe_as_meal(
        self, user: User, recipe_id: int, payload: LogRecipeIn,
    ) -> MealLog:
        """Create a MealLog entry from a saved recipe."""
        recipe = await self.get_recipe(user, recipe_id)
        m = payload.serving_multiplier

        log_date_obj: date
        if payload.log_date:
            log_date_obj = datetime.fromisoformat(payload.log_date).date()
        else:
            log_date_obj = _today()

        log = MealLog(
            user_id=user.id,
            food_id=None,
            custom_food_id=None,
            food_name_snapshot=f"📖 {recipe.name}" + (f" (×{m})" if m != 1.0 else ""),
            meal_type=MealType(payload.meal_type),
            serving_grams=recipe.total_grams * m,
            calories=recipe.total_calories * m,
            protein_g=recipe.total_protein_g * m,
            fat_g=recipe.total_fat_g * m,
            net_carbs_g=recipe.total_net_carbs_g * m,
            log_date=log_date_obj,
        )

        # Allergy check across all ingredients
        profile = (await self.db.execute(
            select(UserProfile).where(UserProfile.user_id == user.id)
        )).scalar_one_or_none()
        if profile and profile.allergies:
            unsafe = await self._check_recipe_allergens(recipe, profile.allergies)
            if unsafe:
                log.allergy_alert = format_alert(unsafe)

        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _build_ingredient(self, ing_in: RecipeIngredientIn) -> RecipeIngredient:
        """Look up food (if food_id) and snapshot macros at the requested gram amount.

        Strategy:
          - If food_id provided: fetch from DB, scale per-100g macros to `grams`
          - Else: trust user-provided calories/protein/fat/net_carbs as-is
                  (they apply to `grams` directly, not per 100g)
        """
        cal = protein = fat = carbs = 0.0

        if ing_in.food_id is not None:
            food = (await self.db.execute(
                select(Food).where(Food.id == ing_in.food_id)
            )).scalar_one_or_none()
            if food is not None:
                ratio = ing_in.grams / 100.0
                cal = (food.calories or 0) * ratio
                protein = (food.protein_g or 0) * ratio
                fat = (food.fat_g or 0) * ratio
                fiber = (food.fiber_g or 0) * ratio
                carbs = max(0.0, (food.carbs_g or 0) * ratio - fiber)

        # User-provided overrides take priority (free text or correction)
        if ing_in.calories is not None: cal = ing_in.calories
        if ing_in.protein_g is not None: protein = ing_in.protein_g
        if ing_in.fat_g is not None: fat = ing_in.fat_g
        if ing_in.net_carbs_g is not None: carbs = ing_in.net_carbs_g

        return RecipeIngredient(
            food_id=ing_in.food_id,
            ingredient_name=ing_in.ingredient_name,
            grams=ing_in.grams,
            calories_snapshot=round(cal, 2),
            protein_g_snapshot=round(protein, 2),
            fat_g_snapshot=round(fat, 2),
            net_carbs_snapshot=round(carbs, 2),
        )

    async def _check_recipe_allergens(self, recipe: Recipe, allergies: list[str]):
        """Walk ingredients, check each linked Food for allergens."""
        food_ids = [i.food_id for i in recipe.ingredients if i.food_id]
        if not food_ids:
            return None
        foods = (await self.db.execute(
            select(Food).where(Food.id.in_(food_ids))
        )).scalars().all()
        for f in foods:
            conflict = check_allergen_conflict(f, allergies)
            if conflict is not None:
                return conflict
        return None
