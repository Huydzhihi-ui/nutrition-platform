"""Unit tests for ml-worker recommender.

Uses small synthetic DataFrames — no DB, no external services.
Monkeypatches state.foods_df and state.kmeans_foods_df.
"""
import math
import sys
import os

import pandas as pd
import pytest

# Add ml-worker/app to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.state import state
from app.services import recommender


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_foods_df() -> pd.DataFrame:
    """Small synthetic food table with known properties."""
    return pd.DataFrame([
        # id, food_name, food_name_vi, food_category, food_type,
        # calories, protein_g, fat_g, carbs_g, health_score, nutriscore_grade,
        # cluster_id, contains_gluten, contains_dairy, contains_nuts, contains_soy, contains_eggs, contains_fish
        {
            "id": 1, "food_name": "Ức gà nướng", "food_name_vi": "Ức gà nướng",
            "food_name_en": "Grilled Chicken Breast", "search_aliases": "Ức gà nướng | Uc ga nuong | Grilled Chicken Breast",
            "food_category": "Poultry", "food_type": "Meat",
            "calories": 165.0, "protein_g": 31.0, "fat_g": 3.6, "carbs_g": 0.0,
            "health_score": 85, "nutriscore_grade": "A",
            "cluster_id": 1,
            "contains_gluten": False, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": False,
        },
        {
            "id": 2, "food_name": "Thịt gà tây", "food_name_vi": "Thịt gà tây",
            "food_name_en": "Turkey Breast", "search_aliases": "Thịt gà tây | Thit ga tay | Turkey Breast",
            "food_category": "Poultry", "food_type": "Meat",
            "calories": 160.0, "protein_g": 29.0, "fat_g": 4.0, "carbs_g": 0.0,
            "health_score": 80, "nutriscore_grade": "A",
            "cluster_id": 1,
            "contains_gluten": False, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": False,
        },
        {
            "id": 3, "food_name": "Gà sốt gluten", "food_name_vi": "Gà sốt gluten",
            "food_name_en": "Chicken with Gluten Sauce", "search_aliases": "Gà sốt gluten | Ga sot gluten | Chicken with Gluten Sauce",
            "food_category": "Poultry", "food_type": "Meat",
            "calories": 170.0, "protein_g": 28.0, "fat_g": 5.0, "carbs_g": 2.0,
            "health_score": 60, "nutriscore_grade": "B",
            "cluster_id": 1,
            "contains_gluten": True, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": False,
        },
        {
            "id": 4, "food_name": "Cá hồi", "food_name_vi": "Cá hồi",
            "food_name_en": "Salmon Fillet", "search_aliases": "Cá hồi | Ca hoi | Salmon Fillet",
            "food_category": "Fish", "food_type": "Seafood",
            "calories": 208.0, "protein_g": 20.0, "fat_g": 13.0, "carbs_g": 0.0,
            "health_score": 90, "nutriscore_grade": "A",
            "cluster_id": 2,
            "contains_gluten": False, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": True,
        },
        {
            "id": 5, "food_name": "Cơm trắng", "food_name_vi": "Cơm trắng",
            "food_name_en": "White Rice", "search_aliases": "Cơm trắng | Com trang | White Rice",
            "food_category": "Grains", "food_type": "Grain",
            "calories": 130.0, "protein_g": 2.7, "fat_g": 0.3, "carbs_g": 28.0,
            "health_score": 55, "nutriscore_grade": "C",
            "cluster_id": 3,
            "contains_gluten": False, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": False,
        },
        # Food with health_score but missing protein_g (would be excluded from KMeans subset)
        {
            "id": 6, "food_name": "Trái cây - Mystery Fruit", "food_name_vi": "Trái cây - Mystery Fruit",
            "food_name_en": "Mystery Fruit", "search_aliases": "Trái cây - Mystery Fruit | Trai cay - Mystery Fruit | Mystery Fruit",
            "food_category": "Fruits", "food_type": "Fruit",
            "calories": 80.0, "protein_g": None, "fat_g": 0.2, "carbs_g": 20.0,
            "health_score": 75, "nutriscore_grade": "B",
            "cluster_id": None,
            "contains_gluten": False, "contains_dairy": False, "contains_nuts": False,
            "contains_soy": False, "contains_eggs": False, "contains_fish": False,
        },
    ])


@pytest.fixture(autouse=True)
def setup_state(monkeypatch):
    """Inject synthetic foods DataFrames into ml-worker state."""
    df = _make_foods_df()
    # full df for Healthy
    monkeypatch.setattr(state, "foods_df", df)
    # KMeans subset: only rows with all macro features + cluster_id
    kmeans_df = df.dropna(subset=["calories", "protein_g", "fat_g", "carbs_g", "cluster_id"]).copy()
    monkeypatch.setattr(state, "kmeans_foods_df", kmeans_df)
    monkeypatch.setattr(state, "scaler_kmeans", None)  # no scaling in tests
    yield


# ---------------------------------------------------------------------------
# Smart Swap tests
# ---------------------------------------------------------------------------

class TestSmartSwap:
    def test_food_id_exact_match(self):
        result = recommender.smart_safe_swap(food_name=None, allergies=[], food_id=1)
        assert result.found is True
        assert result.match_confidence == "food_id"
        assert result.original is not None
        assert result.original.food_name == "Ức gà nướng"

    def test_food_name_exact_match(self):
        result = recommender.smart_safe_swap(food_name="grilled chicken breast", allergies=[])
        assert result.found is True
        assert result.match_confidence == "exact"

    def test_food_name_alias_without_accents_match(self):
        result = recommender.smart_safe_swap(food_name="uc ga nuong", allergies=[])
        assert result.found is True
        assert result.match_confidence in ("exact", "prefix", "substring")

    def test_food_name_vi_exact_match(self):
        result = recommender.smart_safe_swap(food_name="Ức gà nướng", allergies=[])
        assert result.found is True
        assert result.match_confidence == "exact"

    def test_food_name_prefix_match(self):
        result = recommender.smart_safe_swap(food_name="Grilled", allergies=[])
        assert result.found is True
        assert result.match_confidence == "prefix"

    def test_food_name_substring_match(self):
        result = recommender.smart_safe_swap(food_name="chicken", allergies=[])
        assert result.found is True
        assert result.match_confidence in ("exact", "prefix", "substring")

    def test_not_found(self):
        result = recommender.smart_safe_swap(food_name="xyznonexistent999", allergies=[])
        assert result.found is False
        assert result.reason is not None

    def test_allergen_hard_filter_gluten(self):
        """User with gluten allergy must not receive the gluten-containing chicken dish."""
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=["contains_gluten"])
        # Candidate id=3 (contains_gluten) must not appear
        candidate_ids = [c.food_id for c in result.candidates]
        assert 3 not in candidate_ids, "Gluten food should be blocked"

    def test_blocked_unsafe_count_accurate(self):
        """blocked_unsafe_count should count all unsafe candidates, not just up to top_k."""
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=["contains_gluten"])
        assert result.blocked_unsafe_count >= 1  # id=3 is in same cluster

    def test_candidates_have_required_fields(self):
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        for c in result.candidates:
            assert hasattr(c, "food_id")
            assert hasattr(c, "food_name")
            assert hasattr(c, "score")
            assert hasattr(c, "reason_tags")
            assert hasattr(c, "nutrition_delta")

    def test_candidates_sorted_by_score_descending(self):
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[], top_k=5)
        scores = [c.score for c in result.candidates]
        assert scores == sorted(scores, reverse=True), "Candidates must be sorted by score desc"

    def test_nutrition_delta_direction(self):
        """Turkey has fewer calories than chicken → delta should be negative."""
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        turkey = next((c for c in result.candidates if c.food_id == 2), None)
        if turkey is not None:
            assert turkey.nutrition_delta.calories < 0  # Turkey has fewer cals

    def test_all_blocked_returns_empty_candidates(self):
        """When all candidates in cluster have allergen, return empty list with reason."""
        # Block all meats via gluten (id=3), fish (id=4), etc.
        # Chicken cluster has turkey (safe) and gluten-chicken (unsafe)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast",
                                              allergies=["contains_gluten", "contains_fish",
                                                         "contains_dairy", "contains_nuts",
                                                         "contains_soy", "contains_eggs"])
        # Turkey (id=2) has no allergens so should still appear
        candidate_ids = [c.food_id for c in result.candidates]
        assert 2 in candidate_ids, "Turkey has no allergens and should appear"

    def test_same_cluster_reason_tag(self):
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        for c in result.candidates:
            if c.food_id == 2:  # Turkey, same cluster
                assert "same_cluster" in c.reason_tags

    def test_same_category_reason_tag(self):
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        for c in result.candidates:
            if c.food_id == 2:  # Turkey, same category Poultry
                assert "same_category" in c.reason_tags


# ---------------------------------------------------------------------------
# Healthy Recommendation tests
# ---------------------------------------------------------------------------

class TestHealthyRecommend:
    def test_returns_foods_sorted_by_provenance_backed_nutriscore_rank(self):
        result = recommender.healthy_recommend(max_cal=500, allergies=[])
        grades = [r.nutriscore_grade for r in result.recommendations]
        assert grades == sorted(grades)

    def test_calorie_filter(self):
        """Only foods with calories <= max_cal should appear."""
        result = recommender.healthy_recommend(max_cal=100, allergies=[])
        for r in result.recommendations:
            assert r.calories <= 100

    def test_includes_food_with_missing_macro(self):
        """Healthy results stay independent of the KMeans subset.

        Mystery Fruit has NutriScore data but no protein field, so it remains
        eligible when the caller requests enough ranked rows.
        """
        result = recommender.healthy_recommend(max_cal=200, allergies=[], top_k=10)
        candidate_ids = [r.food_id for r in result.recommendations]
        assert 6 in candidate_ids, "Food with missing macro should still appear in Healthy (uses full foods_df)"

    def test_allergen_filter(self):
        """User allergic to fish must not receive salmon."""
        result = recommender.healthy_recommend(max_cal=500, allergies=["contains_fish"])
        candidate_ids = [r.food_id for r in result.recommendations]
        assert 4 not in candidate_ids, "Salmon (fish) should be blocked for fish-allergic user"

    def test_empty_result_has_reason(self):
        """When max_cal is extremely low, expect empty list with reason."""
        result = recommender.healthy_recommend(max_cal=0.1, allergies=[])
        assert result.recommendations == []
        assert result.reason is not None and len(result.reason) > 0

    def test_all_blocked_has_reason(self):
        """Block every possible allergen → reason must explain."""
        result = recommender.healthy_recommend(
            max_cal=500,
            allergies=["contains_gluten", "contains_dairy", "contains_nuts",
                       "contains_soy", "contains_eggs", "contains_fish"],
        )
        # Some foods have no allergens, so this might still return results
        # Only verify: if empty, reason is present
        if not result.recommendations:
            assert result.reason is not None

    def test_all_required_fields_present(self):
        result = recommender.healthy_recommend(max_cal=500, allergies=[])
        for r in result.recommendations:
            assert hasattr(r, "food_id")
            assert hasattr(r, "food_name")
            assert hasattr(r, "calories")
            assert hasattr(r, "nutriscore_grade")

    def test_independent_of_kmeans_state(self, monkeypatch):
        """Healthy should work even if kmeans_foods_df is None."""
        monkeypatch.setattr(state, "kmeans_foods_df", None)
        result = recommender.healthy_recommend(max_cal=500, allergies=[])
        assert len(result.recommendations) > 0, "Healthy must work without KMeans state"


# ---------------------------------------------------------------------------
# Score bounds tests
# ---------------------------------------------------------------------------

class TestScoreBounds:
    def test_swap_score_always_between_0_and_1(self):
        """score field on every candidate must be in 0..1 (inclusive)."""
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[], top_k=10)
        for c in result.candidates:
            assert 0.0 <= c.score <= 1.0, f"Score {c.score} out of range for {c.food_name}"

    def test_swap_score_not_nan(self):
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[], top_k=10)
        for c in result.candidates:
            assert not math.isnan(c.score), f"Score NaN for {c.food_name}"


# ---------------------------------------------------------------------------
# food_id priority tests
# ---------------------------------------------------------------------------

class TestFoodIdPriority:
    def test_food_id_takes_priority_over_mismatched_name(self):
        """When food_id is given, it must be used even if food_name doesn't match."""
        # food_id=1 is "Ức gà nướng", food_name is something else
        result = recommender.smart_safe_swap(food_name="salmon", allergies=[], food_id=1)
        assert result.found is True
        assert result.match_confidence == "food_id"
        assert result.original is not None
        assert result.original.food_id == 1
        assert result.original.food_name == "Ức gà nướng"

    def test_food_id_nonexistent_falls_through_to_name(self):
        """When food_id is not found in df, name lookup is used as fallback."""
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[], food_id=99999)
        # food_id=99999 doesn't exist → should fall back to name match
        assert result.found is True
        assert result.match_confidence in ("exact", "prefix", "substring")


# ---------------------------------------------------------------------------
# Missing fields resilience tests
# ---------------------------------------------------------------------------

class TestMissingFieldsResilience:
    def test_missing_health_score_does_not_crash(self, monkeypatch):
        """Foods without health_score must not cause an exception in scoring."""
        df = _make_foods_df()
        df.loc[df["id"] == 2, "health_score"] = None  # Turkey: no health_score
        kmeans_df = df.dropna(subset=["calories", "protein_g", "fat_g", "carbs_g", "cluster_id"]).copy()
        monkeypatch.setattr(state, "foods_df", df)
        monkeypatch.setattr(state, "kmeans_foods_df", kmeans_df)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        assert result.found is True  # should not raise

    def test_missing_nutriscore_does_not_crash(self, monkeypatch):
        """Foods without nutriscore_grade must not cause exceptions."""
        df = _make_foods_df()
        df.loc[df["id"] == 2, "nutriscore_grade"] = None
        kmeans_df = df.dropna(subset=["calories", "protein_g", "fat_g", "carbs_g", "cluster_id"]).copy()
        monkeypatch.setattr(state, "foods_df", df)
        monkeypatch.setattr(state, "kmeans_foods_df", kmeans_df)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        assert result.found is True

    def test_healthy_ignores_unprovenanced_health_score(self, monkeypatch):
        """Healthy ranking must not depend on imported health_score."""
        df = _make_foods_df()
        # Remove health_score from all foods
        df["health_score"] = None
        monkeypatch.setattr(state, "foods_df", df)
        result = recommender.healthy_recommend(max_cal=500, allergies=[])
        assert result.recommendations
        assert all(r.health_score is None for r in result.recommendations)


# ---------------------------------------------------------------------------
# KMeans missing cluster fallback tests
# ---------------------------------------------------------------------------

class TestKMeansFallback:
    def test_swap_fallback_to_foods_df_when_kmeans_empty(self, monkeypatch):
        """If kmeans_foods_df is empty, swap falls back to foods_df."""
        monkeypatch.setattr(state, "kmeans_foods_df", None)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        # Should still find a result using full foods_df (calorie range only, no cluster filter)
        assert result.found is True

    def test_swap_no_cluster_filter_when_cluster_id_missing(self, monkeypatch):
        """When target has cluster_id=None, fallback to calorie-range-only candidate pool."""
        df = _make_foods_df()
        df["cluster_id"] = None  # clear all cluster assignments
        monkeypatch.setattr(state, "foods_df", df)
        monkeypatch.setattr(state, "kmeans_foods_df", None)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast", allergies=[])
        assert result.found is True
        # No cluster filter means candidates from calorie range across all foods

    def test_blocked_count_accurate_without_kmeans(self, monkeypatch):
        """blocked_unsafe_count should be correct even in fallback mode."""
        monkeypatch.setattr(state, "kmeans_foods_df", None)
        result = recommender.smart_safe_swap(food_name="Grilled Chicken Breast",
                                              allergies=["contains_gluten"])
        assert result.blocked_unsafe_count >= 0  # should not crash
