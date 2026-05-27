import pytest

from app.services.nutrition_standards import adult_macro_gram_ranges


def test_vn_rni_2016_adult_macro_ranges_from_1800_kcal():
    ranges = adult_macro_gram_ranges(1800)

    assert ranges["protein"].minimum == pytest.approx(58.5)
    assert ranges["protein"].maximum == pytest.approx(90.0)
    assert ranges["carbs"].minimum == pytest.approx(247.5)
    assert ranges["carbs"].maximum == pytest.approx(292.5)
    assert ranges["fat"].minimum == pytest.approx(40.0)
    assert ranges["fat"].maximum == pytest.approx(50.0)
