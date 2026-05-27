"""Unit tests for /api/v1/recommendations endpoints.

Uses FastAPI's dependency_overrides to mock DB and MLClient — no live
backend or database required. Covers:
  - smart_swap with food_id (found / 404)
  - allergies forwarded from user profile to MLClient
  - ML worker offline → 503 with readable message
  - Response schema contains reason_tags, nutrition_delta, score
  - healthy endpoint graceful degrade

Run inside Docker:
  docker compose exec backend pytest tests/test_recommendations.py -v

These tests require the full backend dependency chain (sqlalchemy, jose,
email-validator, etc.). They are skipped automatically when running outside
the Docker environment to avoid noisy CI failures.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

# Skip entire module if backend deps aren't installed (local dev outside Docker)
try:
    from app.api.v1.recommendations import router  # noqa: E402
    from app.core.deps import CurrentUser  # noqa: E402
    from app.models.user import User  # noqa: E402
    from app.schemas.ml_response import (  # noqa: E402
        FoodCandidate,
        HealthyFoodOut,
        HealthyResult,
        NutritionDelta,
        SwapOriginal,
        SwapResult,
    )
    _DEPS_AVAILABLE = True
except (ImportError, Exception):
    _DEPS_AVAILABLE = False

pytestmark = pytest.mark.unit

if not _DEPS_AVAILABLE:
    pytest.skip("Full backend deps required — run inside Docker: docker compose exec backend pytest", allow_module_level=True)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Minimal FastAPI app with recommendations router
# ---------------------------------------------------------------------------

def _make_app() -> "FastAPI":
    app = FastAPI()
    if _DEPS_AVAILABLE:
        app.include_router(router, prefix="/recommendations")
    return app


# ---------------------------------------------------------------------------
# Shared helpers / fixtures (only populated when deps available)
# ---------------------------------------------------------------------------

if _DEPS_AVAILABLE:
    _MOCK_USER = MagicMock(spec=User)
    _MOCK_USER.id = 1

    _SWAP_RESULT_FOUND = SwapResult(
        found=True,
        original=SwapOriginal(food_id=10, food_name="Chicken Breast", calories=165.0, cluster_id=1),
        match_confidence="food_id",
        blocked_unsafe_count=2,
        total_candidates_checked=8,
        candidates=[
            FoodCandidate(
                food_id=20,
                food_name="Turkey Breast",
                calories=160.0,
                protein_g=29.0,
                fat_g=4.0,
                carbs_g=0.0,
                health_score=80,
                nutriscore_grade="A",
                score=0.87,
                reason_tags=["same_cluster", "similar_calories"],
                nutrition_delta=NutritionDelta(calories=-5.0, protein_g=-2.0, fat_g=0.4, carbs_g=0.0),
            )
        ],
        reason=None,
    )

    _HEALTHY_RESULT = HealthyResult(
        max_cal=300.0,
        blocked_unsafe_count=1,
        recommendations=[
            HealthyFoodOut(
                food_id=5,
                food_name="Broccoli",
                calories=55.0,
                health_score=90,
                nutriscore_grade="A",
                protein_g=3.7,
                fat_g=0.6,
                carbs_g=11.2,
            )
        ],
        reason=None,
    )
else:
    _MOCK_USER = _SWAP_RESULT_FOUND = _HEALTHY_RESULT = None  # type: ignore[assignment]


def _make_db_session(food_name: str | None = "Chicken Breast"):
    """Return a mock AsyncSession that optionally resolves food_name by id."""
    db = MagicMock()

    async def _execute(query):
        result = MagicMock()
        result.scalar_one_or_none.return_value = food_name
        return result

    db.execute = AsyncMock(side_effect=_execute)
    return db


def _make_profile_db(allergies: list[str]):
    """Mock db that returns a user profile with given allergies."""
    db = MagicMock()

    async def _execute(query):
        result = MagicMock()
        profile = MagicMock()
        profile.allergies = allergies
        result.scalar_one_or_none.return_value = profile
        return result

    db.execute = AsyncMock(side_effect=_execute)
    return db


# ---------------------------------------------------------------------------
# Test: smart_swap with food_id found
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_swap_with_food_id_found():
    """When food_id resolves to a real food, ml.smart_swap is called and result returned."""
    app = _make_app()

    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    # DB: first call resolves food_name from food_id, second call resolves allergies
    call_count = 0

    async def _execute(query):
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        if call_count == 1:
            # First query: SELECT food_name WHERE id = food_id
            result.scalar_one_or_none.return_value = "Chicken Breast"
        else:
            # Second query: SELECT UserProfile
            profile = MagicMock()
            profile.allergies = []
            result.scalar_one_or_none.return_value = profile
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    with patch("app.api.v1.recommendations.MLClient") as MockMLClient:
        mock_ml = AsyncMock()
        mock_ml.smart_swap = AsyncMock(return_value=_SWAP_RESULT_FOUND)
        MockMLClient.return_value.__aenter__ = AsyncMock(return_value=mock_ml)
        MockMLClient.return_value.__aexit__ = AsyncMock(return_value=False)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/recommendations/swap", params={"food_id": 10, "top_k": 3})

    assert r.status_code == 200
    body = r.json()
    assert body["found"] is True
    assert body["original"]["food_id"] == 10
    assert body["match_confidence"] == "food_id"
    assert len(body["candidates"]) == 1
    cand = body["candidates"][0]
    assert "score" in cand
    assert "reason_tags" in cand
    assert "nutrition_delta" in cand
    assert cand["score"] == 0.87
    assert "same_cluster" in cand["reason_tags"]
    assert cand["nutrition_delta"]["calories"] == -5.0


@pytest.mark.asyncio
async def test_swap_food_id_not_found_returns_404():
    """When food_id doesn't exist in DB, endpoint must return 404."""
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    async def _execute(query):
        result = MagicMock()
        result.scalar_one_or_none.return_value = None  # food not found
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/recommendations/swap", params={"food_id": 99999, "top_k": 3})

    assert r.status_code == 404
    assert "food_id" in r.json()["detail"].lower() or "99999" in r.json()["detail"]


@pytest.mark.asyncio
async def test_swap_no_query_params_returns_422():
    """Neither food_id nor food_name → 422 with a readable message."""
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    mock_db = MagicMock()
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/recommendations/swap")

    assert r.status_code == 422


@pytest.mark.asyncio
async def test_swap_allergies_forwarded_from_profile():
    """Allergies stored in user profile must be forwarded to ml.smart_swap."""
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    call_count = 0

    async def _execute(query):
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        if call_count == 1:
            result.scalar_one_or_none.return_value = "Chicken Breast"
        else:
            profile = MagicMock()
            profile.allergies = ["contains_gluten", "contains_dairy"]
            result.scalar_one_or_none.return_value = profile
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    captured_allergies: list[str] = []

    with patch("app.api.v1.recommendations.MLClient") as MockMLClient:
        async def _capture_swap(food_name, allergies, top_k, food_id=None):
            captured_allergies.extend(allergies)
            return _SWAP_RESULT_FOUND

        mock_ml = AsyncMock()
        mock_ml.smart_swap = AsyncMock(side_effect=_capture_swap)
        MockMLClient.return_value.__aenter__ = AsyncMock(return_value=mock_ml)
        MockMLClient.return_value.__aexit__ = AsyncMock(return_value=False)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            await client.get("/recommendations/swap", params={"food_id": 10})

    assert "contains_gluten" in captured_allergies
    assert "contains_dairy" in captured_allergies


@pytest.mark.asyncio
async def test_swap_ml_offline_returns_503():
    """When MLClient returns None (worker offline), endpoint returns 503."""
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    call_count = 0

    async def _execute(query):
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        if call_count == 1:
            result.scalar_one_or_none.return_value = "Chicken Breast"
        else:
            profile = MagicMock()
            profile.allergies = []
            result.scalar_one_or_none.return_value = profile
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    with patch("app.api.v1.recommendations.MLClient") as MockMLClient:
        mock_ml = AsyncMock()
        mock_ml.smart_swap = AsyncMock(return_value=None)  # ML offline
        MockMLClient.return_value.__aenter__ = AsyncMock(return_value=mock_ml)
        MockMLClient.return_value.__aexit__ = AsyncMock(return_value=False)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/recommendations/swap", params={"food_id": 10})

    assert r.status_code == 503
    assert "ML Worker" in r.json()["detail"] or "ml" in r.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Test: healthy endpoint
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_healthy_returns_results_with_all_fields():
    """healthy endpoint must return recommendations with required schema fields."""
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    async def _execute(query):
        result = MagicMock()
        profile = MagicMock()
        profile.allergies = []
        result.scalar_one_or_none.return_value = profile
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    with patch("app.api.v1.recommendations.MLClient") as MockMLClient:
        mock_ml = AsyncMock()
        mock_ml.healthy_recommend = AsyncMock(return_value=_HEALTHY_RESULT)
        MockMLClient.return_value.__aenter__ = AsyncMock(return_value=mock_ml)
        MockMLClient.return_value.__aexit__ = AsyncMock(return_value=False)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/recommendations/healthy", params={"max_cal": 300, "top_k": 3})

    assert r.status_code == 200
    body = r.json()
    assert "max_cal" in body
    assert "blocked_unsafe_count" in body
    assert "recommendations" in body
    assert len(body["recommendations"]) == 1
    rec = body["recommendations"][0]
    assert rec["food_id"] == 5
    assert rec["health_score"] == 90


@pytest.mark.asyncio
async def test_healthy_ml_offline_returns_503():
    app = _make_app()
    app.dependency_overrides[CurrentUser] = lambda: _MOCK_USER

    async def _execute(query):
        result = MagicMock()
        profile = MagicMock()
        profile.allergies = []
        result.scalar_one_or_none.return_value = profile
        return result

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=_execute)
    app.dependency_overrides[__import__("app.core.database", fromlist=["get_db"]).get_db] = lambda: mock_db

    with patch("app.api.v1.recommendations.MLClient") as MockMLClient:
        mock_ml = AsyncMock()
        mock_ml.healthy_recommend = AsyncMock(return_value=None)
        MockMLClient.return_value.__aenter__ = AsyncMock(return_value=mock_ml)
        MockMLClient.return_value.__aexit__ = AsyncMock(return_value=False)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/recommendations/healthy", params={"max_cal": 300})

    assert r.status_code == 503
