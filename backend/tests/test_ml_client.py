"""Unit tests for MLClient — HTTP adapter to ml-worker.

Uses respx to mock ml-worker responses since it's an EXTERNAL dependency.
We're not testing ml-worker; we're testing our adapter's contract:
  - Returns typed Pydantic on 200
  - Returns None on 503 (model not ready) - graceful degrade
  - Returns None on 5xx - graceful degrade
  - Returns None on network error - graceful degrade
  - Returns None when response shape mismatches schema
"""
import httpx
import pytest
import respx

from app.schemas.ml_response import (
    HealthyResult,
    NutriScorePrediction,
    SwapResult,
)
from app.services.ml_client import MLClient


pytestmark = pytest.mark.unit


# ----- Predict NutriScore -----

@respx.mock
async def test_predict_nutriscore_returns_typed_grade_on_200():
    respx.post("http://ml-worker:8001/predict/nutriscore").mock(
        return_value=httpx.Response(200, json={
            "grade": "A", "confidence": 0.91,
            "all_probs": {"A": 0.91, "B": 0.05, "C": 0.02, "D": 0.01, "E": 0.01},
        })
    )
    async with MLClient() as ml:
        result = await ml.predict_nutriscore({"calories": 100})

    assert isinstance(result, NutriScorePrediction)
    assert result.grade == "A"
    assert result.confidence == 0.91


@respx.mock
async def test_predict_nutriscore_returns_none_on_503():
    """Model not yet trained → graceful degrade."""
    respx.post("http://ml-worker:8001/predict/nutriscore").mock(
        return_value=httpx.Response(503)
    )
    async with MLClient() as ml:
        result = await ml.predict_nutriscore({"calories": 100})
    assert result is None


@respx.mock
async def test_predict_nutriscore_returns_none_on_network_error():
    respx.post("http://ml-worker:8001/predict/nutriscore").mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    async with MLClient() as ml:
        result = await ml.predict_nutriscore({"calories": 100})
    assert result is None


@respx.mock
async def test_predict_nutriscore_returns_none_on_invalid_grade():
    """If ml-worker returns a malformed grade (not A-E), validation fails."""
    respx.post("http://ml-worker:8001/predict/nutriscore").mock(
        return_value=httpx.Response(200, json={
            "grade": "Z",  # invalid - schema requires A-E
            "confidence": 0.5,
            "all_probs": {},
        })
    )
    async with MLClient() as ml:
        result = await ml.predict_nutriscore({"calories": 100})
    assert result is None


# ----- Smart Swap -----

@respx.mock
async def test_smart_swap_returns_typed_result():
    respx.get("http://ml-worker:8001/recommendations/swap").mock(
        return_value=httpx.Response(200, json={
            "found": True,
            "original": {"food_id": 99, "food_name": "Beef", "calories": 250, "cluster_id": 3},
            "match_confidence": "food_id",
            "blocked_unsafe_count": 1,
            "total_candidates_checked": 5,
            "candidates": [
                {
                    "food_id": 42, "food_name": "Chicken", "calories": 240,
                    "protein_g": 30, "fat_g": 5.0, "carbs_g": 0.0,
                    "score": 0.87, "reason_tags": ["same_cluster", "similar_calories"],
                    "nutrition_delta": {"calories": -10.0, "protein_g": 2.0, "fat_g": 0.5, "carbs_g": 0.0},
                },
            ],
            "reason": None,
        })
    )
    async with MLClient() as ml:
        result = await ml.smart_swap("beef", ["contains_dairy"], top_k=3, food_id=99)

    assert isinstance(result, SwapResult)
    assert result.found is True
    assert result.original is not None
    assert result.original.food_id == 99
    assert result.match_confidence == "food_id"
    assert result.blocked_unsafe_count == 1
    assert result.total_candidates_checked == 5
    assert len(result.candidates) == 1
    assert result.candidates[0].food_name == "Chicken"
    assert result.candidates[0].score == 0.87
    assert "same_cluster" in result.candidates[0].reason_tags
    assert result.candidates[0].nutrition_delta.calories == -10.0


@respx.mock
async def test_smart_swap_returns_none_on_503():
    """ML worker offline → graceful degrade returns None."""
    respx.get("http://ml-worker:8001/recommendations/swap").mock(
        return_value=httpx.Response(503)
    )
    async with MLClient() as ml:
        result = await ml.smart_swap("beef", [], top_k=3)
    assert result is None


@respx.mock
async def test_smart_swap_returns_none_on_network_error():
    respx.get("http://ml-worker:8001/recommendations/swap").mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    async with MLClient() as ml:
        result = await ml.smart_swap("beef", [], top_k=3)
    assert result is None


@respx.mock
async def test_smart_swap_food_id_forwarded_in_params():
    """food_id must be forwarded as a query param to ml-worker."""
    route = respx.get("http://ml-worker:8001/recommendations/swap").mock(
        return_value=httpx.Response(200, json={
            "found": False, "reason": "not found",
        })
    )
    async with MLClient() as ml:
        await ml.smart_swap(None, [], top_k=3, food_id=42)

    assert route.called
    request_url = str(route.calls[0].request.url)
    assert "food_id=42" in request_url


@respx.mock
async def test_healthy_returns_none_on_503():
    """ML worker not trained → graceful degrade."""
    respx.get("http://ml-worker:8001/recommendations/healthy").mock(
        return_value=httpx.Response(503)
    )
    async with MLClient() as ml:
        result = await ml.healthy_recommend(300, [], top_k=3)
    assert result is None


# ----- Healthy Recommend -----

@respx.mock
async def test_healthy_recommend_returns_empty_list_when_blocked():
    respx.get("http://ml-worker:8001/recommendations/healthy").mock(
        return_value=httpx.Response(200, json={
            "max_cal": 200,
            "blocked_unsafe_count": 5,
            "recommendations": [],
            "reason": "All candidates blocked by allergens.",
        })
    )
    async with MLClient() as ml:
        result = await ml.healthy_recommend(200, ["contains_gluten"], top_k=3)

    assert isinstance(result, HealthyResult)
    assert result.recommendations == []
    assert result.blocked_unsafe_count == 5


# chat_ask removed — main chat now uses DietitianAIClient.
# See test_dietitian_ai_client.py for the new chatbot tests.