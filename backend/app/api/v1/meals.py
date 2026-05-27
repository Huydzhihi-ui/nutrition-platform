"""Meal logging + dashboard.

Endpoints are thin HTTP adapters; business logic sits in `MealService`.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.meal_log import DailyGoal, MealLog, MealType
from app.models.user import UserProfile
from app.schemas.dashboard import (
    DailyHealthScoreOut, HealthScoreComponent,
    DayBreakdown, Highlight, HighlightsOut,
    MealTypeBreakdown, TimeRangeDashboardOut,
)
from app.schemas.meal import DashboardOut, MealLogCreate, MealLogOut
from app.services.meal_service import MealService
from app.services.nutrition_standards import GramRange, adult_macro_gram_ranges

router = APIRouter()

_FOOD_VISION_TIMEOUT = 120.0  # HF Spaces free tier can take ~60 s to wake


@router.post("/analyze-image")
async def analyze_food_image(
    current: CurrentUser,
    file: UploadFile = File(..., description="Ảnh món ăn (JPEG/PNG/WEBP)"),
    goal: str = Form(default="Giảm cân", description="Mục tiêu dinh dưỡng"),
):
    """Proxy ảnh sang Food Vision AI để nhận diện món ăn và ước tính dinh dưỡng.

    Returns upstream JSON as-is (food_items, macros, advice).
    """
    content_type = file.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "File phải là ảnh (JPEG, PNG, WEBP…)",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "File ảnh rỗng.")

    base_url = settings.FOOD_VISION_URL.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=_FOOD_VISION_TIMEOUT) as client:
            r = await client.post(
                f"{base_url}/analyze",
                data={"goal": goal},
                files={"file": (file.filename or "image.jpg", image_bytes, content_type)},
            )
    except httpx.TimeoutException:
        raise HTTPException(
            status.HTTP_504_GATEWAY_TIMEOUT,
            "Dịch vụ nhận diện ảnh không phản hồi (timeout). Thử lại sau.",
        )
    except httpx.HTTPError as e:
        logger.warning(f"FoodVision network error: {e}")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Không thể kết nối đến dịch vụ nhận diện ảnh.",
        )

    if r.status_code >= 400:
        logger.warning(f"FoodVision HTTP {r.status_code}: {r.text[:300]}")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"Dịch vụ nhận diện ảnh trả về lỗi (HTTP {r.status_code}).",
        )

    try:
        return r.json()
    except Exception:
        logger.warning(f"FoodVision response is not valid JSON: {r.text[:200]}")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Dịch vụ nhận diện ảnh trả về dữ liệu không hợp lệ.",
        )


def _today() -> date:
    return datetime.now(timezone.utc).date()


@router.post("", response_model=MealLogOut, status_code=status.HTTP_201_CREATED)
async def log_meal(
    payload: MealLogCreate,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    service = MealService(db)
    return await service.log_meal(current, payload)


@router.get("", response_model=list[MealLogOut])
async def list_meals(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    log_date: date | None = Query(None, description="Default today"),
):
    """Backwards-compat: list meals của 1 ngày (default today)."""
    target = log_date or _today()
    rows = (await db.execute(
        select(MealLog)
        .where(MealLog.user_id == current.id, MealLog.log_date == target)
        .order_by(MealLog.logged_at)
    )).scalars().all()
    return rows


from pydantic import BaseModel, ConfigDict


class PagedMealsOut(BaseModel):
    items: list[MealLogOut]
    total: int
    page: int
    size: int
    pages: int


@router.get("/history", response_model=PagedMealsOut)
async def meal_history(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
):
    """Toàn bộ lịch sử ăn uống của user, paginated."""
    total = (await db.execute(
        select(func.count(MealLog.id)).where(MealLog.user_id == current.id)
    )).scalar_one()

    rows = (await db.execute(
        select(MealLog).where(MealLog.user_id == current.id)
        .order_by(MealLog.logged_at.desc())
        .offset((page - 1) * size).limit(size)
    )).scalars().all()

    return PagedMealsOut(
        items=rows, total=total, page=page, size=size,
        pages=(total + size - 1) // size,
    )


@router.delete("/{meal_log_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_meal(
    meal_log_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    log = (await db.execute(
        select(MealLog).where(MealLog.id == meal_log_id, MealLog.user_id == current.id)
    )).scalar_one_or_none()
    if not log:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meal log not found")
    await db.delete(log)
    await db.commit()


# ----- Dashboard (legacy + new) -----

@router.get("/dashboard", response_model=DashboardOut)
async def dashboard_today(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    log_date: date | None = Query(None),
):
    """Legacy single-day dashboard (kept for backwards compat)."""
    target = log_date or _today()
    rows = (await db.execute(
        select(MealLog).where(MealLog.user_id == current.id, MealLog.log_date == target)
    )).scalars().all()

    consumed = sum(r.calories for r in rows)
    macros = {
        "protein": round(sum(r.protein_g for r in rows), 1),
        "fat": round(sum(r.fat_g for r in rows), 1),
        "net_carbs": round(sum(r.net_carbs_g for r in rows), 1),
    }
    by_meal: dict[str, float] = {m.value: 0.0 for m in MealType}
    for r in rows:
        by_meal[r.meal_type.value] += r.calories

    target_cal = await _resolve_target_cal(db, current.id, target)

    return DashboardOut(
        date=target,
        target_cal=target_cal,
        consumed_cal=round(consumed, 1),
        remaining_cal=round(target_cal - consumed, 1) if target_cal is not None else None,
        macros=macros,
        by_meal={k: round(v, 1) for k, v in by_meal.items()},
        log_count=len(rows),
    )


@router.get("/dashboard/range", response_model=TimeRangeDashboardOut)
async def dashboard_range(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    period: str = Query("week", pattern="^(today|week|month|year)$"),
):
    """Apple Health-style dashboard with day-by-day breakdown.

    Returns:
      - today's snapshot (calories + macros + breakdown by meal_type)
      - daily array for the period (one entry per day, including zero-days)
      - period totals + averages
    """
    end = _today()
    if period == "today":
        start = end
    elif period == "week":
        start = end - timedelta(days=6)
    elif period == "year":
        start = end - timedelta(days=364)
    else:  # month
        start = end - timedelta(days=29)

    # Fetch all meal_logs in range
    rows = (await db.execute(
        select(MealLog).where(
            MealLog.user_id == current.id,
            MealLog.log_date.between(start, end),
        ).order_by(MealLog.log_date)
    )).scalars().all()

    # Group by date
    by_date: dict[date, list[MealLog]] = {}
    for r in rows:
        by_date.setdefault(r.log_date, []).append(r)

    # Build full daily array (zero-fill missing days)
    # For period=year: aggregate to 12 monthly buckets instead of 365 daily entries
    daily: list[DayBreakdown] = []
    if period == "year":
        from collections import defaultdict
        bucket: dict[tuple[int, int], list[MealLog]] = defaultdict(list)
        for r in rows:
            bucket[(r.log_date.year, r.log_date.month)].append(r)
        # Generate 12 month buckets ending at end month
        cur = start
        seen: set[tuple[int, int]] = set()
        while cur <= end:
            ym = (cur.year, cur.month)
            if ym in seen:
                cur += timedelta(days=1); continue
            seen.add(ym)
            month_rows = bucket.get(ym, [])
            daily.append(DayBreakdown(
                date=cur.replace(day=1),
                calories=round(sum(r.calories for r in month_rows), 1),
                protein_g=round(sum(r.protein_g for r in month_rows), 1),
                fat_g=round(sum(r.fat_g for r in month_rows), 1),
                net_carbs_g=round(sum(r.net_carbs_g for r in month_rows), 1),
                log_count=len(month_rows),
            ))
            cur += timedelta(days=1)
    else:
        cur = start
        while cur <= end:
            day_rows = by_date.get(cur, [])
            daily.append(DayBreakdown(
                date=cur,
                calories=round(sum(r.calories for r in day_rows), 1),
                protein_g=round(sum(r.protein_g for r in day_rows), 1),
                fat_g=round(sum(r.fat_g for r in day_rows), 1),
                net_carbs_g=round(sum(r.net_carbs_g for r in day_rows), 1),
                log_count=len(day_rows),
            ))
            cur += timedelta(days=1)

    # Today snapshot (last entry in daily)
    today_data = daily[-1] if daily else DayBreakdown(
        date=end, calories=0, protein_g=0, fat_g=0, net_carbs_g=0, log_count=0,
    )

    # By-meal-type for today
    today_rows = by_date.get(end, [])
    bm_agg: dict[str, dict[str, float]] = {}
    for r in today_rows:
        b = bm_agg.setdefault(r.meal_type.value, {"calories": 0.0, "count": 0})
        b["calories"] += r.calories
        b["count"] += 1
    by_meal_today = [
        MealTypeBreakdown(meal_type=k, calories=round(v["calories"], 1), count=int(v["count"]))
        for k, v in bm_agg.items()
    ]

    # Targets + averages
    target_cal = await _resolve_target_cal(db, current.id, end)
    days_logged = sum(1 for d in daily if d.log_count > 0)
    total_cal = sum(d.calories for d in daily)
    avg_cal = round(total_cal / max(1, days_logged), 1) if days_logged else 0.0

    return TimeRangeDashboardOut(
        period=period,
        start_date=start, end_date=end,
        target_cal=target_cal,
        today_calories=today_data.calories,
        today_protein_g=today_data.protein_g,
        today_fat_g=today_data.fat_g,
        today_net_carbs_g=today_data.net_carbs_g,
        today_remaining=round(target_cal - today_data.calories, 1) if target_cal is not None else None,
        today_log_count=today_data.log_count,
        total_calories=round(total_cal, 1),
        avg_daily_calories=avg_cal,
        days_logged=days_logged,
        daily=daily,
        by_meal_today=by_meal_today,
    )


@router.get("/highlights", response_model=HighlightsOut)
async def highlights(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Best/worst/streak achievements for the user."""
    today = _today()
    today_rows = (await db.execute(
        select(MealLog).where(MealLog.user_id == current.id, MealLog.log_date == today)
    )).scalars().all()

    # Streak: count consecutive days with log_count > 0 ending at today
    streak = 0
    cursor = today
    while True:
        count = (await db.execute(
            select(func.count()).select_from(MealLog).where(
                MealLog.user_id == current.id, MealLog.log_date == cursor,
            )
        )).scalar_one()
        if count > 0:
            streak += 1
            cursor -= timedelta(days=1)
        else:
            break

    # Best NutriScore today (lowest letter A=best)
    grades = [r.ai_nutriscore for r in today_rows if r.ai_nutriscore in ("A","B","C","D","E")]
    best_grade = min(grades) if grades else None
    best_meal = next(
        (r.food_name_snapshot for r in today_rows if r.ai_nutriscore == best_grade),
        None,
    ) if best_grade else None

    # Highest cal meal today
    highest = max(today_rows, key=lambda r: r.calories) if today_rows else None

    # Build highlights
    items: list[Highlight] = []
    if streak >= 3:
        items.append(Highlight(
            icon="🔥", title=f"{streak}-day streak!",
            description="Keep going to build the habit.",
            kind="achievement",
        ))
    if best_grade in ("A", "B"):
        items.append(Highlight(
            icon="⭐", title=f"NutriScore {best_grade} today",
            description=f"Best choice: {best_meal[:40] if best_meal else '—'}",
            kind="achievement",
        ))
    if highest and highest.calories > 800:
        items.append(Highlight(
            icon="⚠️", title="High-calorie meal logged",
            description=f"{highest.food_name_snapshot[:40]}: {highest.calories:.0f} kcal",
            kind="warning",
        ))
    target_cal = await _resolve_target_cal(db, current.id, today)
    consumed = sum(r.calories for r in today_rows)
    if target_cal is not None and consumed > target_cal * 1.1:
        items.append(Highlight(
            icon="🚨", title="Over daily target",
            description=f"Consumed {consumed:.0f} / {target_cal:.0f} kcal",
            kind="warning",
        ))
    elif target_cal is not None and consumed > 0 and consumed < target_cal * 0.5:
        items.append(Highlight(
            icon="🍴", title="Under-eating today",
            description=f"Only {consumed:.0f} / {target_cal:.0f} kcal so far",
            kind="info",
        ))
    if not items:
        items.append(Highlight(
            icon="📊", title="No highlights yet",
            description="Log a few meals to see insights.",
            kind="info",
        ))

    return HighlightsOut(
        streak_days=streak,
        best_nutriscore_today=best_grade,
        highest_cal_meal_today=highest.food_name_snapshot if highest else None,
        items=items,
    )


@router.get("/health-score", response_model=DailyHealthScoreOut)
async def health_score_today(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    log_date: date | None = Query(None, description="Default today"),
):
    """Product tracking score derived from logged meals and the user's goal."""
    target_date = log_date or _today()
    rows = (await db.execute(
        select(MealLog).where(
            MealLog.user_id == current.id,
            MealLog.log_date == target_date,
        )
    )).scalars().all()
    target_cal = await _resolve_target_cal(db, current.id, target_date)
    if target_cal is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Chưa đủ dữ liệu hồ sơ để tính điểm theo dõi có mục tiêu calo.",
        )

    consumed = sum(r.calories for r in rows)
    protein = sum(r.protein_g for r in rows)
    fat = sum(r.fat_g for r in rows)
    carbs = sum(r.net_carbs_g for r in rows)
    meal_types = {r.meal_type.value for r in rows}
    allergy_alert_count = sum(1 for r in rows if r.allergy_alert)

    calorie_score = _calorie_score(consumed, target_cal)
    macro_score = _macro_score(protein, fat, carbs, target_cal)
    log_score = round(15.0 * len(meal_types) / len(MealType), 1) if rows else 0.0

    safety_score = max(0.0, 10.0 - allergy_alert_count * 5.0) if rows else 0.0

    raw_total = calorie_score + macro_score + log_score + safety_score
    total = round(raw_total / 80.0 * 100)
    components = [
        HealthScoreComponent(
            key="calories",
            label="Bám mục tiêu calo",
            score=calorie_score,
            max_score=30,
            detail=f"{consumed:.0f}/{target_cal:.0f} kcal hôm nay",
        ),
        HealthScoreComponent(
            key="macros",
            label="Đối chiếu macro",
            score=macro_score,
            max_score=25,
            detail=f"P {protein:.0f}g · C {carbs:.0f}g · F {fat:.0f}g",
        ),
        HealthScoreComponent(
            key="logging",
            label="Độ phủ nhật ký",
            score=log_score,
            max_score=15,
            detail=f"Đã ghi {len(meal_types)}/4 nhóm bữa trong ngày",
        ),
        HealthScoreComponent(
            key="allergy_safety",
            label="Lọc cảnh báo dị ứng",
            score=round(safety_score, 1),
            max_score=10,
            detail=(
                "Không có cảnh báo dị ứng"
                if rows and allergy_alert_count == 0
                else f"{allergy_alert_count} cảnh báo dị ứng"
                if rows else "Chưa có bữa ăn để kiểm tra"
            ),
        ),
    ]
    return DailyHealthScoreOut(
        date=target_date,
        score=max(0, min(100, total)),
        label=_health_score_label(total),
        target_cal=round(target_cal, 1),
        consumed_cal=round(consumed, 1),
        log_count=len(rows),
        allergy_alert_count=allergy_alert_count,
        components=components,
    )


# ----- Helpers -----

async def _resolve_target_cal(db: AsyncSession, user_id: int, target_date: date) -> float | None:
    """Daily user override > controlled profile target > no target."""
    daily = (await db.execute(
        select(DailyGoal).where(DailyGoal.user_id == user_id, DailyGoal.date == target_date)
    )).scalar_one_or_none()
    if daily:
        return daily.target_cal
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    return float(profile.target_cal) if profile and profile.target_cal else None


def _ratio_closeness(value: float, target: float) -> float:
    if value <= 0 or target <= 0:
        return 0.0
    ratio = value / target
    if ratio <= 1:
        return min(1.0, ratio)
    return max(0.0, 1.0 - (ratio - 1.0) / 0.5)


def _calorie_score(consumed: float, target_cal: float) -> float:
    return round(30.0 * _ratio_closeness(consumed, target_cal), 1)


def _range_closeness(value: float, target_range: GramRange) -> float:
    if value <= 0 or target_range.minimum <= 0 or target_range.maximum <= 0:
        return 0.0
    if target_range.minimum <= value <= target_range.maximum:
        return 1.0
    boundary = target_range.minimum if value < target_range.minimum else target_range.maximum
    return _ratio_closeness(value, boundary)


def _macro_score(protein: float, fat: float, carbs: float, target_cal: float) -> float:
    ranges = adult_macro_gram_ranges(target_cal)
    measured_ranges = (
        (protein, ranges["protein"]),
        (carbs, ranges["carbs"]),
        (fat, ranges["fat"]),
    )
    return round(25.0 * sum(_range_closeness(value, target_range) for value, target_range in measured_ranges) / 3, 1)


def _health_score_label(score: float) -> str:
    if score >= 85:
        return "Theo dõi cao"
    if score >= 70:
        return "Theo dõi ổn"
    if score >= 50:
        return "Cần bổ sung"
    if score > 0:
        return "Dữ liệu còn lệch"
    return "Chưa có dữ liệu"
