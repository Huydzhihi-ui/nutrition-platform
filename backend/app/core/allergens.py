"""Centralized allergen vocabulary + safety check.

Single source of truth for allergen field names and detection logic.
Both backend and ml-worker should use this enum to refer to allergens
instead of hardcoded strings like "contains_gluten" scattered across code.
"""
from enum import StrEnum
from typing import Any, Mapping


class Allergen(StrEnum):
    """Maps 1:1 to Food model boolean column names."""
    GLUTEN = "contains_gluten"
    DAIRY = "contains_dairy"
    NUTS = "contains_nuts"
    SOY = "contains_soy"
    EGGS = "contains_eggs"
    FISH = "contains_fish"


ALL_ALLERGENS: tuple[Allergen, ...] = tuple(Allergen)


def check_allergen_conflict(
    food: Any | Mapping[str, Any],
    user_allergies: list[str],
) -> Allergen | None:
    """Return the first Allergen that BOTH:
      (a) food contains (boolean field is True), AND
      (b) user is allergic to (in user_allergies list).

    Returns None if no conflict — food is safe to eat.

    Works with:
    - SQLAlchemy Food model (uses getattr)
    - dict / Mapping (e.g. DataFrame row, JSON)

    Args:
        food: Food model instance OR dict-like with allergen boolean fields
        user_allergies: list of allergen strings (e.g. ["contains_gluten"])
    """
    if not user_allergies:
        return None

    # Normalize inputs to a set of Allergen enum members
    user_set: set[str] = set(user_allergies)

    for allergen in ALL_ALLERGENS:
        if allergen.value not in user_set:
            continue

        # Read the boolean field from food (works for both ORM + dict)
        if isinstance(food, Mapping):
            value = food.get(allergen.value, False)
        else:
            value = getattr(food, allergen.value, False)

        if bool(value):
            return allergen

    return None


def format_alert(allergen: Allergen) -> str:
    """User-facing Vietnamese alert label, e.g. 'DỊ ỨNG: GLUTEN'."""
    short = allergen.name  # 'GLUTEN', 'DAIRY', ...
    return f"DỊ ỨNG: {short}"
