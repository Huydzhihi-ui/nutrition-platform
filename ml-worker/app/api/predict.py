"""Inference endpoints."""
from fastapi import APIRouter, HTTPException, status

from app.schemas.common import CategoryOut, Macros, NutriScoreOut
from app.services import ai_engine

router = APIRouter()


@router.post("/nutriscore", response_model=NutriScoreOut)
def predict_nutriscore(macros: Macros):
    try:
        return ai_engine.predict_nutriscore(macros.model_dump())
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))


@router.post("/category", response_model=CategoryOut)
def predict_category(macros: Macros):
    try:
        return ai_engine.predict_category(macros.model_dump())
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
