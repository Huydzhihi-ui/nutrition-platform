"""Typed contracts for ml-worker HTTP responses.

This file is a backend-side mirror of `ml-worker/app/schemas/common.py`.
Keeping them in sync requires a manual review when ml-worker output shape
changes. The benefit: callers never touch raw dicts — IDE autocomplete + mypy
catch breaking contract changes.
"""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


# ----- Predict -----

class NutriScorePrediction(BaseModel):
    grade: Literal["A", "B", "C", "D", "E"]
    confidence: float
    all_probs: dict[str, float] = Field(default_factory=dict)


class CategoryPrediction(BaseModel):
    category: str
    confidence: float


# ----- Recommendations -----

class NutritionDelta(BaseModel):
    """Nutrition difference: candidate - original (for Smart Swap)."""
    calories: float = 0.0
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0


class SwapOriginal(BaseModel):
    food_id: int
    food_name: str
    calories: float
    cluster_id: int | None = None


class FoodCandidate(BaseModel):
    food_id: int
    food_name: str
    calories: float
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0
    health_score: int | None = None
    nutriscore_grade: str | None = None
    score: float = 0.0
    reason_tags: list[str] = Field(default_factory=list)
    nutrition_delta: NutritionDelta = Field(default_factory=NutritionDelta)


class SwapResult(BaseModel):
    found: bool
    original: SwapOriginal | None = None
    match_confidence: str | None = None  # "food_id" | "exact" | "prefix" | "substring"
    blocked_unsafe_count: int = 0
    total_candidates_checked: int = 0
    candidates: list[FoodCandidate] = Field(default_factory=list)
    reason: str | None = None


class HealthyFoodOut(BaseModel):
    food_id: int
    food_name: str
    calories: float
    health_score: int | None = None
    nutriscore_grade: str | None = None
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0


class HealthyResult(BaseModel):
    max_cal: float
    blocked_unsafe_count: int = 0
    recommendations: list[HealthyFoodOut] = Field(default_factory=list)
    reason: str | None = None


# ----- Chatbot -----

class ChatAnswer(BaseModel):
    answer: str
    retrieved_context: str = ""
    model: str = ""


class FridgeMatch(BaseModel):
    food_id: int
    food_name: str
    calories: float


class FridgeResult(BaseModel):
    matched_keywords: list[str] = Field(default_factory=list)
    candidates: list[FridgeMatch] = Field(default_factory=list)
    reason: str | None = None


# ----- Weekly Menu -----

class WeeklyMealSlot(BaseModel):
    meal_type: str
    cal_budget: float
    foods: list[HealthyFoodOut] = Field(default_factory=list)


class WeeklyDayPlan(BaseModel):
    day_index: int
    day_label: str
    date: str
    meals: list[WeeklyMealSlot] = Field(default_factory=list)


class WeeklyMenuOut(BaseModel):
    week_start: str
    target_cal: float
    days: list[WeeklyDayPlan] = Field(default_factory=list)
    blocked_unsafe_count: int = 0


class SavedWeeklyMenuSummary(BaseModel):
    id: int
    week_start: str
    target_cal: float
    blocked_unsafe_count: int
    created_at: datetime
    updated_at: datetime


class SavedWeeklyMenuOut(SavedWeeklyMenuSummary):
    menu: WeeklyMenuOut


# ----- Admin -----

class TrainResult(BaseModel):
    metrics: dict
