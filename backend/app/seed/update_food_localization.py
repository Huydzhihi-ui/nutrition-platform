"""Update the foods table with Vietnamese names and search aliases.

Use this after applying Alembic migrations when the foods table already has
seeded English data. If the table is empty, it inserts the bilingual seed.

Usage:
  docker compose exec backend alembic upgrade head
  docker compose exec backend python -m app.seed.update_food_localization
"""
from __future__ import annotations

from typing import Any

import psycopg2
from loguru import logger
from psycopg2.extras import execute_values

from app.core.config import settings
from app.seed.seed_foods import CHUNK_SIZE, load_and_merge, row_to_food_dict


INSERT_COLUMNS = [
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

UPDATE_COLUMNS = [
    "food_name",
    "food_name_vi",
    "food_name_en",
    "search_aliases",
    "food_type",
    "food_category",
]


def _sync_dsn() -> str:
    return (
        settings.DATABASE_URL
        .replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg2://", "postgresql://")
    )


def _row_values(row: dict[str, Any], columns: list[str]) -> tuple[Any, ...]:
    return tuple(row.get(col) for col in columns)


def _chunks(values: list[tuple[Any, ...]], size: int):
    for start in range(0, len(values), size):
        yield values[start:start + size]


def update_food_localization() -> dict[str, int | str]:
    merged = load_and_merge()
    rows = [row_to_food_dict(row) for _, row in merged.iterrows()]

    with psycopg2.connect(_sync_dsn()) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM foods")
            existing = int(cur.fetchone()[0])

            if existing == 0:
                logger.info("foods table is empty; inserting bilingual seed")
                values = [_row_values(row, INSERT_COLUMNS) for row in rows]
                inserted = 0
                for chunk in _chunks(values, CHUNK_SIZE):
                    execute_values(
                        cur,
                        f"""
                        INSERT INTO foods ({", ".join(INSERT_COLUMNS)})
                        VALUES %s
                        ON CONFLICT (food_id_hash) DO NOTHING
                        """,
                        chunk,
                    )
                    inserted += cur.rowcount or 0
                conn.commit()
                logger.success(f"Inserted {inserted} bilingual foods")
                return {"mode": "insert", "inserted": inserted, "updated": 0, "existing_before": existing}

            update_values = [
                tuple(row.get(col) for col in UPDATE_COLUMNS) + (row["food_id_hash"],)
                for row in rows
            ]
            set_clause = ", ".join(f"{col} = data.{col}" for col in UPDATE_COLUMNS)
            columns = ", ".join(UPDATE_COLUMNS + ["food_id_hash"])
            updated = 0
            for chunk in _chunks(update_values, CHUNK_SIZE):
                execute_values(
                    cur,
                    f"""
                    UPDATE foods AS f
                    SET {set_clause}, updated_at = now()
                    FROM (VALUES %s) AS data ({columns})
                    WHERE f.food_id_hash = data.food_id_hash
                    """,
                    chunk,
                )
                updated += cur.rowcount or 0
            conn.commit()

    with psycopg2.connect(_sync_dsn()) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM foods WHERE food_name_en IS NOT NULL AND search_aliases IS NOT NULL")
            localized = int(cur.fetchone()[0])

    logger.success(f"Localized fields present for {localized}/{existing} foods")
    return {
        "mode": "update",
        "inserted": 0,
        "updated_batches_rowcount": updated,
        "localized": localized,
        "existing_before": existing,
    }


if __name__ == "__main__":
    print(update_food_localization())
