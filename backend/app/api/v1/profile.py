"""User profile sub-endpoints: daily-goals override.

Other personal data (BMR/TDEE/allergies) lives in /users/me/profile.
"""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.meal_log import DailyGoal

router = APIRouter()


class DailyGoalIn(BaseModel):
    date: date
    target_cal: float = Field(gt=0, lt=10000)


class DailyGoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    date: date
    target_cal: float


@router.get("/me/daily-goals", response_model=list[DailyGoalOut])
async def list_daily_goals(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """All custom daily-goal overrides for the user."""
    rows = (await db.execute(
        select(DailyGoal).where(DailyGoal.user_id == current.id).order_by(DailyGoal.date.desc())
    )).scalars().all()
    return rows


@router.put("/me/daily-goals", response_model=DailyGoalOut)
async def upsert_daily_goal(
    payload: DailyGoalIn,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Set/override target calories for a specific date.

    If a goal exists for that date, update it; otherwise create.
    """
    existing = (await db.execute(
        select(DailyGoal).where(
            DailyGoal.user_id == current.id, DailyGoal.date == payload.date,
        )
    )).scalar_one_or_none()

    if existing:
        existing.target_cal = payload.target_cal
        await db.commit()
        await db.refresh(existing)
        return existing

    goal = DailyGoal(user_id=current.id, date=payload.date, target_cal=payload.target_cal)
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    return goal


@router.delete("/me/daily-goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_daily_goal(
    goal_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    goal = (await db.execute(
        select(DailyGoal).where(DailyGoal.id == goal_id, DailyGoal.user_id == current.id)
    )).scalar_one_or_none()
    if not goal:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Daily goal not found")
    await db.delete(goal)
    await db.commit()



# ============================================================================
# Weight Logs
# ============================================================================
from datetime import datetime, timezone
from app.models.meal_log import WeightLog


class WeightLogIn(BaseModel):
    weight_kg: float = Field(gt=0, lt=500)
    logged_at: datetime | None = None  # nullable → server uses now()


class WeightLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    weight_kg: float
    logged_at: datetime


@router.get("/me/weights", response_model=list[WeightLogOut])
async def list_weights(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """All weight log entries (oldest first for chart consumption)."""
    rows = (await db.execute(
        select(WeightLog).where(WeightLog.user_id == current.id).order_by(WeightLog.logged_at)
    )).scalars().all()
    return rows


@router.post("/me/weights", response_model=WeightLogOut, status_code=status.HTTP_201_CREATED)
async def add_weight(
    payload: WeightLogIn,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    log = WeightLog(
        user_id=current.id,
        weight_kg=payload.weight_kg,
        logged_at=payload.logged_at or datetime.now(timezone.utc),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


@router.delete("/me/weights/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_weight(
    log_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    log = (await db.execute(
        select(WeightLog).where(WeightLog.id == log_id, WeightLog.user_id == current.id)
    )).scalar_one_or_none()
    if not log:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Weight log not found")
    await db.delete(log)
    await db.commit()
