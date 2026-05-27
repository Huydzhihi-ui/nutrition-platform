"""Unit tests for DietitianAIClient — external Dietitian AI HTTP adapter.

Uses respx to mock upstream HTTP calls. Tests verify:
  - ai_advice is returned on 200 with valid payload
  - None returned on timeout
  - None returned on network error
  - None returned on HTTP 4xx/5xx
  - None returned when ai_advice field is missing
  - None returned when response is not valid JSON
"""
import httpx
import pytest
import respx

from app.services.dietitian_ai_client import DietitianAIClient


pytestmark = pytest.mark.unit

_BASE = "https://huydzhihi-ai-dietitian-system.hf.space"
_URL = f"{_BASE}/api/get_advice"


@respx.mock
async def test_get_advice_returns_dict_on_200():
    respx.post(_URL).mock(
        return_value=httpx.Response(200, json={
            "status": "ok",
            "faiss_matches": [{"food": "Chicken breast", "score": 0.9}],
            "svd_recommendations": [],
            "ai_advice": "100g ức gà chứa khoảng 165 Calories và 31g Protein.",
        })
    )
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("42", "ức gà bao nhiêu protein?")

    assert result is not None
    assert result["ai_advice"] == "100g ức gà chứa khoảng 165 Calories và 31g Protein."
    assert "faiss_matches" in result


@respx.mock
async def test_get_advice_sends_correct_payload():
    route = respx.post(_URL).mock(
        return_value=httpx.Response(200, json={
            "ai_advice": "Trả lời từ AI.",
        })
    )
    async with DietitianAIClient() as ai:
        await ai.get_advice("7", "Bún chả có bao nhiêu calo?")

    import json as _json
    assert route.called
    sent = _json.loads(route.calls[0].request.content)
    assert sent["user_id"] == "7"
    assert sent["meal_query"] == "Bún chả có bao nhiêu calo?"


@respx.mock
async def test_get_advice_returns_none_on_timeout():
    respx.post(_URL).mock(side_effect=httpx.TimeoutException("timed out"))
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_on_network_error():
    respx.post(_URL).mock(side_effect=httpx.ConnectError("connection refused"))
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_on_503():
    respx.post(_URL).mock(return_value=httpx.Response(503, text="Service Unavailable"))
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_on_500():
    respx.post(_URL).mock(return_value=httpx.Response(500, json={"detail": "Internal error"}))
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_when_ai_advice_missing():
    """Upstream returned 200 but without ai_advice — should return None."""
    respx.post(_URL).mock(
        return_value=httpx.Response(200, json={
            "status": "ok",
            "faiss_matches": [],
            "svd_recommendations": [],
        })
    )
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_on_invalid_json():
    respx.post(_URL).mock(
        return_value=httpx.Response(200, content=b"not json at all", headers={"content-type": "text/plain"})
    )
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None


@respx.mock
async def test_get_advice_returns_none_when_ai_advice_is_empty_string():
    """Empty string in ai_advice should also be treated as missing."""
    respx.post(_URL).mock(
        return_value=httpx.Response(200, json={"ai_advice": ""})
    )
    async with DietitianAIClient() as ai:
        result = await ai.get_advice("1", "test")
    assert result is None
