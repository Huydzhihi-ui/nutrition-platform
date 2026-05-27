"""Import all models so Alembic autogenerate sees them."""
from app.models.user import User, UserProfile, UserRole, ActivityLevel, Gender, Goal
from app.models.food import Food, CustomFood
from app.models.meal_log import MealLog, MealType, DailyGoal, WeightLog, FastingLog
from app.models.chat import ChatSession, ChatMessage, ChatRole
from app.models.recipe import Recipe, RecipeIngredient, RecipeSource
from app.models.password_reset import PasswordResetToken
from app.models.food_rating import FoodRating
from app.models.weekly_menu import SavedWeeklyMenu

__all__ = [
    "User", "UserProfile", "UserRole", "ActivityLevel", "Gender", "Goal",
    "Food", "CustomFood",
    "MealLog", "MealType", "DailyGoal", "WeightLog", "FastingLog",
    "ChatSession", "ChatMessage", "ChatRole",
    "Recipe", "RecipeIngredient", "RecipeSource",
    "PasswordResetToken",
    "FoodRating",
    "SavedWeeklyMenu",
]
