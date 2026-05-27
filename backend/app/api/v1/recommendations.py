"""Recommendation endpoints — proxy to ml-worker, inject user's allergies from profile."""
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.food import Food
from app.models.weekly_menu import SavedWeeklyMenu
from app.models.user import UserProfile
from app.schemas.ml_response import (
    SavedWeeklyMenuOut, SavedWeeklyMenuSummary,
    HealthyResult, SwapResult,
    WeeklyDayPlan, WeeklyMealSlot, WeeklyMenuOut,
)
from app.services.ml_client import MLClient

router = APIRouter()


async def _user_allergies(user_id: int, db: AsyncSession) -> list[str]:
    profile = (await db.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    )).scalar_one_or_none()
    return profile.allergies if profile else []


@router.get("/swap", response_model=SwapResult)
async def smart_swap(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    food_name: str | None = Query(None, description="Tên món gốc (EN hoặc VI). Dùng food_id để chính xác hơn."),
    food_id: int | None = Query(None, description="ID món ăn từ /foods search. Ưu tiên hơn food_name."),
    top_k: int = Query(3, ge=1, le=10),
):
    """Find similar food in same cluster, allergen-safe based on user profile.

    Accepts food_id (preferred, exact match) or food_name (text ranking).
    At least one of food_name or food_id must be provided.
    """
    if food_id is None and (not food_name or not food_name.strip()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Cần cung cấp food_id hoặc food_name để tìm món thay thế.",
        )

    # If food_id provided, verify it exists and get the canonical name
    resolved_name: str | None = food_name
    if food_id is not None:
        food_row = (await db.execute(
            select(Food.food_name).where(Food.id == food_id)
        )).scalar_one_or_none()
        if food_row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Không tìm thấy food với id={food_id}.")
        resolved_name = food_row  # use canonical name from DB

    allergies = await _user_allergies(current.id, db)
    async with MLClient() as ml:
        result = await ml.smart_swap(resolved_name, allergies, top_k, food_id=food_id)

    if result is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "ML Worker đang khởi động hoặc chưa sẵn sàng. Vui lòng thử lại sau 30 giây.",
        )
    return result


_DAY_LABELS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
_MEAL_RATIOS = [
    ("breakfast", 0.25),
    ("lunch",     0.35),
    ("dinner",    0.30),
    ("snack",     0.10),
]


@router.get("/weekly-menu", response_model=WeeklyMenuOut)
async def weekly_menu(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: date | None = Query(None, description="Ngày bắt đầu tuần (ISO). Mặc định: hôm nay."),
    foods_per_slot: int = Query(2, ge=1, le=4, description="Số món gợi ý mỗi bữa."),
):
    """Generate a personalised 7-day meal plan.

    Fetches healthy food pools for each meal type from ML worker, then rotates
    them across days so each day gets different suggestions.
    """
    profile = (await db.execute(
        select(UserProfile).where(UserProfile.user_id == current.id)
    )).scalar_one_or_none()

    if not profile or not profile.target_cal:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Chưa đủ dữ liệu hồ sơ để tạo thực đơn theo mục tiêu calo.",
        )
    target_cal = float(profile.target_cal)
    allergies: list[str] = profile.allergies if profile else []

    week_start = start_date or date.today()
    days_count = 7
    # ML worker caps top_k at 10; we fetch the max then rotate across days
    top_k = 10

    meal_pools: dict[str, list] = {}
    total_blocked = 0

    async with MLClient() as ml:
        for meal_type, ratio in _MEAL_RATIOS:
            result = await ml.healthy_recommend(
                max_cal=target_cal * ratio,
                allergies=allergies,
                top_k=top_k,
            )
            if result is None:
                raise HTTPException(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "ML Worker đang khởi động hoặc chưa sẵn sàng. Vui lòng thử lại sau 30 giây.",
                )
            total_blocked += result.blocked_unsafe_count
            meal_pools[meal_type] = result.recommendations

    days: list[WeeklyDayPlan] = []
    for i in range(days_count):
        current_date = week_start + timedelta(days=i)
        meals: list[WeeklyMealSlot] = []
        for meal_type, ratio in _MEAL_RATIOS:
            pool = meal_pools[meal_type]
            # Rotate through the pool so each day gets a different slice
            if pool:
                start = (i * foods_per_slot) % len(pool)
                # Wrap-around slice using double-concat
                extended = pool + pool
                foods = extended[start: start + foods_per_slot]
            else:
                foods = []
            meals.append(WeeklyMealSlot(
                meal_type=meal_type,
                cal_budget=round(target_cal * ratio, 1),
                foods=foods,
            ))
        days.append(WeeklyDayPlan(
            day_index=i,
            day_label=_DAY_LABELS[i],
            date=current_date.isoformat(),
            meals=meals,
        ))

    return WeeklyMenuOut(
        week_start=week_start.isoformat(),
        target_cal=target_cal,
        days=days,
        blocked_unsafe_count=total_blocked,
    )


def _saved_weekly_menu_out(saved: SavedWeeklyMenu) -> SavedWeeklyMenuOut:
    return SavedWeeklyMenuOut(
        id=saved.id,
        week_start=saved.week_start.isoformat(),
        target_cal=saved.target_cal,
        blocked_unsafe_count=saved.blocked_unsafe_count,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
        menu=WeeklyMenuOut.model_validate(saved.menu_snapshot),
    )


@router.post("/weekly-menu/saved", response_model=SavedWeeklyMenuOut, status_code=status.HTTP_201_CREATED)
async def save_weekly_menu(
    payload: WeeklyMenuOut,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Persist a user-approved weekly menu snapshot."""
    if len(payload.days) != 7:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Thực đơn lưu phải có đủ 7 ngày.")
    try:
        week_start = date.fromisoformat(payload.week_start)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "week_start không hợp lệ.")

    saved = SavedWeeklyMenu(
        user_id=current.id,
        week_start=week_start,
        target_cal=payload.target_cal,
        blocked_unsafe_count=payload.blocked_unsafe_count,
        menu_snapshot=payload.model_dump(mode="json"),
    )
    db.add(saved)
    await db.commit()
    await db.refresh(saved)
    return _saved_weekly_menu_out(saved)


@router.get("/weekly-menu/saved", response_model=list[SavedWeeklyMenuSummary])
async def list_saved_weekly_menus(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(24, ge=1, le=100),
):
    """List saved weekly menu history newest first."""
    rows = (await db.execute(
        select(SavedWeeklyMenu)
        .where(SavedWeeklyMenu.user_id == current.id)
        .order_by(SavedWeeklyMenu.created_at.desc(), SavedWeeklyMenu.id.desc())
        .limit(limit)
    )).scalars().all()
    return [
        SavedWeeklyMenuSummary(
            id=row.id,
            week_start=row.week_start.isoformat(),
            target_cal=row.target_cal,
            blocked_unsafe_count=row.blocked_unsafe_count,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.get("/weekly-menu/saved/{saved_id}", response_model=SavedWeeklyMenuOut)
async def get_saved_weekly_menu(
    saved_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    saved = (await db.execute(
        select(SavedWeeklyMenu).where(
            SavedWeeklyMenu.id == saved_id,
            SavedWeeklyMenu.user_id == current.id,
        )
    )).scalar_one_or_none()
    if not saved:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy thực đơn đã lưu.")
    return _saved_weekly_menu_out(saved)


@router.get("/healthy", response_model=HealthyResult)
async def healthy(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    max_cal: float = Query(500, gt=0, description="Calories budget remaining"),
    top_k: int = Query(3, ge=1, le=10),
):
    """Recommend top-K healthy foods under calorie budget, allergen-safe.

    Filters by user's allergens from profile. Healthy recommendation uses
    full food snapshot and is independent of KMeans training status.
    """
    allergies = await _user_allergies(current.id, db)
    async with MLClient() as ml:
        result = await ml.healthy_recommend(max_cal, allergies, top_k)

    if result is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "ML Worker đang khởi động hoặc chưa sẵn sàng. Vui lòng thử lại sau 30 giây.",
        )
    return result
