"""Controlled adult energy-goal helpers.

No DB, no external services - safe to call from API handlers.
"""
from app.models.user import ActivityLevel, Gender, Goal


_ADULT_PAL = {
    # FAO/WHO/UNU 2004 adult lifestyle examples:
    # sedentary/light 1.53, active/moderately active 1.76,
    # vigorous/vigorously active 2.25.
    ActivityLevel.NONE: 1.53,
    ActivityLevel.LIGHT: 1.53,
    ActivityLevel.MODERATE: 1.76,
    ActivityLevel.ACTIVE: 2.25,
}


def calculate_bmr(weight_kg: float, height_cm: float, age: int, gender: Gender) -> float:
    """Estimate adult BMR with FAO/WHO/UNU 2004 retained Schofield equations.

    ``height_cm`` stays in the signature for existing callers, but these
    weight-based adult equations do not use it.
    """
    if age < 18:
        raise ValueError("Adult energy engine requires age >= 18.")
    if gender == Gender.MALE:
        if age < 30:
            return 15.057 * weight_kg + 692.2
        if age < 60:
            return 11.472 * weight_kg + 873.1
        return 11.711 * weight_kg + 587.7
    if age < 30:
        return 14.818 * weight_kg + 486.6
    if age < 60:
        return 8.126 * weight_kg + 845.6
    return 9.082 * weight_kg + 658.5


def calculate_tdee(bmr: float, activity: ActivityLevel) -> float:
    return round(bmr * _ADULT_PAL[activity])


def calculate_target_cal(tdee: float, goal: Goal) -> float:
    """Return controlled maintenance energy.

    The current controlled engine does not prescribe calorie deficits or
    surpluses for weight-change goals. Users can set a daily calorie goal, but
    that remains user-entered data until a reviewed weight-change policy exists.
    """
    return tdee


def compute_all(
    weight_kg: float, height_cm: float, age: int, gender: Gender,
    activity: ActivityLevel, goal: Goal,
) -> dict[str, float]:
    bmr = calculate_bmr(weight_kg, height_cm, age, gender)
    tdee = calculate_tdee(bmr, activity)
    target = calculate_target_cal(tdee, goal)
    return {"bmr": round(bmr, 1), "tdee": tdee, "target_cal": target}
