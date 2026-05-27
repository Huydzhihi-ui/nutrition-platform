"""Chatbot endpoints (Smart Fridge NLP + Recipe suggestion via Gemini)."""
from fastapi import APIRouter, HTTPException, status

from app.schemas.common import FridgeIn, RecipeSuggestionIn, RecipeSuggestionOut
from app.services import chatbot

router = APIRouter()


@router.post("/fridge")
def fridge(payload: FridgeIn):
    try:
        return chatbot.smart_fridge(payload.text, payload.max_cal)
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))


@router.post("/suggest-recipe", response_model=RecipeSuggestionOut)
def suggest_recipe(payload: RecipeSuggestionIn):
    """Use Gemini to suggest typical ingredients for a Vietnamese dish."""
    try:
        return chatbot.suggest_recipe(payload.dish_name)
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    except Exception as e:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"Gemini error: {e}")
