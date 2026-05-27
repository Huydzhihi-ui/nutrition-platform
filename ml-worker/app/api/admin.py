"""Admin endpoints - protected by ML_ADMIN_TOKEN header."""
import asyncio

from fastapi import APIRouter, Header, HTTPException, status

from app.core.config import settings
from app.schemas.common import TrainOut
from app.services import ai_engine, chatbot

router = APIRouter()
_train_lock = asyncio.Lock()


def _check_admin(x_ml_admin_token: str | None) -> None:
    if not x_ml_admin_token or x_ml_admin_token != settings.ML_ADMIN_TOKEN:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid ML admin token")


@router.post("/train", response_model=TrainOut)
async def train(x_ml_admin_token: str | None = Header(default=None)):
    """Run full training pipeline:
        1. Load foods from Postgres
        2. Train KMeans + LR + 2 MLPClassifier

    Long-running (~30-60s on full dataset). Should be triggered after seed.
    """
    _check_admin(x_ml_admin_token)
    if _train_lock.locked():
        raise HTTPException(status.HTTP_409_CONFLICT, "Training is already running")

    async with _train_lock:
        metrics = await ai_engine.train_all()
        # Local SBERT/FAISS RAG was removed when the main chatbot moved to the
        # external Dietitian AI service. Keep compatibility with older workers
        # that still ship a builder without making current retrains fail.
        rag_builder = getattr(chatbot, "build_rag_index", None)
        if callable(rag_builder):
            rag_metrics = await asyncio.to_thread(rag_builder)
            metrics.update(rag_metrics)
        else:
            metrics["rag_status"] = "not_used_external_dietitian_ai"
        return {"metrics": metrics}
