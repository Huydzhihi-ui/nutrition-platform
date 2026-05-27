from pydantic import BaseModel, Field


class Macros(BaseModel):
    """Per-100g nutrition input - all optional, default 0."""
    calories: float = Field(default=0, ge=0)
    protein_g: float = Field(default=0, ge=0)
    fat_g: float = Field(default=0, ge=0)
    carbs_g: float = Field(default=0, ge=0)
    sugar_g: float = Field(default=0, ge=0)
    saturated_fat_g: float = Field(default=0, ge=0)
    sodium_mg: float = Field(default=0, ge=0)
    fiber_g: float = Field(default=0, ge=0)


class NutriScoreOut(BaseModel):
    grade: str
    confidence: float
    all_probs: dict[str, float]


class CategoryOut(BaseModel):
    category: str
    confidence: float


class NutritionDelta(BaseModel):
    """Difference between candidate and original food (candidate - original)."""
    calories: float = 0.0
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0


class SwapOriginalOut(BaseModel):
    food_id: int
    food_name: str
    calories: float
    cluster_id: int | None = None


class FoodCandidateOut(BaseModel):
    food_id: int
    food_name: str
    calories: float
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0
    health_score: int | None = None
    nutriscore_grade: str | None = None
    score: float = 0.0
    reason_tags: list[str] = []
    nutrition_delta: NutritionDelta = NutritionDelta()


class SwapOut(BaseModel):
    found: bool
    original: SwapOriginalOut | None = None
    match_confidence: str | None = None  # "exact" | "prefix" | "substring" | "food_id"
    blocked_unsafe_count: int = 0
    total_candidates_checked: int = 0
    candidates: list[FoodCandidateOut] = []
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


class HealthyOut(BaseModel):
    max_cal: float
    blocked_unsafe_count: int
    recommendations: list[HealthyFoodOut]
    reason: str | None = None


class ChatMessage(BaseModel):
    role: str  # 'user' | 'assistant'
    content: str


class ChatAskIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = []


class ChatAskOut(BaseModel):
    answer: str
    retrieved_context: str
    model: str


class FridgeIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    max_cal: float = Field(default=500, gt=0)


class TrainOut(BaseModel):
    metrics: dict


class HealthOut(BaseModel):
    status: str
    is_trained: bool
    has_embedder: bool
    has_faiss: bool
    metrics: dict


class RecipeSuggestionIn(BaseModel):
    dish_name: str = Field(min_length=2, max_length=100)


class SuggestedIngredient(BaseModel):
    name: str
    estimated_grams: float
    note: str | None = None


class RecipeSuggestionOut(BaseModel):
    dish_name: str
    ingredients: list[SuggestedIngredient]
    estimated_total_calories: float | None = None
    cooking_note: str | None = None

