"""Meal logs, daily goals, weight logs, fasting logs."""
from datetime import date as date_type, datetime
from enum import StrEnum

from sqlalchemy import (
    Date, DateTime, Enum, Float, ForeignKey, Integer, String, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class MealType(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class MealLog(Base):
    """Single food entry the user logged. Mirrors test2.py `app.log()`."""
    __tablename__ = "meal_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Reference to a food (master OR custom). Nullable for Quick Add.
    food_id: Mapped[int | None] = mapped_column(ForeignKey("foods.id", ondelete="SET NULL"))
    custom_food_id: Mapped[int | None] = mapped_column(ForeignKey("custom_foods.id", ondelete="SET NULL"))
    food_name_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)  # for Quick Add or if food deleted

    meal_type: Mapped[MealType] = mapped_column(Enum(MealType, name="meal_type"), nullable=False)
    serving_grams: Mapped[float] = mapped_column(Float, nullable=False, default=100)

    # Nutrition snapshot at log time (so historical reports stable)
    calories: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    protein_g: Mapped[float] = mapped_column(Float, default=0)
    fat_g: Mapped[float] = mapped_column(Float, default=0)
    net_carbs_g: Mapped[float] = mapped_column(Float, default=0)

    # AI-derived
    ai_nutriscore: Mapped[str | None] = mapped_column(String(5))    # A-E from ml-worker
    allergy_alert: Mapped[str | None] = mapped_column(String(255))  # "DỊ ỨNG: contains_gluten"

    log_date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DailyGoal(Base):
    """Override target_cal per day (test2.py: set_daily_goal)."""
    __tablename__ = "daily_goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    target_cal: Mapped[float] = mapped_column(Float, nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_daily_goal_user_date"),)


class WeightLog(Base):
    """Weight progress (test2.py: log_weight → weight_progress.txt)."""
    __tablename__ = "weight_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FastingLog(Base):
    """Intermittent fasting periods (test2.py: toggle_fasting)."""
    __tablename__ = "fasting_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
