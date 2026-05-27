"""Export merged Vietnamese-normalized foods to data/normalized_foods_vi.csv.

This is a local data-prep utility. The generated CSV is intentionally ignored
by Git because project datasets are large, but it gives demos and manual QA a
single clean file to inspect before seeding Postgres.

Usage:
  PYTHONPATH=backend python -m app.seed.export_normalized_foods
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.seed.seed_foods import DATA_DIR, load_and_merge, row_to_food_dict


EXPORT_COLUMNS = [
    "food_id_hash",
    "food_name",
    "food_name_vi",
    "food_name_en",
    "search_aliases",
    "food_type",
    "food_category",
    "brand",
    "ingredients",
    "serving_size",
    "serving_unit",
    "calories",
    "protein_g",
    "fat_g",
    "carbs_g",
    "fiber_g",
    "sugar_g",
    "saturated_fat_g",
    "sodium_mg",
    "cholesterol_mg",
    "calcium_mg",
    "iron_mg",
    "vitamin_c_mg",
    "nutriscore_grade",
    "nova_group",
    "ecoscore_grade",
    "health_score",
    "contains_gluten",
    "contains_dairy",
    "contains_nuts",
    "contains_soy",
    "contains_eggs",
    "contains_fish",
    "allergens_raw",
    "source",
]


def export_normalized_foods(output_path: Path | None = None) -> Path:
    merged = load_and_merge()
    rows = [row_to_food_dict(row) for _, row in merged.iterrows()]
    out = pd.DataFrame(rows)
    out = out[[c for c in EXPORT_COLUMNS if c in out.columns]]

    path = output_path or DATA_DIR / "normalized_foods_vi.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return path


if __name__ == "__main__":
    print(export_normalized_foods())
