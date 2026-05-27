"""Dashboard schemas — Apple Health-style breakdowns."""
from datetime import date as date_type
from pydantic import BaseModel


class DayBreakdown(BaseModel):
    """One day's totals — used for week/month time series."""
    date: date_type
    calories: float
    protein_g: float
    fat_g: float
    net_carbs_g: float
    log_count: int


class MealTypeBreakdown(BaseModel):
    meal_type: str
    calories: float
    count: int


class TimeRangeDashboardOut(BaseModel):
    """Aggregate stats over a time period (today / week / month)."""
    period: str
    start_date: date_type
    end_date: date_type
    target_cal: float | None

    # Today's snapshot (most-recent day in range)
    today_calories: float
    today_protein_g: float
    today_fat_g: float
    today_net_carbs_g: float
    today_remaining: float | None
    today_log_count: int

    # Period totals
    total_calories: float
    avg_daily_calories: float
    days_logged: int

    # Time-series (one entry per day in range)
    daily: list[DayBreakdown]

    # Today's distribution by meal
    by_meal_today: list[MealTypeBreakdown]


class Highlight(BaseModel):
    icon: str
    title: str
    description: str
    kind: str  # 'achievement' | 'warning' | 'info'


class HighlightsOut(BaseModel):
    streak_days: int
    best_nutriscore_today: str | None
    highest_cal_meal_today: str | None
    items: list[Highlight]


class HealthScoreComponent(BaseModel):
    key: str
    label: str
    score: float
    max_score: float
    detail: str


class DailyHealthScoreOut(BaseModel):
    date: date_type
    score: int
    label: str
    target_cal: float
    consumed_cal: float
    log_count: int
    allergy_alert_count: int
    components: list[HealthScoreComponent]
