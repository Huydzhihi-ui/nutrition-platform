"""Add Vietnamese display columns to the source food CSVs.

USDA is the best translation source when `comprehensive_foods_usda.csv`
already contains `food_name_vi`. OpenFoodFacts product CSVs do not share that
coverage, so they use the deterministic project localizer for display names.
The seed pipeline still keeps original English/raw fields for search and merge
keys.

Usage:
  PYTHONPATH=backend python -m app.seed.translate_food_csvs
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

import pandas as pd

from app.seed.food_localization import (
    localize_food_name,
    normalize_food_category,
    normalize_food_type,
)


DATA_DIR = Path("/app/data") if Path("/app/data").exists() else Path(__file__).resolve().parents[3] / "data"


USDA_FILE = "comprehensive_foods_usda.csv"
HEALTHY_FILE = "healthy_foods_database.csv"
OFF_NAME_FILES = (
    "foods_allergens.csv",
    "foods_dietary_restrictions.csv",
    "foods_health_scores_allergens.csv",
)


def _clean_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _localized_name(
    name: Any,
    category: Any = None,
    food_type: Any = None,
    *,
    preferred: Any = None,
) -> str | None:
    explicit = _clean_text(preferred)
    raw_name = _clean_text(name)
    if explicit:
        return _polish_vietnamese_name(raw_name, explicit)
    if not raw_name:
        return None
    return _polish_vietnamese_name(raw_name, localize_food_name(raw_name, category, food_type))


def _polish_vietnamese_name(source_name: str | None, translated_name: str) -> str:
    """Repair recurring Vietnamese artifacts from translated USDA names."""
    text = translated_name.strip()
    source = (source_name or "").strip()

    # USDA "broilers or fryers" describes chickens raised for meat. It does
    # not mean the ingredient is already fried.
    if re.match(r"^Chicken, broiler(?:s)? or fryer(?:s)?\b", source, flags=re.IGNORECASE):
        chicken_prefixes = (
            "Gà, gà thịt hoặc gà rán, ",
            "Gà, gà thịt hoặc gà rán ",
            "Gà, gà công nghiệp hoặc gà rán, ",
            "Gà, loại gà công nghiệp hoặc gà rán, ",
            "Thịt gà (gà công nghiệp hoặc gà rán), ",
            "Thịt gà, gà công nghiệp hoặc gà rán, ",
        )
        for prefix in chicken_prefixes:
            if text.startswith(prefix):
                text = f"Thịt gà, {text[len(prefix):].lstrip(' ,')}"
                break
        text = text.replace(" (gà công nghiệp hoặc gà rán)", "")

    text = re.sub(r"\bgà thịt\b", "thịt gà", text, flags=re.IGNORECASE)

    # One translated raw fruit landed as "original"; only correct that when
    # the English source actually says raw rather than ORIGINAL product flavor.
    if re.search(r"\braw\b", source, flags=re.IGNORECASE):
        text = text.replace("bản gốc", "sống")

    return re.sub(r"\s+", " ", text).strip()


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False)


def _usda_translations(usda: pd.DataFrame) -> dict[str, str]:
    if "food_name_vi" not in usda.columns:
        return {}

    translated = usda[["food_name", "food_name_vi"]].copy()
    translated["food_name"] = translated["food_name"].map(_clean_text)
    translated["food_name_vi"] = translated["food_name_vi"].map(_clean_text)
    translated = translated.dropna().drop_duplicates("food_name", keep="first")
    return dict(zip(translated["food_name"], translated["food_name_vi"]))


def _restore_usda_baseline(usda: pd.DataFrame, baseline_path: Path) -> pd.DataFrame:
    baseline = pd.read_csv(baseline_path, low_memory=False)
    required = {"fdc_id", "food_name"}
    if not required.issubset(usda.columns) or not required.issubset(baseline.columns):
        raise ValueError("USDA translated and baseline CSVs must contain fdc_id and food_name")

    translated = usda[["fdc_id", "food_name_vi"]].copy() if "food_name_vi" in usda.columns else None
    if translated is None:
        return baseline

    translated = translated.drop_duplicates("fdc_id", keep="first")
    repaired = baseline.merge(translated, on="fdc_id", how="left", validate="one_to_one")
    if len(repaired) != len(baseline):
        raise ValueError("USDA baseline merge changed row count")
    return repaired


def _translate_usda(data_dir: Path, baseline_path: Path | None = None) -> tuple[pd.DataFrame, dict[str, int]]:
    path = data_dir / USDA_FILE
    usda = pd.read_csv(path, low_memory=False)
    if baseline_path is not None:
        usda = _restore_usda_baseline(usda, baseline_path)
    if "food_name_vi" not in usda.columns:
        usda.insert(2, "food_name_vi", pd.Series(dtype="object"))

    usda["food_name_vi"] = [
        _localized_name(name, category, food_type, preferred=translated)
        for name, translated, category, food_type in zip(
            usda["food_name"],
            usda["food_name_vi"],
            usda.get("food_category", pd.Series(index=usda.index, dtype="object")),
            usda.get("food_type", pd.Series(index=usda.index, dtype="object")),
        )
    ]
    usda["food_category_vi"] = [
        normalize_food_category(category, food_type)
        for category, food_type in zip(
            usda.get("food_category", pd.Series(index=usda.index, dtype="object")),
            usda.get("food_type", pd.Series(index=usda.index, dtype="object")),
        )
    ]
    usda["food_type_vi"] = [
        normalize_food_type(food_type)
        for food_type in usda.get("food_type", pd.Series(index=usda.index, dtype="object"))
    ]
    _write_csv(usda, path)
    return usda, {
        "rows": len(usda),
        "translated_names": int(usda["food_name_vi"].notna().sum()),
    }


def _translate_healthy(data_dir: Path, usda_name_vi: dict[str, str]) -> dict[str, int]:
    path = data_dir / HEALTHY_FILE
    healthy = pd.read_csv(path, low_memory=False)
    healthy.insert(
        healthy.columns.get_loc("food_name") + 1,
        "food_name_vi",
        [
            _localized_name(
                name,
                food_type=food_type,
                preferred=usda_name_vi.get(_clean_text(name) or ""),
            )
            for name, food_type in zip(healthy["food_name"], healthy["food_type"])
        ],
        allow_duplicates=True,
    )
    healthy = healthy.loc[:, ~healthy.columns.duplicated()]
    healthy["food_type_vi"] = [normalize_food_type(food_type) for food_type in healthy["food_type"]]
    _write_csv(healthy, path)
    return {
        "rows": len(healthy),
        "translated_names": int(healthy["food_name_vi"].notna().sum()),
    }


def _off_category_series(df: pd.DataFrame) -> pd.Series:
    return df.get("categories", pd.Series(index=df.index, dtype="object"))


def _off_type_series(df: pd.DataFrame) -> pd.Series:
    return df.get("food_type", pd.Series("Branded/Packaged", index=df.index, dtype="object"))


def _translate_off_file(path: Path) -> dict[str, int]:
    df = pd.read_csv(path, low_memory=False)
    product_idx = df.columns.get_loc("product_name") + 1
    category_series = _off_category_series(df)
    food_type_series = _off_type_series(df)

    product_name_vi = [
        _localized_name(name, category, food_type)
        for name, category, food_type in zip(df["product_name"], category_series, food_type_series)
    ]
    df.insert(product_idx, "product_name_vi", product_name_vi, allow_duplicates=True)
    df = df.loc[:, ~df.columns.duplicated()]

    if "categories" in df.columns:
        category_idx = df.columns.get_loc("categories") + 1
        df.insert(
            category_idx,
            "categories_vi",
            [
                normalize_food_category(category, food_type)
                for category, food_type in zip(category_series, food_type_series)
            ],
            allow_duplicates=True,
        )
        df = df.loc[:, ~df.columns.duplicated()]

    if "food_type" in df.columns:
        df["food_type_vi"] = [normalize_food_type(food_type) for food_type in df["food_type"]]

    _write_csv(df, path)
    return {
        "rows": len(df),
        "translated_names": int(df["product_name_vi"].notna().sum()),
    }


def translate_food_csvs(
    data_dir: Path = DATA_DIR,
    *,
    usda_baseline: Path | None = None,
) -> dict[str, dict[str, int]]:
    usda, usda_stats = _translate_usda(data_dir, usda_baseline)
    stats = {USDA_FILE: usda_stats}
    usda_name_vi = _usda_translations(usda)

    stats[HEALTHY_FILE] = _translate_healthy(data_dir, usda_name_vi)
    for filename in OFF_NAME_FILES:
        stats[filename] = _translate_off_file(data_dir / filename)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Add Vietnamese columns to the food CSV sources.")
    parser.add_argument(
        "--usda-baseline",
        type=Path,
        help="Clean original comprehensive_foods_usda.csv used to restore raw/nutrient columns.",
    )
    args = parser.parse_args()

    for filename, stats in translate_food_csvs(usda_baseline=args.usda_baseline).items():
        print(f"{filename}: {stats}")
