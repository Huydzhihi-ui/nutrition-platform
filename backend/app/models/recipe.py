"""Recipe + RecipeIngredient models.

Recipe = công thức nấu ăn của user (Gà rang VN, Cơm tấm sườn nướng, ...)
RecipeIngredient = từng nguyên liệu trong công thức (Gà 200g, Muối 5g, Gừng 10g)

Auto-sum macros: khi save recipe, backend lookup food_id của từng ingredient,
nhân với grams/100, cộng total → store vào Recipe.total_*.
"""
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RecipeSource(StrEnum):
    MANUAL = "manual"
    AI_SUGGESTED = "ai_suggested"
    TEMPLATE = "template"


class Recipe(Base):
    """User-created recipe (e.g. 'Gà rang Việt Nam')."""
    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[RecipeSource] = mapped_column(
        Enum(RecipeSource, name="recipe_source"), default=RecipeSource.MANUAL
    )

    # Pre-computed totals (auto-summed from ingredients on save)
    total_calories: Mapped[float] = mapped_column(Float, default=0)
    total_protein_g: Mapped[float] = mapped_column(Float, default=0)
    total_fat_g: Mapped[float] = mapped_column(Float, default=0)
    total_net_carbs_g: Mapped[float] = mapped_column(Float, default=0)
    total_grams: Mapped[float] = mapped_column(Float, default=0)

    # If True, hiển thị trong "My Templates" để dùng lại
    is_template: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan",
        order_by="RecipeIngredient.id",
    )


class RecipeIngredient(Base):
    """One row per ingredient in a Recipe.

    Snapshot macros at the time of adding so historical recipes stay consistent
    even if foods table values change later.
    """
    __tablename__ = "recipe_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # food_id nullable → cho phép user gõ free text cho món VN không trong DB
    food_id: Mapped[int | None] = mapped_column(ForeignKey("foods.id", ondelete="SET NULL"))
    ingredient_name: Mapped[str] = mapped_column(String(255), nullable=False)

    grams: Mapped[float] = mapped_column(Float, nullable=False)

    # Macros snapshot (per `grams`, not per 100g)
    calories_snapshot: Mapped[float] = mapped_column(Float, default=0)
    protein_g_snapshot: Mapped[float] = mapped_column(Float, default=0)
    fat_g_snapshot: Mapped[float] = mapped_column(Float, default=0)
    net_carbs_snapshot: Mapped[float] = mapped_column(Float, default=0)

    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    recipe: Mapped["Recipe"] = relationship(back_populates="ingredients")
