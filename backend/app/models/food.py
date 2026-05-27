"""Food (master, seeded from 5 CSV) + CustomFood (user-created)."""
from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, JSON, Index, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Food(Base):
    """Master food table. Seeded from comprehensive_foods_usda.csv +
    OpenFoodFacts merge (foods_health_scores_allergens.csv, etc.).

    The `food_id_hash` field replicates the FOOD_<md5[:8]> primary key
    used in test2.py demo so existing logic works unchanged.
    """
    __tablename__ = "foods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Cross-source primary identifier (FOOD_xxxxxxxx) from test2.py logic
    food_id_hash: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)

    food_name: Mapped[str] = mapped_column(String(500), index=True, nullable=False)
    food_name_vi: Mapped[str | None] = mapped_column(String(500), index=True)
    food_name_en: Mapped[str | None] = mapped_column(String(500), index=True)
    search_aliases: Mapped[str | None] = mapped_column(Text)
    food_type: Mapped[str | None] = mapped_column(String(100))         # Fruits, Vegetables, ...
    food_category: Mapped[str | None] = mapped_column(String(255))     # USDA category
    brand: Mapped[str | None] = mapped_column(String(255))
    ingredients: Mapped[str | None] = mapped_column(Text)
    serving_size: Mapped[float | None] = mapped_column(Float)
    serving_unit: Mapped[str | None] = mapped_column(String(50))

    # Macros (per 100g)
    calories: Mapped[float | None] = mapped_column(Float)
    protein_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)
    carbs_g: Mapped[float | None] = mapped_column(Float)
    fiber_g: Mapped[float | None] = mapped_column(Float)
    sugar_g: Mapped[float | None] = mapped_column(Float)
    saturated_fat_g: Mapped[float | None] = mapped_column(Float)
    sodium_mg: Mapped[float | None] = mapped_column(Float)
    cholesterol_mg: Mapped[float | None] = mapped_column(Float)
    calcium_mg: Mapped[float | None] = mapped_column(Float)
    iron_mg: Mapped[float | None] = mapped_column(Float)
    vitamin_c_mg: Mapped[float | None] = mapped_column(Float)

    # OpenFoodFacts grades
    nutriscore_grade: Mapped[str | None] = mapped_column(String(10))   # A-E
    nova_group: Mapped[int | None] = mapped_column(Integer)            # 1-4
    ecoscore_grade: Mapped[str | None] = mapped_column(String(20))
    health_score: Mapped[int | None] = mapped_column(Integer)          # 0-100

    # Allergens - flat boolean columns (matches test2.py logic 1:1)
    contains_gluten: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contains_dairy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contains_nuts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contains_soy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contains_eggs: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contains_fish: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allergens_raw: Mapped[str | None] = mapped_column(Text)            # original OFF tags

    # Provenance
    source: Mapped[str] = mapped_column(String(20), default="USDA")    # USDA / OFF / HEALTHY

    # KMeans cluster ID (assigned by ml-worker after training)
    cluster_id: Mapped[int | None] = mapped_column(Integer, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_foods_name_trgm", "food_name", postgresql_using="gin",
              postgresql_ops={"food_name": "gin_trgm_ops"}),
        Index("ix_foods_name_en_trgm", "food_name_en", postgresql_using="gin",
              postgresql_ops={"food_name_en": "gin_trgm_ops"}),
        Index("ix_foods_search_aliases_trgm", "search_aliases", postgresql_using="gin",
              postgresql_ops={"search_aliases": "gin_trgm_ops"}),
    )


class CustomFood(Base):
    """User-created food entries (test2.py: create_custom_food)."""
    __tablename__ = "custom_foods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_id_hash: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)

    food_name: Mapped[str] = mapped_column(String(500), nullable=False)
    calories: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, default=0)
    fat_g: Mapped[float] = mapped_column(Float, default=0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0)
    fiber_g: Mapped[float] = mapped_column(Float, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
