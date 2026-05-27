"""Smart Swap + Healthy Recommendation.

Smart Swap uses state.kmeans_foods_df (KMeans cluster subset) with a
multi-factor scoring formula based on food-database fields with available
provenance: macro similarity + food category + source NutriScore grade.

Healthy Recommendation uses state.foods_df (full snapshot) so it is never
affected by KMeans training failures.

Allergen hard-filter runs before scoring — unsafe candidates are excluded
entirely, never just penalized.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger

from app.core.allergens import check_allergen_conflict
from app.core.state import state
from app.schemas.common import (
    FoodCandidateOut,
    HealthyFoodOut,
    HealthyOut,
    NutritionDelta,
    SwapOriginalOut,
    SwapOut,
)

# Source NutriScore grade from the food snapshot -> ranking bonus.
_NUTRISCORE_SCORE = {"A": 1.0, "B": 0.75, "C": 0.5, "D": 0.25, "E": 0.0}

# Scoring weights (must sum to 1.0)
_W_MACRO = 0.65
_W_CATEGORY = 0.25
_W_NUTRI = 0.10


def _is_safe(row: pd.Series, allergies: list[str]) -> bool:
    return check_allergen_conflict(row, allergies) is None


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if math.isnan(f) else f
    except (TypeError, ValueError):
        return default


def _macro_similarity(candidate: pd.Series, target: pd.Series, scaler: Any) -> float:
    """Cosine-like similarity in scaled macro space. Returns 0..1."""
    cols = ["calories", "protein_g", "fat_g", "carbs_g"]
    try:
        c_vec = np.array([[_safe_float(candidate.get(c)) for c in cols]], dtype=float)
        t_vec = np.array([[_safe_float(target.get(c)) for c in cols]], dtype=float)
        if scaler is not None:
            c_scaled = scaler.transform(c_vec)[0]
            t_scaled = scaler.transform(t_vec)[0]
        else:
            c_scaled = c_vec[0]
            t_scaled = t_vec[0]
        distance = float(np.linalg.norm(c_scaled - t_scaled))
        return 1.0 / (1.0 + distance)
    except Exception:
        return 0.0


def _category_bonus(candidate: pd.Series, target: pd.Series) -> float:
    tc = target.get("food_category") or ""
    tt = target.get("food_type") or ""
    cc = candidate.get("food_category") or ""
    ct = candidate.get("food_type") or ""
    if tc and tc == cc:
        return 1.0
    if tt and tt == ct:
        return 0.5
    return 0.0


def _nutriscore_bonus(row: pd.Series) -> float:
    grade = row.get("nutriscore_grade")
    # pandas stores None/NaN as float nan in string columns; NaN is truthy so `or ""` won't catch it
    if grade is None or (isinstance(grade, float) and math.isnan(grade)):
        return 0.25
    return _NUTRISCORE_SCORE.get(str(grade).upper(), 0.25)


def _score_candidate(candidate: pd.Series, target: pd.Series, scaler: Any) -> tuple[float, list[str]]:
    """Return (composite_score, reason_tags)."""
    macro_sim = _macro_similarity(candidate, target, scaler)
    cat_bonus = _category_bonus(candidate, target)
    nutri_bonus = _nutriscore_bonus(candidate)

    score = (
        _W_MACRO * macro_sim
        + _W_CATEGORY * cat_bonus
        + _W_NUTRI * nutri_bonus
    )

    tags: list[str] = []
    if macro_sim >= 0.7:
        tags.append("similar_calories")
    t_cal = _safe_float(target.get("calories"))
    c_cal = _safe_float(candidate.get("calories"))
    if t_cal > 0 and abs(c_cal - t_cal) / t_cal <= 0.1:
        tags.append("similar_calories")
    tags = list(dict.fromkeys(tags))  # deduplicate preserving order
    if cat_bonus == 1.0:
        tags.append("same_category")
    elif cat_bonus == 0.5:
        tags.append("same_food_type")
    t_cl = target.get("cluster_id")
    c_cl = candidate.get("cluster_id")
    if t_cl is not None and c_cl is not None and t_cl == c_cl:
        tags.append("same_cluster")
    return round(score, 4), tags


def _nutrition_delta(candidate: pd.Series, target: pd.Series) -> NutritionDelta:
    def d(col: str) -> float:
        return round(_safe_float(candidate.get(col)) - _safe_float(target.get(col)), 1)
    return NutritionDelta(
        calories=d("calories"),
        protein_g=d("protein_g"),
        fat_g=d("fat_g"),
        carbs_g=d("carbs_g"),
    )


def _find_target(
    df: pd.DataFrame,
    food_name: str | None,
    food_id: int | None,
) -> tuple[pd.Series | None, str]:
    """Locate target row. Returns (row | None, match_confidence)."""
    if food_id is not None:
        matches = df[df["id"] == food_id]
        if not matches.empty:
            return matches.iloc[0], "food_id"

    if not food_name:
        return None, "none"

    food_name_vi = df.get("food_name_vi", pd.Series(dtype=str)).fillna("")
    food_name_en = df.get("food_name_en", pd.Series(dtype=str)).fillna("")
    search_aliases = df.get("search_aliases", pd.Series(dtype=str)).fillna("")

    # Exact match (VI, EN, or aliases)
    exact = df[
        df["food_name"].str.lower().eq(food_name.lower())
        | food_name_vi.str.lower().eq(food_name.lower())
        | food_name_en.str.lower().eq(food_name.lower())
        | search_aliases.str.lower().eq(food_name.lower())
    ]
    if not exact.empty:
        return exact.iloc[0], "exact"

    # Prefix match
    prefix = df[
        df["food_name"].str.lower().str.startswith(food_name.lower(), na=False)
        | food_name_vi.str.lower().str.startswith(food_name.lower(), na=False)
        | food_name_en.str.lower().str.startswith(food_name.lower(), na=False)
        | search_aliases.str.lower().str.startswith(food_name.lower(), na=False)
    ]
    if not prefix.empty:
        return prefix.iloc[0], "prefix"

    # Substring fallback
    sub = df[
        df["food_name"].str.contains(food_name, case=False, na=False)
        | food_name_vi.str.contains(food_name, case=False, na=False)
        | food_name_en.str.contains(food_name, case=False, na=False)
        | search_aliases.str.contains(food_name, case=False, na=False)
    ]
    if not sub.empty:
        return sub.iloc[0], "substring"

    return None, "none"


def smart_safe_swap(
    food_name: str | None,
    allergies: list[str],
    top_k: int = 3,
    food_id: int | None = None,
) -> SwapOut:
    """Find similar foods in the same KMeans cluster, scored and allergen-safe.

    Uses state.kmeans_foods_df (subset with cluster_id). Falls back to
    state.foods_df if kmeans_foods_df is unavailable (KMeans not yet trained).
    """
    df = state.kmeans_foods_df
    if df is None or df.empty:
        # KMeans not trained; try full df as fallback (no cluster filter)
        df = state.foods_df
    if df is None or df.empty:
        return SwapOut(
            found=False,
            reason="ML Worker chưa train. Vui lòng thử lại sau.",
        )

    target, confidence = _find_target(df, food_name, food_id)
    if target is None:
        return SwapOut(
            found=False,
            reason=f"Không tìm thấy món '{food_name or food_id}' trong cơ sở dữ liệu.",
        )

    t_cluster = target.get("cluster_id")
    t_cal = _safe_float(target.get("calories"))
    cal_low, cal_high = t_cal * 0.85, t_cal * 1.15

    # Candidate pool: same cluster + calories in ±15% range + exclude original
    target_name_lower = str(target.get("food_name", "")).lower()
    target_id = target.get("id")

    if t_cluster is not None and "cluster_id" in df.columns:
        pool = df[
            (df["cluster_id"] == t_cluster)
            & df["calories"].between(cal_low, cal_high)
            & (df["id"] != target_id)
        ]
    else:
        # No cluster info; fall back to calorie range only
        pool = df[
            df["calories"].between(cal_low, cal_high)
            & (df["id"] != target_id)
        ]

    scaler = state.scaler_kmeans

    blocked = 0
    safe_scored: list[tuple[float, list[str], pd.Series]] = []

    for _, row in pool.iterrows():
        if not _is_safe(row, allergies):
            blocked += 1
            continue
        score, tags = _score_candidate(row, target, scaler)
        safe_scored.append((score, tags, row))

    total_checked = len(pool)
    # Sort by score descending
    safe_scored.sort(key=lambda x: x[0], reverse=True)

    candidates: list[FoodCandidateOut] = []
    for score, tags, row in safe_scored[:top_k]:
        candidates.append(FoodCandidateOut(
            food_id=int(row["id"]),
            food_name=str(row["food_name"]),
            calories=_safe_float(row.get("calories")),
            protein_g=_safe_float(row.get("protein_g")),
            fat_g=_safe_float(row.get("fat_g")),
            carbs_g=_safe_float(row.get("carbs_g")),
            health_score=None,
            nutriscore_grade=str(row["nutriscore_grade"]) if row.get("nutriscore_grade") else None,
            score=score,
            reason_tags=tags,
            nutrition_delta=_nutrition_delta(row, target),
        ))

    return SwapOut(
        found=True,
        original=SwapOriginalOut(
            food_id=int(target["id"]),
            food_name=str(target["food_name"]),
            calories=t_cal,
            cluster_id=int(t_cluster) if t_cluster is not None else None,
        ),
        match_confidence=confidence,
        blocked_unsafe_count=blocked,
        total_candidates_checked=total_checked,
        candidates=candidates,
        reason=None if candidates else "Không tìm thấy món thay thế an toàn trong cùng nhóm thực phẩm.",
    )


def healthy_recommend(
    max_cal: float, allergies: list[str], top_k: int = 3,
) -> HealthyOut:
    """Suggest top-K food rows under max_cal using provenance-backed fields.

    Uses state.foods_df (full snapshot) — independent of KMeans training.
    """
    df = state.foods_df
    if df is None or df.empty:
        return HealthyOut(
            max_cal=max_cal,
            blocked_unsafe_count=0,
            recommendations=[],
            reason="ML Worker chưa train. Vui lòng thử lại sau.",
        )

    cands = df[
        df["calories"].notna()
        & (df["calories"] <= max_cal)
        & df["nutriscore_grade"].isin(["A", "B", "C", "D", "E"])
    ]

    blocked = 0
    safe: list[pd.Series] = []
    for _, row in cands.iterrows():
        if _is_safe(row, allergies):
            safe.append(row)
        else:
            blocked += 1

    if not safe:
        return HealthyOut(
            max_cal=max_cal,
            blocked_unsafe_count=blocked,
            recommendations=[],
            reason="Không còn món có dữ liệu xếp hạng sau ngưỡng calo và bộ lọc dị ứng đã chọn.",
        )

    safe.sort(
        key=lambda r: (
            _nutriscore_bonus(r),
            _safe_float(r.get("fiber_g"), 0.0),
            _safe_float(r.get("protein_g"), 0.0),
            -_safe_float(r.get("calories"), max_cal),
        ),
        reverse=True,
    )

    recommendations = [
        HealthyFoodOut(
            food_id=int(r["id"]),
            food_name=str(r["food_name"]),
            calories=_safe_float(r.get("calories")),
            health_score=None,
            nutriscore_grade=str(r["nutriscore_grade"]) if r.get("nutriscore_grade") else None,
            protein_g=_safe_float(r.get("protein_g")),
            fat_g=_safe_float(r.get("fat_g")),
            carbs_g=_safe_float(r.get("carbs_g")),
        )
        for r in safe[:top_k]
    ]

    return HealthyOut(
        max_cal=max_cal,
        blocked_unsafe_count=blocked,
        recommendations=recommendations,
    )
