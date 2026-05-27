"""Async HTTP client wrapping ml-worker.

Single internal `_call_ml` adapter centralizes:
  - timeout handling
  - 503 (model not ready) vs 5xx vs network error
  - logging

Public methods are 2-3 lines each: build payload, call _call_ml, validate
response into a typed Pydantic model. Returns None on any non-200 (graceful
degrade so callers can fall back without try/except).
"""
from __future__ import annotations

from typing import Any, Type, TypeVar

import httpx
from loguru import logger
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.schemas.ml_response import (
    FridgeResult,
    HealthyResult,
    NutriScorePrediction,
    SwapResult,
    TrainResult,
)

T = TypeVar("T", bound=BaseModel)


class MLClient:
    """Use as `async with MLClient() as ml:` for connection reuse."""

    def __init__(self) -> None:
        self.base = settings.ML_WORKER_URL.rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "MLClient":
        # 90s default — HF Spaces free tier can take ~60s to wake from sleep
        self._client = httpx.AsyncClient(base_url=self.base, timeout=90.0)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        assert self._client, "Use `async with MLClient()` first"
        return self._client

    # ----- internal adapter -----

    async def _call_ml(
        self,
        method: str,
        path: str,
        *,
        timeout: float | None = None,
        **httpx_kwargs: Any,
    ) -> dict[str, Any] | None:
        """Single point for HTTP + error handling.

        Returns parsed JSON dict on 200, or None on:
        - 503 (ml-worker not trained yet) — expected, log debug
        - 4xx/5xx — log warning + return None
        - network/timeout — log warning + return None
        """
        try:
            kwargs = dict(httpx_kwargs)
            if timeout is not None:
                kwargs["timeout"] = timeout
            r = await self.client.request(method, path, **kwargs)

            if r.status_code == 503:
                logger.debug(f"ml-worker 503 on {method} {path} (model not ready)")
                return None
            if r.status_code >= 400:
                logger.warning(f"ml-worker {r.status_code} on {method} {path}: {r.text[:200]}")
                return None
            return r.json()
        except httpx.HTTPError as e:
            logger.warning(f"ml-worker network error on {method} {path}: {e}")
            return None

    @staticmethod
    def _validate(model: Type[T], data: dict | None) -> T | None:
        if data is None:
            return None
        try:
            return model.model_validate(data)
        except ValidationError as e:
            logger.warning(f"ml-worker response shape mismatch ({model.__name__}): {e}")
            return None

    # ----- Predict -----

    async def predict_nutriscore(self, macros: dict[str, float]) -> NutriScorePrediction | None:
        data = await self._call_ml("POST", "/predict/nutriscore", json=macros)
        return self._validate(NutriScorePrediction, data)

    # ----- Recommendations -----

    async def smart_swap(
        self,
        food_name: str | None,
        allergies: list[str],
        top_k: int = 3,
        food_id: int | None = None,
    ) -> SwapResult | None:
        params: dict = {"allergies": allergies, "top_k": top_k}
        if food_id is not None:
            params["food_id"] = food_id
        if food_name is not None:
            params["food_name"] = food_name
        data = await self._call_ml("GET", "/recommendations/swap", params=params)
        return self._validate(SwapResult, data)

    async def healthy_recommend(
        self, max_cal: float, allergies: list[str], top_k: int = 3,
    ) -> HealthyResult | None:
        data = await self._call_ml("GET", "/recommendations/healthy", params={
            "max_cal": max_cal, "allergies": allergies, "top_k": top_k,
        })
        return self._validate(HealthyResult, data)

    # ----- Chatbot (Smart Fridge only — main chat now uses DietitianAIClient) -----

    async def fridge(self, text: str, max_cal: float = 500) -> FridgeResult | None:
        data = await self._call_ml(
            "POST", "/chat/fridge", json={"text": text, "max_cal": max_cal},
        )
        return self._validate(FridgeResult, data)


    async def suggest_recipe(self, dish_name: str) -> dict | None:
        """Ask ml-worker to suggest ingredients for a Vietnamese dish via Gemini.

        Returns a dict matching AISuggestOut schema, or None on failure.
        """
        return await self._call_ml(
            "POST", "/chat/suggest-recipe",
            json={"dish_name": dish_name},
            timeout=60.0,  # Gemini can be slow
        )

    # ----- Admin (raises on error - admin actions are explicit) -----

    async def trigger_train(self, admin_token: str) -> TrainResult:
        r = await self.client.post(
            "/admin/train",
            headers={"X-Ml-Admin-Token": admin_token},
            timeout=300.0,
        )
        r.raise_for_status()
        return TrainResult.model_validate(r.json())
