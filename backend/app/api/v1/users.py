"""User-self endpoints: me, profile (medical data)."""
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.user import UserProfile
from app.schemas.user import ProfileIn, ProfileOut, UserOut
from app.services.medical_engine import compute_all

router = APIRouter()


@router.get("/me", response_model=UserOut)
async def get_me(current: CurrentUser):
    return current


@router.put("/me/profile", response_model=ProfileOut)
async def upsert_profile(
    payload: ProfileIn,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create or update profile; compute controlled adult energy fields."""
    metrics = (
        compute_all(
            payload.weight_kg, payload.height_cm, payload.age,
            payload.gender, payload.activity_level, payload.goal,
        )
        if payload.age >= 18 else
        {"bmr": None, "tdee": None, "target_cal": None}
    )

    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == current.id))
    ).scalar_one_or_none()

    if profile is None:
        profile = UserProfile(user_id=current.id, **payload.model_dump(), **metrics)
        db.add(profile)
    else:
        for k, v in payload.model_dump().items():
            setattr(profile, k, v)
        for k, v in metrics.items():
            setattr(profile, k, v)

    await db.commit()
    await db.refresh(profile)
    return profile


@router.get("/me/profile", response_model=ProfileOut | None)
async def get_profile(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == current.id))
    ).scalar_one_or_none()
    return profile


from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from app.models.user import User


class MePatch(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = None


@router.patch("/me", response_model=UserOut)
async def patch_me(
    payload: MePatch,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update tên hiển thị hoặc email."""
    if payload.email and payload.email != current.email:
        # Check duplicate
        existing = (await db.execute(
            select(User).where(User.email == payload.email, User.id != current.id)
        )).scalar_one_or_none()
        if existing:
            from fastapi import HTTPException, status
            raise HTTPException(status.HTTP_409_CONFLICT, "Email đã được sử dụng")
        current.email = payload.email
    if payload.full_name is not None:
        current.full_name = payload.full_name
    await db.commit()
    await db.refresh(current)
    return current


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Permanently delete the current account and user-owned data."""
    await db.delete(current)
    await db.commit()
