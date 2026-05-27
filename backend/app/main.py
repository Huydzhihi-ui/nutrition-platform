"""Nutrition Platform - FastAPI entrypoint."""
import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import engine
from app.services.cdc_consumer import CDCConsumer

def _debezium_connector_payload() -> dict:
    """Build Debezium connector config from environment-backed settings."""
    return {
        "name": settings.DEBEZIUM_CONNECTOR_NAME,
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


async def _wakeup_ml_worker(delay: float = 3.0) -> None:
    """Ping ML Worker on startup so the local service is ready before first use."""
    await asyncio.sleep(delay)
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            r = await client.get(f"{settings.ML_WORKER_URL}/health")
            if r.status_code == 200:
                logger.success(f"✅ ML Worker awake: {r.json().get('status')}")
            else:
                logger.warning(f"⚠️ ML Worker ping returned HTTP {r.status_code}")
    except Exception as exc:
        logger.warning(f"⚠️ ML Worker wake-up ping failed: {exc}")


async def _auto_register_debezium(delay: float = 5.0, retries: int = 3) -> None:
    """Register Debezium connector automatically on startup.

    Waits *delay* seconds (giving Debezium time to fully boot), then tries to
    register up to *retries* times with *delay* seconds between each attempt.
    Idempotent — skips silently if the connector already exists.
    Non-fatal — logs an error but never crashes the app.
    """
    await asyncio.sleep(delay)
    for attempt in range(1, retries + 1):
        try:
            async with httpx.AsyncClient(base_url=settings.DEBEZIUM_URL, timeout=15.0) as client:
                # --- Idempotency check ---
                check = await client.get(f"/connectors/{settings.DEBEZIUM_CONNECTOR_NAME}")
                if check.status_code == 200:
                    logger.info(
                        "✅ Debezium connector already registered — auto-register skipped."
                    )
                    return

                # --- Register ---
                resp = await client.post("/connectors", json=_debezium_connector_payload())
                if resp.status_code in (200, 201):
                    logger.success(
                        f"✅ Debezium connector registered automatically "
                        f"(attempt {attempt}/{retries})."
                    )
                    return

                logger.warning(
                    f"⚠️  Debezium auto-register attempt {attempt}/{retries} "
                    f"failed: HTTP {resp.status_code} — {resp.text[:200]}"
                )
        except Exception as exc:
            logger.warning(
                f"⚠️  Debezium auto-register attempt {attempt}/{retries} "
                f"error: {exc}"
            )

        if attempt < retries:
            await asyncio.sleep(delay)

    logger.error(
        "❌ Debezium connector auto-register failed after all retries. "
        "Use POST /api/v1/admin/debezium/register to register manually."
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 Starting {settings.PROJECT_NAME} ({settings.ENVIRONMENT})")

    # Boot CDC consumer in background. Non-fatal if Kafka not ready.
    cdc_task: asyncio.Task | None = None
    cdc = CDCConsumer()
    if settings.CDC_ENABLED:
        try:
            await cdc.start()
            cdc_task = asyncio.create_task(cdc.consume_loop(), name="cdc-consumer")
            logger.success("📡 CDC consumer task spawned")
        except Exception as e:
            logger.warning(f"⚠️ CDC consumer failed to start: {e}. App will run without CDC.")
    else:
        logger.info("📡 CDC consumer disabled by CDC_ENABLED=false")

    # Warm up ML Worker before the first recommendation/chat request.
    asyncio.create_task(_wakeup_ml_worker(delay=3.0), name="ml-worker-wakeup")
    logger.info("⏳ ML Worker wake-up ping scheduled")

    # Auto-register Debezium connector so it survives docker compose restarts
    # without manual intervention. Runs after CDC consumer is up.
    if settings.CDC_ENABLED and settings.DEBEZIUM_AUTO_REGISTER:
        asyncio.create_task(
            _auto_register_debezium(delay=5.0, retries=3),
            name="debezium-auto-register",
        )
        logger.info("⏳ Debezium auto-register task scheduled (5 s delay, 3 retries)")

    yield

    logger.info("👋 Shutting down")
    if cdc_task is not None:
        cdc_task.cancel()
        try:
            await cdc_task
        except asyncio.CancelledError:
            pass
    try:
        await cdc.stop()
    except Exception:
        pass
    await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Personalized Nutrition Platform with CDC pipeline",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    lifespan=lifespan,
)

# CORS - frontend Next.js dev/prod origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["meta"])
async def health():
    """Liveness probe - không kiểm tra DB để tránh false negative khi DB busy."""
    return {"status": "ok", "service": settings.PROJECT_NAME}


@app.get("/", tags=["meta"])
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": "0.1.0",
        "docs": "/docs",
        "api": settings.API_V1_PREFIX,
    }
