import pandas as pd

from app.seed.seed_foods import row_to_food_dict
from app.seed.translate_food_csvs import _polish_vietnamese_name


def test_row_to_food_dict_prefers_explicit_vietnamese_name():
    row = pd.Series({
        "Food_ID": "FOOD_ABC12345",
        "food_name": "Bananas, raw",
        "food_name_vi": "Chuối tươi",
        "food_type": "Fruits",
        "food_category": "Fruits and Fruit Juices",
    })

    food = row_to_food_dict(row)

    assert food["food_name"] == "Chuối tươi"
    assert food["food_name_vi"] == "Chuối tươi"
    assert food["food_name_en"] == "Bananas, raw"
    assert "Bananas, raw" in food["search_aliases"]


def test_row_to_food_dict_falls_back_when_vietnamese_name_missing():
    row = pd.Series({
        "Food_ID": "FOOD_ABC12345",
        "food_name": "Bananas, raw",
        "food_name_vi": None,
        "food_type": "Fruits",
        "food_category": "Fruits and Fruit Juices",
    })

    food = row_to_food_dict(row)

    assert food["food_name"] == "Bananas, sống"


def test_polish_vietnamese_name_removes_broiler_fryer_artifact():
    polished = _polish_vietnamese_name(
        "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
        "Gà, gà thịt hoặc gà rán, phần ức, chỉ lấy thịt, đã nấu chín, nướng",
    )

    assert polished == "Thịt gà, phần ức, chỉ lấy thịt, đã nấu chín, nướng"


def test_polish_vietnamese_name_reorders_chicken_meat_wording():
    assert _polish_vietnamese_name(
        "BBQ RECIPE WHITE MEAT CHICKEN",
        "Công thức nướng BBQ gà thịt trắng",
    ) == "Công thức nướng BBQ thịt gà trắng"


def test_polish_vietnamese_name_keeps_original_product_label():
    assert _polish_vietnamese_name(
        "ANIMAL CRACKERS, ORIGINAL",
        "Bánh quy hình động vật, phiên bản gốc",
    ) == "Bánh quy hình động vật, phiên bản gốc"
