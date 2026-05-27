"""Smart Swap + Healthy recommend endpoints."""
from fastapi import APIRouter, Query

from app.schemas.common import HealthyOut, SwapOut
from app.services import recommender

router = APIRouter()


@router.get("/swap", response_model=SwapOut)
def smart_swap(
    food_name: str | None = Query(None, description="Tên món gốc (EN hoặc VI). Dùng food_id để chính xác hơn."),
    food_id: int | None = Query(None, description="ID món gốc từ /foods search. Ưu tiên hơn food_name."),
    allergies: list[str] = Query(default=[], description="contains_gluten, contains_dairy, ..."),
    top_k: int = Query(3, ge=1, le=10),
):
    """Find similar foods (same cluster, similar macros), scored and allergen-safe.

    Prefer food_id (exact match) over food_name (text ranking).
    Response includes reason_tags, nutrition_delta, and score for each candidate.
    Never returns 503 — returns SwapOut with found=False and reason on failure.
    """
    return recommender.smart_safe_swap(food_name, allergies, top_k, food_id=food_id)


@router.get("/healthy", response_model=HealthyOut)
def healthy(
    max_cal: float = Query(500, gt=0),
    allergies: list[str] = Query(default=[]),
    top_k: int = Query(3, ge=1, le=10),
):
    """Suggest top-K healthy foods under calorie budget, allergen-safe.

    Uses full foods snapshot — independent of KMeans training status.
    Never returns 503 — returns HealthyOut with empty list and reason on failure.
    """
    return recommender.healthy_recommend(max_cal, allergies, top_k)
