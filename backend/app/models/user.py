"""User + UserProfile models. Profile holds medical/nutrition target data."""
from datetime import datetime
from enum import StrEnum

from datetime import date as date_type
from sqlalchemy import (
    Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, func, JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class Gender(StrEnum):
    MALE = "nam"
    FEMALE = "nu"


class ActivityLevel(StrEnum):
    NONE = "none"        # x1.2
    LIGHT = "light"      # x1.375
    MODERATE = "moderate"  # x1.55
    ACTIVE = "active"    # x1.725


class Goal(StrEnum):
    LOSE = "lose"
    MAINTAIN = "maintain"
    GAIN = "gain"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255))  # null for OAuth-only users
    full_name: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), default=UserRole.USER, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # OAuth / external provider (None for email/password users)
    provider: Mapped[str | None] = mapped_column(String(20))  # "google" | "zalo" | None
    provider_id: Mapped[str | None] = mapped_column(String(255), index=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class UserProfile(Base):
    """Medical profile + nutrition targets (BMR/TDEE/target) - mirrors test2.py."""
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    # Anthropometric
    weight_kg: Mapped[float | None] = mapped_column(Float)
    height_cm: Mapped[float | None] = mapped_column(Float)
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[Gender | None] = mapped_column(Enum(Gender, name="gender"))
    activity_level: Mapped[ActivityLevel] = mapped_column(
        Enum(ActivityLevel, name="activity_level"), default=ActivityLevel.LIGHT
    )
    goal: Mapped[Goal] = mapped_column(Enum(Goal, name="goal"), default=Goal.MAINTAIN)

    # Personal info
    date_of_birth: Mapped[date_type | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(String(255))

    # Computed (cached, recalc khi profile thay đổi)
    bmr: Mapped[float | None] = mapped_column(Float)        # kcal/day
    tdee: Mapped[float | None] = mapped_column(Float)
    target_cal: Mapped[float | None] = mapped_column(Float)

    # Allergies & dietary - JSON list of keys, e.g. ["contains_gluten","contains_dairy"]
    allergies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    dietary_restrictions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="profile")
