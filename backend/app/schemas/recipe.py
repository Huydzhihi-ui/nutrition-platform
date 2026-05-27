"""Recipe schemas."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.recipe import RecipeSource


# ----- Ingredient -----

class RecipeIngredientIn(BaseModel):
    """Input shape khi user add 1 row vào bảng nguyên liệu."""
    food_id: int | None = None        # nullable - cho phép free text
    ingredient_name: str = Field(min_length=1, max_length=255)
    grams: float = Field(gt=0, lt=10000)
    # Nếu user gõ free text (food_id=null), phải tự nhập macros:
    calories: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    net_carbs_g: float | None = Field(default=None, ge=0)


class RecipeIngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_id: int | None
    ingredient_name: str
    grams: float
    calories_snapshot: float
    protein_g_snapshot: float
    fat_g_snapshot: float
    net_carbs_snapshot: float
    added_at: datetime


# ----- Recipe -----

class RecipeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    is_template: bool = True
    source: RecipeSource = RecipeSource.MANUAL
    ingredients: list[RecipeIngredientIn] = Field(min_length=1, max_length=50)


class RecipeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    source: RecipeSource
    is_template: bool
    total_calories: float
    total_protein_g: float
    total_fat_g: float
    total_net_carbs_g: float
    total_grams: float
    created_at: datetime
    updated_at: datetime
    ingredients: list[RecipeIngredientOut] = []


class RecipeListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    total_calories: float
    total_grams: float
    is_template: bool
    created_at: datetime


class LogRecipeIn(BaseModel):
    """Khi user log 1 recipe đã save thành 1 meal log."""
    meal_type: str = Field(pattern="^(breakfast|lunch|dinner|snack)$")
    serving_multiplier: float = Field(default=1.0, gt=0, lt=10)
    log_date: str | None = None  # YYYY-MM-DD


# ----- AI Suggest -----

class AISuggestIn(BaseModel):
    dish_name: str = Field(min_length=2, max_length=100)


class AISuggestedIngredient(BaseModel):
    name: str
    estimated_grams: float
    note: str | None = None


class AISuggestOut(BaseModel):
    dish_name: str
    ingredients: list[AISuggestedIngredient]
    estimated_total_calories: float | None = None
    cooking_note: str | None = None
