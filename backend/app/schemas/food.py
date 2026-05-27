"""Food schemas."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FoodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_id_hash: str
    food_name: str
    food_name_vi: str | None = None
    food_name_en: str | None = None
    search_aliases: str | None = None
    food_type: str | None = None
    food_category: str | None = None
    calories: float | None = None
    protein_g: float | None = None
    fat_g: float | None = None
    carbs_g: float | None = None
    fiber_g: float | None = None
    nutriscore_grade: str | None = None
    source: str | None = None
    contains_gluten: bool
    contains_dairy: bool
    contains_nuts: bool
    contains_soy: bool
    contains_eggs: bool
    contains_fish: bool


class FoodSearchResponse(BaseModel):
    items: list[FoodOut]
    total: int
    page: int
    size: int


class AutocompleteItem(BaseModel):
    id: int
    food_name: str
    food_name_en: str | None = None
    calories: float | None = None
    food_type: str | None = None


class FoodRatingCreate(BaseModel):
    food_id: int | None = None
    meal_log_id: int | None = None
    food_name: str | None = Field(default=None, max_length=500)
    calories: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    net_carbs_g: float | None = Field(default=None, ge=0)
    rating: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, max_length=1000)


class FoodRatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    food_id: int | None
    meal_log_id: int | None
    food_name_snapshot: str
    calories: float
    protein_g: float
    fat_g: float
    net_carbs_g: float
    rating: int
    note: str | None
    created_at: datetime
    updated_at: datetime


class TopRatedFoodOut(BaseModel):
    food_id: int | None
    food_name: str
    calories: float
    protein_g: float
    fat_g: float
    net_carbs_g: float
    avg_rating: float
    rating_count: int
    latest_rating_at: datetime
