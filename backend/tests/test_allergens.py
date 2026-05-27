"""Unit tests for centralized allergen module.

Verifies the public interface (Allergen, check_allergen_conflict, format_alert)
without coupling to implementation. Works against the same module both
backend and ml-worker import.
"""
import pytest

from app.core.allergens import (
    Allergen,
    ALL_ALLERGENS,
    check_allergen_conflict,
    format_alert,
)


pytestmark = pytest.mark.unit


class TestAllergenEnum:
    def test_six_canonical_allergens(self):
        assert len(ALL_ALLERGENS) == 6
        names = {a.name for a in Allergen}
        assert names == {"GLUTEN", "DAIRY", "NUTS", "SOY", "EGGS", "FISH"}

    def test_value_matches_food_column_name(self):
        """Enum values must equal Food model boolean column names exactly,
        otherwise getattr/dict-lookup will silently fail."""
        assert Allergen.GLUTEN.value == "contains_gluten"
        assert Allergen.DAIRY.value == "contains_dairy"
        assert Allergen.FISH.value == "contains_fish"


class TestCheckAllergenConflictWithDict:
    """Behavior with Mapping inputs (DataFrame row, JSON payload)."""

    def test_empty_user_allergies_returns_none(self):
        food = {"contains_gluten": True, "contains_dairy": True}
        assert check_allergen_conflict(food, []) is None

    def test_user_allergic_to_gluten_and_food_has_gluten_returns_gluten(self):
        food = {"contains_gluten": True, "contains_dairy": False}
        assert check_allergen_conflict(food, ["contains_gluten"]) == Allergen.GLUTEN

    def test_user_allergic_to_gluten_but_food_has_only_dairy_returns_none(self):
        food = {"contains_gluten": False, "contains_dairy": True}
        assert check_allergen_conflict(food, ["contains_gluten"]) is None

    def test_food_with_no_allergen_fields_is_safe(self):
        """Missing fields should default to False (safe)."""
        assert check_allergen_conflict({}, ["contains_gluten"]) is None

    def test_returns_first_conflict_when_multiple(self):
        """If multiple allergies match, returns the first one in enum order
        (GLUTEN, DAIRY, NUTS, SOY, EGGS, FISH)."""
        food = {"contains_gluten": True, "contains_dairy": True}
        result = check_allergen_conflict(food, ["contains_dairy", "contains_gluten"])
        # GLUTEN is first in enum iteration order
        assert result == Allergen.GLUTEN


class TestCheckAllergenConflictWithObject:
    """Behavior with object inputs (SQLAlchemy Food model)."""

    def test_works_with_object_attribute_access(self):
        class FakeFood:
            contains_gluten = True
            contains_dairy = False
            contains_nuts = False
            contains_soy = False
            contains_eggs = False
            contains_fish = False

        assert check_allergen_conflict(FakeFood(), ["contains_gluten"]) == Allergen.GLUTEN

    def test_object_missing_attribute_treated_as_false(self):
        class MinimalFood:
            contains_gluten = True
            # other fields missing

        # User allergic to fish but FakeFood has no contains_fish attr → safe
        assert check_allergen_conflict(MinimalFood(), ["contains_fish"]) is None


class TestFormatAlert:
    def test_gluten_alert_label(self):
        assert format_alert(Allergen.GLUTEN) == "DỊ ỨNG: GLUTEN"

    def test_dairy_alert_label(self):
        assert format_alert(Allergen.DAIRY) == "DỊ ỨNG: DAIRY"

    def test_uppercase_format(self):
        for a in Allergen:
            label = format_alert(a)
            assert label.startswith("DỊ ỨNG: ")
            assert label.split(": ")[1].isupper()
