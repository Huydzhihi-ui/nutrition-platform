"""Aggregates all v1 routers."""
from fastapi import APIRouter

from app.api.v1 import auth, users, foods, meals, chatbot, recommendations, admin, recipes, db_admin, profile, admin_users, admin_system, oauth

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(oauth.router, prefix="/auth", tags=["oauth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(profile.router, prefix="/users", tags=["profile"])
api_router.include_router(foods.router, prefix="/foods", tags=["foods"])
api_router.include_router(meals.router, prefix="/meals", tags=["meals"])
api_router.include_router(recipes.router, prefix="/recipes", tags=["recipes"])
api_router.include_router(chatbot.router, prefix="/chat", tags=["chat"])
api_router.include_router(recommendations.router, prefix="/recommendations", tags=["recommendations"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(db_admin.router, prefix="/admin", tags=["admin-db"])
api_router.include_router(admin_users.router, prefix="/admin", tags=["admin-users"])
api_router.include_router(admin_system.router, prefix="/admin", tags=["admin-system"])
