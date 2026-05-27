"""Unit tests for controlled adult energy engine.

Tests are vertical slices: each test asserts ONE behavior of the public
interface (calculate_bmr, calculate_tdee, calculate_target_cal, compute_all).
"""
import pytest

from app.models.user import ActivityLevel, Gender, Goal
from app.services.medical_engine import (
    calculate_bmr,
    calculate_target_cal,
    calculate_tdee,
    compute_all,
)


pytestmark = pytest.mark.unit


class TestBMR:
    """BMR uses adult FAO/WHO/UNU retained Schofield weight equations."""

    def test_male_70kg_175cm_25yr(self):
        assert calculate_bmr(70, 175, 25, Gender.MALE) == 1746.19

    def test_female_55kg_160cm_22yr(self):
        assert calculate_bmr(55, 160, 22, Gender.FEMALE) == pytest.approx(1301.59)

    def test_children_are_out_of_controlled_scope(self):
        with pytest.raises(ValueError, match="age >= 18"):
            calculate_bmr(45, 150, 17, Gender.FEMALE)


class TestTDEE:
    """TDEE = BMR × adult PAL (rounded)."""

    def test_sedentary_multiplier(self):
        assert calculate_tdee(1000, ActivityLevel.NONE) == 1530

    def test_light_multiplier(self):
        assert calculate_tdee(1000, ActivityLevel.LIGHT) == 1530

    def test_moderate_multiplier(self):
        assert calculate_tdee(1000, ActivityLevel.MODERATE) == 1760

    def test_active_multiplier(self):
        assert calculate_tdee(1000, ActivityLevel.ACTIVE) == 2250


class TestTargetCal:
    """Current target stays at maintenance until weight-change policy is reviewed."""

    def test_maintain_returns_tdee_unchanged(self):
        assert calculate_target_cal(2000, Goal.MAINTAIN) == 2000

    def test_lose_does_not_apply_unreviewed_deficit(self):
        assert calculate_target_cal(2000, Goal.LOSE) == 2000

    def test_gain_does_not_apply_unreviewed_surplus(self):
        assert calculate_target_cal(2000, Goal.GAIN) == 2000


class TestComputeAll:
    """compute_all() composes BMR → TDEE → target into a single dict."""

    def test_female_22yr_55kg_light_lose_keeps_maintenance_target(self):
        result = compute_all(
            weight_kg=55, height_cm=160, age=22,
            gender=Gender.FEMALE,
            activity=ActivityLevel.LIGHT,
            goal=Goal.LOSE,
        )
        assert result == {"bmr": 1301.6, "tdee": 1991, "target_cal": 1991}

    def test_returns_three_keys(self):
        result = compute_all(70, 175, 25, Gender.MALE, ActivityLevel.MODERATE, Goal.MAINTAIN)
        assert set(result.keys()) == {"bmr", "tdee", "target_cal"}
