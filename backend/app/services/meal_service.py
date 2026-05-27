"""Business logic for meal logging - separated from HTTP handler.

The deepened module: caller only needs to know `log_meal(payload)`.
Behind the seam: food lookup + allergy check + AI NutriScore + persistence
all happen in one place. If we later add "meal photo recognition" or
"daily streak update", they go HERE not in the endpoint.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.allergens import check_allergen_conflict, format_alert
from app.models.food import Food
from app.models.meal_log import MealLog
from app.models.user import User, UserProfile
from app.schemas.meal import MealLogCreate
from app.services.ml_client import MLClient


def _today() -> date:
    return datetime.now(timezone.utc).date()


class MealService:
    """All meal-logging business logic.

    Constructor takes its dependencies explicitly (DB session + ML client)
    to keep the seam testable: tests can pass a fake ml_client and an
    in-memory session without going through HTTP.
    """

    def __init__(self, db: AsyncSession, ml_client: MLClient | None = None) -> None:
        self.db = db
        self.ml = ml_client  # may be None in tests; will be lazy-created if needed

    # ------------------------------------------------------------------
    # Public surface — single deep method
    # ------------------------------------------------------------------

    async def log_meal(self, user: User, payload: MealLogCreate) -> MealLog:
        """Create a meal log, enriched with allergy alert and AI NutriScore.

        Steps (atomic transaction):
          1. Look up Food (if food_id present)
          2. Look up UserProfile (for allergies)
          3. Build MealLog with snapshot fields from payload
          4. Add allergy alert if Food trips any user allergen
          5. Ask ml-worker for NutriScore (best-effort)
          6. Persist + return
        """
        food = await self._fetch_food(payload.food_id)
        profile = await self._fetch_profile(user.id)

        log = self._build_base_log(user.id, payload)
        self._apply_allergy_alert(log, food, profile)
        await self._apply_ai_nutriscore(log, food)

        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log

    # ------------------------------------------------------------------
    # Internal seams — small focused steps
    # ------------------------------------------------------------------

    async def _fetch_food(self, food_id: int | None) -> Food | None:
        if not food_id:
            return None
        return (
            await self.db.execute(select(Food).where(Food.id == food_id))
        ).scalar_one_or_none()

    async def _fetch_profile(self, user_id: int) -> UserProfile | None:
        return (
            await self.db.execute(
                select(UserProfile).where(UserProfile.user_id == user_id)
            )
        ).scalar_one_or_none()

    def _build_base_log(self, user_id: int, payload: MealLogCreate) -> MealLog:
        return MealLog(
            user_id=user_id,
            food_id=payload.food_id,
            custom_food_id=payload.custom_food_id,
            food_name_snapshot=payload.food_name,
            meal_type=payload.meal_type,
            serving_grams=payload.serving_grams,
            calories=payload.calories,
            protein_g=payload.protein_g,
            fat_g=payload.fat_g,
            net_carbs_g=payload.net_carbs_g,
            log_date=payload.log_date or _today(),
        )

    def _apply_allergy_alert(
        self, log: MealLog, food: Food | None, profile: UserProfile | None,
    ) -> None:
        if not (food and profile and profile.allergies):
            return
        conflict = check_allergen_conflict(food, profile.allergies)
        if conflict is not None:
            log.allergy_alert = format_alert(conflict)

    async def _apply_ai_nutriscore(self, log: MealLog, food: Food | None) -> None:
        """Best-effort NutriScore enrichment via ml-worker.

        If ml-worker is unreachable or model untrained, leave field as None.
        """
        if food is None:
            return
        macros = {
            "calories": food.calories or 0,
            "protein_g": food.protein_g or 0,
            "fat_g": food.fat_g or 0,
            "carbs_g": food.carbs_g or 0,
            "sugar_g": food.sugar_g or 0,
            "saturated_fat_g": food.saturated_fat_g or 0,
            "sodium_mg": food.sodium_mg or 0,
            "fiber_g": food.fiber_g or 0,
        }
        if self.ml is not None:
            pred = await self.ml.predict_nutriscore(macros)
        else:
            async with MLClient() as ml:
                pred = await ml.predict_nutriscore(macros)

        if pred is not None:
            log.ai_nutriscore = pred.grade
            logger.debug(f"AI NutriScore for {food.food_name[:40]}: {pred.grade} (conf={pred.confidence})")
