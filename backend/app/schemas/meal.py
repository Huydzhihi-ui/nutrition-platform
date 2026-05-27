"""Meal log schemas."""
from datetime import date as date_type, datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.meal_log import MealType


class MealLogCreate(BaseModel):
    food_id: int | None = None
    custom_food_id: int | None = None
    food_name: str = Field(min_length=1, max_length=500)
    meal_type: MealType
    serving_grams: float = Field(default=100, gt=0, lt=10000)
    calories: float = Field(ge=0)
    protein_g: float = Field(default=0, ge=0)
    fat_g: float = Field(default=0, ge=0)
    net_carbs_g: float = Field(default=0, ge=0)
    log_date: date_type | None = None  # default = today (UTC)


class MealLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_id: int | None
    food_name_snapshot: str
    meal_type: MealType
    serving_grams: float
    calories: float
    protein_g: float
    fat_g: float
    net_carbs_g: float
    ai_nutriscore: str | None
    allergy_alert: str | None
    log_date: date_type
    logged_at: datetime


class DashboardOut(BaseModel):
    date: date_type
    target_cal: float | None
    consumed_cal: float
    remaining_cal: float | None
    macros: dict[str, float]   # {"protein": ..., "fat": ..., "net_carbs": ...}
    by_meal: dict[str, float]  # {"breakfast": ..., "lunch": ...}
    log_count: int
