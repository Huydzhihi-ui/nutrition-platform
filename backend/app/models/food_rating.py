"""User ratings for foods and logged meals."""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class FoodRating(Base):
    """A persisted user rating for either a master food or a specific meal log."""

    __tablename__ = "food_ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_id: Mapped[int | None] = mapped_column(ForeignKey("foods.id", ondelete="SET NULL"), index=True)
    meal_log_id: Mapped[int | None] = mapped_column(ForeignKey("meal_logs.id", ondelete="SET NULL"), index=True)

    food_name_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    calories: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    fat_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    net_carbs_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)

    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_food_ratings_rating_range"),
        UniqueConstraint("user_id", "meal_log_id", name="uq_food_rating_user_meal_log"),
        Index("ix_food_ratings_created_at", "created_at"),
    )
