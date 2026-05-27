"""Seed foods table from 5 CSV files.

Reproduces the merge logic from test2.py:
  1. Generate Food_ID hash (md5[:8] of lowercased+stripped food_name) for all 5 dfs
  2. Pick comprehensive_foods_usda as the macro/USDA source
  3. Augment with health_scores_allergens (energy_kcal, nutriscore, ...)
  4. Merge allergen booleans from foods_allergens
  5. Merge nova_group from foods_dietary_restrictions
  6. Merge health_score from healthy_foods_database
  7. Bulk-insert into Postgres `foods` (idempotent — skip if already populated)

Usage:
  docker compose exec backend python -m app.seed.seed_foods
"""
from __future__ import annotations

import asyncio
import hashlib
import math
from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

from app.core.database import AsyncSessionLocal
from app.models.food import Food
from app.seed.food_localization import (
    build_search_aliases,
    localize_food_name,
    normalize_food_category,
    normalize_food_type,
)

DATA_DIR = Path("/app/data") if Path("/app/data").exists() else Path(__file__).resolve().parents[3] / "data"

CSV_FILES = {
    "usda":      "comprehensive_foods_usda.csv",
    "health":    "foods_health_scores_allergens.csv",
    "allergen":  "foods_allergens.csv",
    "diet":      "foods_dietary_restrictions.csv",
    "healthy":   "healthy_foods_database.csv",
}

CHUNK_SIZE = 200  # batch insert size


def _hash_food_id(name: Any) -> str:
    if pd.isna(name) or name is None:
        return "FOOD_UNKNOWN"
    clean = str(name).strip().lower()
    h = hashlib.md5(clean.encode("utf-8")).hexdigest()[:8].upper()
    return f"FOOD_{h}"


def _safe_float(v) -> float | None:
    """Convert pandas NaN to None, otherwise float."""
    if v is None or pd.isna(v):
        return None
    try:
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _safe_int(v) -> int | None:
    f = _safe_float(v)
    return int(f) if f is not None else None


def _safe_str(v) -> str | None:
    if v is None or pd.isna(v):
        return None
    s = str(v).strip()
    return s or None


def _safe_bool(v) -> bool:
    if v is None or pd.isna(v):
        return False
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    return s in ("true", "1", "yes", "y")

def _norm_nutriscore(v) -> str | None:
    """OpenFoodFacts uses 'NOT-APPLICABLE' / 'UNKNOWN' for non-food items.
    Keep only valid A-E grades; everything else becomes None.
    Also matches the column constraint VARCHAR(10).
    """
    s = _safe_str(v)
    if s is None:
        return None
    s = s.upper().strip()
    return s if s in ("A", "B", "C", "D", "E") else None



def load_and_merge() -> pd.DataFrame:
    """Read all 5 CSVs, hash to Food_ID, build a UNION DataFrame.

    USDA and OpenFoodFacts contain DIFFERENT products, so naive merge on hash
    leaves OFF data orphaned. We:
      1. Keep USDA rows as-is (40K rows, full macros, no nutriscore)
      2. Normalize OFF rows to USDA column names (5.5K rows, has nutriscore A-E)
      3. UNION them with source tag
      4. Layer in allergen + nova_group + health_score via merge on Food_ID
    """
    logger.info(f"📂 Reading CSVs from {DATA_DIR}")
    dfs = {}
    for key, fname in CSV_FILES.items():
        path = DATA_DIR / fname
        if not path.exists():
            raise FileNotFoundError(f"Missing CSV: {path}")
        df = pd.read_csv(path)
        logger.info(f"  {key:10s} {len(df):>6d} rows  ({fname})")
        dfs[key] = df

    # Hash Food_ID on all 5 sources (test2.py logic preserved)
    dfs["usda"]["Food_ID"] = dfs["usda"]["food_name"].apply(_hash_food_id)
    dfs["healthy"]["Food_ID"] = dfs["healthy"]["food_name"].apply(_hash_food_id)
    dfs["health"]["Food_ID"] = dfs["health"]["product_name"].apply(_hash_food_id)
    dfs["allergen"]["Food_ID"] = dfs["allergen"]["product_name"].apply(_hash_food_id)
    dfs["diet"]["Food_ID"] = dfs["diet"]["product_name"].apply(_hash_food_id)

    # ----- USDA part (no nutriscore, but has rich macros + categories) -----
    usda = dfs["usda"].copy()
    usda["source"] = "USDA"
    # Rename brand_name -> brand (more standard)
    usda["brand"] = usda.get("brand_name")

    # ----- OFF part (has nutriscore + grades, normalize to USDA column names) -----
    off = pd.DataFrame()
    off["Food_ID"] = dfs["health"]["Food_ID"]
    off["food_name"] = dfs["health"]["product_name"]
    off["food_name_vi"] = dfs["health"].get("product_name_vi")
    off["food_category"] = dfs["health"].get("categories")
    off["food_type"] = dfs["health"].get("food_type")
    off["brand"] = dfs["health"].get("brands")
    off["ingredients"] = dfs["health"].get("ingredients")
    # Macros: OFF uses "_100g" suffix - same scale as USDA per-100g
    off["calories"] = dfs["health"].get("energy_kcal")
    off["protein_g"] = dfs["health"].get("proteins_100g")
    off["fat_g"] = dfs["health"].get("fat_100g")
    off["carbs_g"] = dfs["health"].get("carbs_100g")
    off["fiber_g"] = dfs["health"].get("fiber_100g")
    off["sugar_g"] = dfs["health"].get("sugars_100g")
    off["saturated_fat_g"] = dfs["health"].get("saturated_fat_100g")
    # OFF sodium is in g/100g - convert to mg/100g
    sodium_g = dfs["health"].get("sodium_100g")
    off["sodium_mg"] = sodium_g * 1000 if sodium_g is not None else None
    off["nutriscore_grade"] = dfs["health"].get("nutriscore_grade")
    off["ecoscore_grade"] = dfs["health"].get("ecoscore_grade")
    off["source"] = "OFF"

    # ----- UNION USDA + OFF -----
    master = pd.concat([usda, off], ignore_index=True, sort=False)
    logger.info(f"📦 USDA {len(usda)} + OFF {len(off)} = {len(master)} raw rows")

    # ----- Layer in allergens (matches by Food_ID) -----
    allergen_cols = ["Food_ID", "contains_gluten", "contains_dairy", "contains_nuts",
                     "contains_soy", "contains_eggs", "contains_fish", "allergens"]
    avail = [c for c in allergen_cols if c in dfs["allergen"].columns]
    master = master.merge(dfs["allergen"][avail].drop_duplicates("Food_ID"),
                          on="Food_ID", how="left", suffixes=("", "_alg"))

    # ----- nova_group from diet CSV -----
    if "nova_group" in dfs["diet"].columns:
        master = master.merge(
            dfs["diet"][["Food_ID", "nova_group"]].drop_duplicates("Food_ID"),
            on="Food_ID", how="left",
        )

    # ----- health_score from healthy DB (USDA rows match this!) -----
    if "health_score" in dfs["healthy"].columns:
        master = master.merge(
            dfs["healthy"][["Food_ID", "health_score"]].drop_duplicates("Food_ID"),
            on="Food_ID", how="left", suffixes=("_orig", ""),
        )
        # If both exist, prefer the matched one (drop _orig)
        if "health_score_orig" in master.columns:
            master.drop(columns=["health_score_orig"], inplace=True)

    # De-dup by Food_ID (keep first - USDA priority since concat order)
    before = len(master)
    master = master.drop_duplicates("Food_ID", keep="first").reset_index(drop=True)
    logger.info(f"📦 After dedup: {before} → {len(master)} unique foods")

    n_with_grade = master["nutriscore_grade"].apply(
        lambda x: x in ("A","B","C","D","E") if isinstance(x,str) else False
    ).sum()
    logger.info(f"  Rows with valid A-E nutriscore: {n_with_grade}")
    return master


def row_to_food_dict(row) -> dict[str, Any]:
    """Map merged DataFrame row -> Food model fields."""
    original_name = _safe_str(row.get("food_name")) or "Unknown"
    food_type_vi = normalize_food_type(row.get("food_type"))
    food_category_vi = normalize_food_category(row.get("food_category"), row.get("food_type"))
    food_name_vi = (
        _safe_str(row.get("food_name_vi"))
        or localize_food_name(original_name, row.get("food_category"), row.get("food_type"))
    )
    return {
        "food_id_hash": row["Food_ID"],
        # Display/search name is Vietnamese. English is preserved for fallback.
        "food_name": food_name_vi,
        "food_name_vi": food_name_vi,
        "food_name_en": original_name,
        "search_aliases": build_search_aliases(food_name_vi, original_name, food_category_vi, food_type_vi),
        "food_type": food_type_vi,
        "food_category": food_category_vi,
        "brand": _safe_str(row.get("brand_name") or row.get("brands")),
        "ingredients": _safe_str(row.get("ingredients")),
        "serving_size": _safe_float(row.get("serving_size")),
        "serving_unit": _safe_str(row.get("serving_unit")),
        # Macros (per 100g) - USDA columns are already per 100g
        "calories": _safe_float(row.get("calories")),
        "protein_g": _safe_float(row.get("protein_g")),
        "fat_g": _safe_float(row.get("fat_g")),
        "carbs_g": _safe_float(row.get("carbs_g")),
        "fiber_g": _safe_float(row.get("fiber_g")),
        "sugar_g": _safe_float(row.get("sugar_g")),
        "saturated_fat_g": _safe_float(row.get("saturated_fat_g")),
        "sodium_mg": _safe_float(row.get("sodium_mg")),
        "cholesterol_mg": _safe_float(row.get("cholesterol_mg")),
        "calcium_mg": _safe_float(row.get("calcium_mg")),
        "iron_mg": _safe_float(row.get("iron_mg")),
        "vitamin_c_mg": _safe_float(row.get("vitamin_c_mg")),
        # OFF
        "nutriscore_grade": _norm_nutriscore(row.get("nutriscore_grade")),
        "nova_group": _safe_int(row.get("nova_group")),
        "ecoscore_grade": _safe_str(row.get("ecoscore_grade")),
        "health_score": _safe_int(row.get("health_score")),
        "contains_gluten": _safe_bool(row.get("contains_gluten")),
        "contains_dairy": _safe_bool(row.get("contains_dairy")),
        "contains_nuts": _safe_bool(row.get("contains_nuts")),
        "contains_soy": _safe_bool(row.get("contains_soy")),
        "contains_eggs": _safe_bool(row.get("contains_eggs")),
        "contains_fish": _safe_bool(row.get("contains_fish")),
        "allergens_raw": _safe_str(row.get("allergens")),
        "source": "USDA+OFF",
    }


async def run_seed(skip_if_populated: bool = True) -> dict[str, Any]:
    df = load_and_merge()

    async with AsyncSessionLocal() as session:
        existing = (await session.execute(select(func.count(Food.id)))).scalar_one()
        if existing > 0 and skip_if_populated:
            logger.warning(f"⚠️ Foods table already has {existing} rows. Skip seed.")
            return {"inserted": 0, "skipped_existing": existing}

        total = len(df)
        inserted = 0
        failed_rows: list[int] = []
        for chunk_start in range(0, total, CHUNK_SIZE):
            chunk = df.iloc[chunk_start:chunk_start + CHUNK_SIZE]
            rows = [row_to_food_dict(r) for _, r in chunk.iterrows()]

            try:
                stmt = insert(Food).values(rows).on_conflict_do_nothing(index_elements=["food_id_hash"])
                result = await session.execute(stmt)
                await session.commit()
                inserted += result.rowcount or 0
            except Exception as bulk_err:
                # Fallback: insert one by one to identify bad rows
                logger.warning(f"  Chunk {chunk_start}-{chunk_start+len(chunk)} bulk failed: {bulk_err}. Falling back to per-row.")
                await session.rollback()
                for i, r in enumerate(rows):
                    try:
                        stmt = insert(Food).values([r]).on_conflict_do_nothing(index_elements=["food_id_hash"])
                        result = await session.execute(stmt)
                        await session.commit()
                        inserted += result.rowcount or 0
                    except Exception as row_err:
                        await session.rollback()
                        failed_rows.append(chunk_start + i)
                        if len(failed_rows) <= 3:
                            logger.error(f"    Row {chunk_start+i} failed: {row_err}")

            if chunk_start % (CHUNK_SIZE * 10) == 0:
                logger.info(f"  Progress: {chunk_start + len(chunk)}/{total} (inserted={inserted}, failed={len(failed_rows)})")

        if failed_rows:
            logger.warning(f"⚠️ {len(failed_rows)} rows failed to insert (skipped).")

        logger.success(f"✅ Inserted {inserted} foods (table size: {existing + inserted})")
        return {"inserted": inserted, "total_attempted": total, "previous_existing": existing}


if __name__ == "__main__":
    result = asyncio.run(run_seed())
    print(result)
