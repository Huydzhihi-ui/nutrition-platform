"""User + Profile schemas."""
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import ActivityLevel, Gender, Goal, UserRole


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str | None
    role: UserRole
    is_active: bool
    created_at: datetime


class ProfileIn(BaseModel):
    weight_kg: float = Field(gt=0, lt=500)
    height_cm: float = Field(gt=0, lt=300)
    age: int = Field(ge=10, le=120)
    gender: Gender
    activity_level: ActivityLevel = ActivityLevel.LIGHT
    goal: Goal = Goal.MAINTAIN
    allergies: list[str] = []
    dietary_restrictions: list[str] = []
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=255)


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)
    bmr: float | None
    tdee: float | None
    target_cal: float | None
