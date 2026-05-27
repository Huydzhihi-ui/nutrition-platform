"""ML Worker - FastAPI entrypoint."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger

from app.api import api_router
from app.core.config import settings
from app.core.database import engine
from app.core.state import state
from app.schemas.common import HealthOut
from app.services import ai_engine, chatbot


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 Starting {settings.PROJECT_NAME}")

    # Configure Gemini for recipe suggestion endpoint
    chatbot.configure_gemini()

    # Try auto-train if foods table has data; otherwise wait for /admin/train
    try:
        await ai_engine.train_all()
        logger.success("✅ Auto-trained on startup")
    except RuntimeError as e:
        logger.warning(f"⚠️ Auto-train skipped: {e}. Trigger /admin/train after seeding.")
    except Exception as e:
        logger.error(f"❌ Auto-train failed: {e}. Worker is up but inference will 503.")

    yield

    logger.info("👋 Shutting down ml-worker")
    await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Personalized Nutrition - AI/ML inference service",
    version="0.1.0",
    lifespan=lifespan,
)


app.include_router(api_router)


@app.get("/health", response_model=HealthOut, tags=["meta"])
def health():
    return {
        "status": "ok",
        "is_trained": state.is_trained,
        "has_embedder": False,
        "has_faiss": False,
        "metrics": state.train_metrics,
    }


@app.get("/", tags=["meta"])
def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": "0.1.0",
        "docs": "/docs",
    }
