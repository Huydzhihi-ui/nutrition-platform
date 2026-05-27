"""Food search, detail, and user ratings. Uses pg_trgm for fuzzy match."""
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.food import Food
from app.models.food_rating import FoodRating
from app.models.meal_log import MealLog
from app.schemas.food import (
    AutocompleteItem,
    FoodOut,
    FoodRatingCreate,
    FoodRatingOut,
    FoodSearchResponse,
    TopRatedFoodOut,
)

router = APIRouter()


def _num(value: float | None) -> float:
    return float(value or 0)


def _net_carbs(food: Food) -> float:
    return max(0.0, _num(food.carbs_g) - _num(food.fiber_g))


@router.get("/autocomplete", response_model=list[AutocompleteItem])
async def autocomplete_foods(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(..., min_length=1, description="Partial food name (VI, EN, or no-diacritics alias)"),
    limit: int = Query(10, ge=1, le=20),
):
    """Ranked autocomplete: exact food_name > prefix > contains in any name column."""
    q_lower = q.lower()
    rank = case(
        (func.lower(Food.food_name) == q_lower, 4),
        (func.lower(Food.food_name).like(q_lower + "%"), 3),
        (Food.food_name.ilike(f"%{q}%"), 2),
        else_=1,
    )
    stmt = (
        select(Food.id, Food.food_name, Food.food_name_en, Food.calories, Food.food_type)
        .where(
            or_(
                Food.food_name.ilike(f"%{q}%"),
                Food.food_name_vi.ilike(f"%{q}%"),
                Food.food_name_en.ilike(f"%{q}%"),
                Food.search_aliases.ilike(f"%{q}%"),
            )
        )
        .order_by(rank.desc(), Food.food_name)
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [AutocompleteItem(id=r.id, food_name=r.food_name, food_name_en=r.food_name_en,
                             calories=r.calories, food_type=r.food_type) for r in rows]


@router.get("", response_model=FoodSearchResponse)
async def search_foods(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(None, description="Fuzzy search on Vietnamese name, English name, and aliases"),
    food_type: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    stmt = select(Food)
    if q:
        q_lower = q.lower()
        rank = case(
            (func.lower(Food.food_name) == q_lower, 4),
            (func.lower(Food.food_name).like(q_lower + "%"), 3),
            (Food.food_name.ilike(f"%{q}%"), 2),
            else_=1,
        )
        stmt = stmt.where(
            or_(
                Food.food_name.ilike(f"%{q}%"),
                Food.food_name_vi.ilike(f"%{q}%"),
                Food.food_name_en.ilike(f"%{q}%"),
                Food.search_aliases.ilike(f"%{q}%"),
            )
        )
        stmt = stmt.order_by(rank.desc(), Food.food_name)
    else:
        stmt = stmt.order_by(Food.food_name)
    if food_type:
        stmt = stmt.where(Food.food_type == food_type)

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().all()
    return FoodSearchResponse(items=rows, total=total, page=page, size=size)


@router.post("/ratings", response_model=FoodRatingOut, status_code=status.HTTP_201_CREATED)
async def rate_food(
    payload: FoodRatingCreate,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Save or update a user's food rating.

    Ratings can attach to a concrete meal log, a master food row, or a manual
    food snapshot. Meal-log ratings are one-per-user-per-log so users can edit
    their rating without creating duplicates.
    """
    if payload.meal_log_id is None and payload.food_id is None and not payload.food_name:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Provide meal_log_id, food_id, or food_name to rate a food.",
        )

    meal_log: MealLog | None = None
    food: Food | None = None
    if payload.meal_log_id is not None:
        meal_log = (await db.execute(
            select(MealLog).where(
                MealLog.id == payload.meal_log_id,
                MealLog.user_id == current.id,
            )
        )).scalar_one_or_none()
        if not meal_log:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Meal log not found")
        if meal_log.food_id is not None:
            food = (await db.execute(select(Food).where(Food.id == meal_log.food_id))).scalar_one_or_none()
    elif payload.food_id is not None:
        food = (await db.execute(select(Food).where(Food.id == payload.food_id))).scalar_one_or_none()
        if not food:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Food not found")

    if meal_log:
        food_id = meal_log.food_id
        food_name = meal_log.food_name_snapshot
        calories = meal_log.calories
        protein_g = meal_log.protein_g
        fat_g = meal_log.fat_g
        net_carbs_g = meal_log.net_carbs_g
    elif food:
        food_id = food.id
        food_name = food.food_name
        calories = _num(food.calories)
        protein_g = _num(food.protein_g)
        fat_g = _num(food.fat_g)
        net_carbs_g = _net_carbs(food)
    else:
        food_id = None
        food_name = (payload.food_name or "").strip()
        calories = _num(payload.calories)
        protein_g = _num(payload.protein_g)
        fat_g = _num(payload.fat_g)
        net_carbs_g = _num(payload.net_carbs_g)

    if not food_name:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Food name is required")

    rating: FoodRating | None = None
    if payload.meal_log_id is not None:
        rating = (await db.execute(
            select(FoodRating).where(
                FoodRating.user_id == current.id,
                FoodRating.meal_log_id == payload.meal_log_id,
            )
        )).scalar_one_or_none()

    if rating is None:
        rating = FoodRating(user_id=current.id)
        db.add(rating)

    rating.food_id = food_id
    rating.meal_log_id = payload.meal_log_id
    rating.food_name_snapshot = food_name
    rating.calories = calories
    rating.protein_g = protein_g
    rating.fat_g = fat_g
    rating.net_carbs_g = net_carbs_g
    rating.rating = payload.rating
    rating.note = payload.note.strip() if payload.note else None
    rating.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(rating)
    return rating


@router.get("/ratings/top", response_model=list[TopRatedFoodOut])
async def top_rated_foods(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    period: str = Query("week", pattern="^(week|month)$"),
    limit: int = Query(10, ge=1, le=50),
):
    """Top foods by average rating in the last 7 or 30 days."""
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=7 if period == "week" else 30)
    group_key = func.coalesce(cast(FoodRating.food_id, String), func.lower(FoodRating.food_name_snapshot))
    stmt = (
        select(
            func.max(FoodRating.food_id).label("food_id"),
            func.min(FoodRating.food_name_snapshot).label("food_name"),
            func.avg(FoodRating.calories).label("calories"),
            func.avg(FoodRating.protein_g).label("protein_g"),
            func.avg(FoodRating.fat_g).label("fat_g"),
            func.avg(FoodRating.net_carbs_g).label("net_carbs_g"),
            func.avg(FoodRating.rating).label("avg_rating"),
            func.count(FoodRating.id).label("rating_count"),
            func.max(FoodRating.created_at).label("latest_rating_at"),
        )
        .where(FoodRating.created_at >= since)
        .group_by(group_key)
        .order_by(func.avg(FoodRating.rating).desc(), func.count(FoodRating.id).desc(), func.max(FoodRating.created_at).desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [
        TopRatedFoodOut(
            food_id=r.food_id,
            food_name=r.food_name,
            calories=round(float(r.calories or 0), 1),
            protein_g=round(float(r.protein_g or 0), 1),
            fat_g=round(float(r.fat_g or 0), 1),
            net_carbs_g=round(float(r.net_carbs_g or 0), 1),
            avg_rating=round(float(r.avg_rating or 0), 2),
            rating_count=int(r.rating_count or 0),
            latest_rating_at=r.latest_rating_at,
        )
        for r in rows
    ]


@router.get("/{food_id}", response_model=FoodOut)
async def get_food(
    food_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    food = (await db.execute(select(Food).where(Food.id == food_id))).scalar_one_or_none()
    if not food:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Food not found")
    return food
