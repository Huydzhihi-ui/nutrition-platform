"""Aggregates ml-worker routers."""
from fastapi import APIRouter

from app.api import predict, recommendations, chatbot, admin

api_router = APIRouter()
api_router.include_router(predict.router, prefix="/predict", tags=["predict"])
api_router.include_router(recommendations.router, prefix="/recommendations", tags=["recommendations"])
api_router.include_router(chatbot.router, prefix="/chat", tags=["chat"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
