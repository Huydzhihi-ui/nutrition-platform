"""Integration tests for meal logging - exercises full stack.

Requires backend + Postgres + ml-worker all running. Each test is a vertical
slice: post one meal, verify behavior of the response. We don't mock the DB
or the HTTP layer because the value of these tests is precisely that they
go end-to-end.
"""
import httpx
import pytest


pytestmark = pytest.mark.integration


# Known food IDs (verified during Layer 2C smoke test)
CHICKEN_FOOD_ID = 8810       # USDA chicken, no allergens
GLUTEN_FOOD_ID = 27003       # BAGELS, contains_gluten=true


async def _post_meal(http_client: httpx.AsyncClient, headers: dict, **overrides):
    """Helper: log a meal with sensible defaults + overrides."""
    body = {
        "food_id": CHICKEN_FOOD_ID,
        "food_name": "Test meal",
        "meal_type": "snack",
        "serving_grams": 100,
        "calories": 100,
        "protein_g": 20,
        "fat_g": 2,
        "net_carbs_g": 0,
    }
    body.update(overrides)
    r = await http_client.post("/api/v1/meals", json=body, headers=headers)
    r.raise_for_status()
    return r.json()


async def test_log_meal_returns_snapshot_fields(http_client, auth_headers):
    """The meal_log row mirrors the request payload + auto-generated fields."""
    log = await _post_meal(http_client, auth_headers,
                           food_name="Chicken test", calories=200, protein_g=30)

    assert log["food_name_snapshot"] == "Chicken test"
    assert log["calories"] == 200
    assert log["protein_g"] == 30
    assert log["meal_type"] == "snack"
    assert log["log_date"]  # auto-set to today
    assert log["logged_at"]  # auto-set to now


async def test_log_meal_with_safe_food_has_no_allergy_alert(http_client, auth_headers):
    """Chicken (no allergens) + user allergic to gluten → no alert."""
    log = await _post_meal(http_client, auth_headers, food_id=CHICKEN_FOOD_ID,
                           food_name="Chicken safe")
    assert log["allergy_alert"] is None


async def test_log_meal_with_gluten_food_triggers_allergy_alert(
    http_client, auth_headers,
):
    """Bread (contains_gluten) + user allergic to gluten → alert filled."""
    log = await _post_meal(http_client, auth_headers, food_id=GLUTEN_FOOD_ID,
                           food_name="Bagel test")
    assert log["allergy_alert"] == "DỊ ỨNG: GLUTEN"


async def test_log_meal_fills_ai_nutriscore_when_food_id_given(
    http_client, auth_headers,
):
    """ml-worker is healthy → ai_nutriscore is filled (A/B/C/D/E)."""
    log = await _post_meal(http_client, auth_headers, food_id=CHICKEN_FOOD_ID)
    assert log["ai_nutriscore"] in ("A", "B", "C", "D", "E"), log["ai_nutriscore"]


async def test_log_meal_quick_add_no_food_id_skips_nutriscore(
    http_client, auth_headers,
):
    """Quick Add (no food_id) → no AI prediction, just persists snapshot."""
    log = await _post_meal(
        http_client, auth_headers,
        food_id=None, custom_food_id=None,
        food_name="⚡ Quick Add", calories=50,
    )
    assert log["ai_nutriscore"] is None
    assert log["food_id"] is None


async def test_log_meal_appears_in_dashboard_consumed_total(
    http_client, auth_headers,
):
    """A logged meal contributes to dashboard.consumed_cal."""
    before = await http_client.get("/api/v1/meals/dashboard", headers=auth_headers)
    before_total = before.json()["consumed_cal"]

    await _post_meal(http_client, auth_headers, calories=77, food_name="Dashboard test")

    after = await http_client.get("/api/v1/meals/dashboard", headers=auth_headers)
    after_total = after.json()["consumed_cal"]

    assert after_total - before_total == pytest.approx(77, abs=0.5)
