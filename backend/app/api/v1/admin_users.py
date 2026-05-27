"""Admin: list users + promote/demote role + view activity."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import AdminUser
from app.models.meal_log import MealLog
from app.models.user import User, UserRole

router = APIRouter()


class UserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str | None
    role: UserRole
    is_active: bool
    created_at: str  # serialized
    meal_log_count: int = 0
    last_log_date: str | None = None


class RolePatch(BaseModel):
    role: UserRole


@router.get("/users", response_model=list[UserListItem])
async def list_users(
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """All users + activity counters (meal_logs count + last log date)."""
    # Subquery: meal_log activity per user
    activity_q = (
        select(
            MealLog.user_id,
            func.count(MealLog.id).label("cnt"),
            func.max(MealLog.log_date).label("last_log"),
        ).group_by(MealLog.user_id).subquery()
    )

    rows = (await db.execute(
        select(
            User, activity_q.c.cnt, activity_q.c.last_log,
        ).outerjoin(activity_q, activity_q.c.user_id == User.id)
        .order_by(User.created_at.desc())
    )).all()

    return [
        UserListItem(
            id=u.id, email=u.email, full_name=u.full_name,
            role=u.role, is_active=u.is_active,
            created_at=u.created_at.isoformat(),
            meal_log_count=int(cnt or 0),
            last_log_date=last_log.isoformat() if last_log else None,
        )
        for (u, cnt, last_log) in rows
    ]


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: int,
    payload: RolePatch,
    current: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Promote or demote a user's role.

    Safety: prevent admin from demoting themselves (avoid lockout).
    """
    if user_id == current.id and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Không thể tự đổi role chính mình. Nhờ admin khác đổi.",
        )

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    user.role = payload.role
    await db.commit()
    return {"id": user.id, "email": user.email, "role": user.role}


@router.patch("/users/{user_id}/active")
async def toggle_user_active(
    user_id: int,
    payload: dict,
    current: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Enable/disable a user account."""
    if user_id == current.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự disable chính mình")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    user.is_active = bool(payload.get("is_active", True))
    await db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Permanently delete a user account and related owned data."""
    if user_id == current.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự xoá chính mình")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    await db.delete(user)
    await db.commit()
