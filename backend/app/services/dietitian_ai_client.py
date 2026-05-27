"""Async HTTP client for the external Dietitian AI service.

Endpoint: POST /api/get_advice
Body:     {"user_id": str, "meal_query": str}
Response: {"status": ..., "faiss_matches": ..., "svd_recommendations": ..., "ai_advice": str}

Returns None on any failure so callers can degrade gracefully.
"""
from __future__ import annotations

import httpx
from loguru import logger

from app.core.config import settings

# HF Spaces free tier needs time to wake from sleep; 120 s covers cold starts.
_TIMEOUT = 120.0


class DietitianAIClient:
    """Use as `async with DietitianAIClient() as ai:` for connection reuse."""

    def __init__(self) -> None:
        self.base = settings.DIETITIAN_AI_URL.rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "DietitianAIClient":
        self._client = httpx.AsyncClient(base_url=self.base, timeout=_TIMEOUT)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def _http(self) -> httpx.AsyncClient:
        assert self._client, "Use `async with DietitianAIClient()` first"
        return self._client

    async def get_advice(self, user_id: str, meal_query: str) -> dict | None:
        """Call POST /api/get_advice.

        Returns the upstream JSON dict on HTTP 200, or None on any error:
        - timeout / connection error
        - HTTP 4xx / 5xx
        - response missing ai_advice field
        - JSON parse failure
        """
        try:
            r = await self._http.post(
                "/api/get_advice",
                json={"user_id": user_id, "meal_query": meal_query},
            )
        except httpx.TimeoutException as e:
            logger.warning(f"DietitianAI timeout: {e}")
            return None
        except httpx.HTTPError as e:
            logger.warning(f"DietitianAI network error: {e}")
            return None

        if r.status_code >= 400:
            logger.warning(
                f"DietitianAI HTTP {r.status_code} on /api/get_advice: {r.text[:200]}"
            )
            return None

        try:
            data = r.json()
        except Exception as e:
            logger.warning(f"DietitianAI response is not valid JSON: {e}")
            return None

        if not isinstance(data, dict):
            logger.warning(f"DietitianAI response is not a dict: {type(data)}")
            return None

        if not data.get("ai_advice"):
            logger.warning(
                f"DietitianAI response missing ai_advice: keys={list(data.keys())}"
            )
            return None

        return data
