"""Admin-only endpoints: seed CSV, retrain ml-worker, register Debezium."""
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AdminUser
from app.models.food import Food
from app.services.cdc_consumer import CDCConsumer
from app.services.ml_client import MLClient
from app.seed.seed_foods import run_seed

router = APIRouter()


@router.post("/seed")
async def seed_foods(_: AdminUser):
    """Load 5 CSV files into foods table. Idempotent (skips if populated).
    Long-running (~3-5 min). Returns count summary.
    """
    try:
        result = await run_seed(skip_if_populated=True)
        return {"status": "ok", **result}
    except FileNotFoundError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    except Exception as e:
        logger.exception("Seed failed")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"Seed failed: {e}")


@router.post("/retrain")
async def retrain_ml_worker(_: AdminUser):
    """Trigger ml-worker /admin/train. Long-running."""
    async with MLClient() as ml:
        try:
            result = await ml.trigger_train(settings.ML_ADMIN_TOKEN)
            return {"status": "ok", "metrics": result.metrics}
        except httpx.HTTPStatusError as e:
            detail = e.response.text[:500] if e.response is not None else str(e)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"ml-worker train failed: {detail}")
        except httpx.HTTPError as e:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"ml-worker train failed: {e}")


@router.get("/ml/health")
async def ml_worker_health(_: AdminUser):
    """Proxy ml-worker health through backend.

    The admin UI should not depend on exposing ml-worker directly to the host
    browser; backend can always reach it on the Docker network.
    """
    async with httpx.AsyncClient(base_url=settings.ML_WORKER_URL, timeout=5.0) as client:
        try:
            resp = await client.get("/health")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            return {
                "status": "offline",
                "is_trained": False,
                "has_embedder": False,
                "has_faiss": False,
                "metrics": {},
                "detail": str(e),
            }


@router.post("/debezium/register")
async def register_debezium(_: AdminUser):
    """Register the Postgres CDC connector with Debezium Connect.
    Idempotent — returns 200 if already exists.
    """
    connector_name = settings.DEBEZIUM_CONNECTOR_NAME

    payload = {
        "name": connector_name,
        "config": {
            "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
            "tasks.max": "1",
            "database.hostname": settings.DEBEZIUM_DATABASE_HOST,
            "database.port": str(settings.DEBEZIUM_DATABASE_PORT),
            "database.user": settings.DEBEZIUM_DATABASE_USER,
            "database.password": settings.DEBEZIUM_DATABASE_PASSWORD,
            "database.dbname": settings.DEBEZIUM_DATABASE_DBNAME,
            "topic.prefix": settings.DEBEZIUM_TOPIC_PREFIX,
            "plugin.name": "pgoutput",
            "publication.name": settings.DEBEZIUM_PUBLICATION_NAME,
            "publication.autocreate.mode": "disabled",
            "slot.name": settings.DEBEZIUM_SLOT_NAME,
            "table.include.list": "public.meal_logs,public.custom_foods,public.user_profiles,public.foods",
            "snapshot.mode": "initial",
            "tombstones.on.delete": "false",
            "decimal.handling.mode": "double",
            "time.precision.mode": "connect",
            "transforms": "unwrap",
            "transforms.unwrap.type": "io.debezium.transforms.ExtractNewRecordState",
            "transforms.unwrap.drop.tombstones": "false",
            "transforms.unwrap.delete.handling.mode": "rewrite",
            "transforms.unwrap.add.fields": "op,source.ts_ms",
        },
    }

    async with httpx.AsyncClient(base_url=settings.DEBEZIUM_URL, timeout=30.0) as client:
        # Check if already exists
        resp = await client.get(f"/connectors/{connector_name}")
        if resp.status_code == 200:
            status_resp = await client.get(f"/connectors/{connector_name}/status")
            return {"status": "already_registered", "connector_status": status_resp.json()}

        # Otherwise create
        resp = await client.post("/connectors", json=payload)
        if resp.status_code not in (200, 201):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                                f"Debezium register failed: {resp.status_code} {resp.text}")
        return {"status": "registered", "connector": resp.json()}


@router.get("/debezium/status")
async def debezium_status(_: AdminUser):
    """Get current connector status from Debezium Connect."""
    async with httpx.AsyncClient(base_url=settings.DEBEZIUM_URL, timeout=10.0) as client:
        resp = await client.get(f"/connectors/{settings.DEBEZIUM_CONNECTOR_NAME}/status")
        if resp.status_code == 404:
            return {"registered": False}
        return {"registered": True, "details": resp.json()}


@router.get("/cdc/events")
async def list_cdc_events(_: AdminUser, limit: int = 20):
    """Last N CDC events processed by the consumer (for demo/debugging).

    Each event = {topic, op (c/u/d/r), source_ts, received_at, payload}.
    """
    return {"events": CDCConsumer.recent_events(limit=limit)}


@router.get("/cdc/counters")
async def cdc_counters(_: AdminUser):
    """Aggregate counts: total events, per-topic, per-op."""
    return CDCConsumer.counters()


@router.get("/data-quality")
async def data_quality(
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Coverage stats for foods table — missing fields, bilingual completeness."""
    row = (await db.execute(
        select(
            func.count().label("total"),
            func.count(Food.calories).label("has_calories"),
            func.count(Food.protein_g).label("has_protein"),
            func.count(Food.fat_g).label("has_fat"),
            func.count(Food.carbs_g).label("has_carbs"),
            func.count(Food.health_score).label("has_health_score"),
            func.count(Food.nutriscore_grade).label("has_nutriscore"),
            func.count(Food.food_name_en).label("has_food_name_en"),
            func.count(Food.search_aliases).label("has_search_aliases"),
            func.count(Food.food_name_vi).label("has_food_name_vi"),
        )
    )).one()

    total = row.total or 1

    def pct(n: int) -> float:
        return round(n / total * 100, 1)

    return {
        "total_foods": row.total,
        "fields": [
            {"field": "calories",        "present": row.has_calories,       "missing": row.total - row.has_calories,       "pct": pct(row.has_calories)},
            {"field": "protein_g",       "present": row.has_protein,        "missing": row.total - row.has_protein,        "pct": pct(row.has_protein)},
            {"field": "fat_g",           "present": row.has_fat,            "missing": row.total - row.has_fat,            "pct": pct(row.has_fat)},
            {"field": "carbs_g",         "present": row.has_carbs,          "missing": row.total - row.has_carbs,          "pct": pct(row.has_carbs)},
            {"field": "health_score",    "present": row.has_health_score,   "missing": row.total - row.has_health_score,   "pct": pct(row.has_health_score)},
            {"field": "nutriscore_grade","present": row.has_nutriscore,     "missing": row.total - row.has_nutriscore,     "pct": pct(row.has_nutriscore)},
            {"field": "food_name_vi",    "present": row.has_food_name_vi,   "missing": row.total - row.has_food_name_vi,   "pct": pct(row.has_food_name_vi)},
            {"field": "food_name_en",    "present": row.has_food_name_en,   "missing": row.total - row.has_food_name_en,   "pct": pct(row.has_food_name_en)},
            {"field": "search_aliases",  "present": row.has_search_aliases, "missing": row.total - row.has_search_aliases, "pct": pct(row.has_search_aliases)},
        ],
    }
