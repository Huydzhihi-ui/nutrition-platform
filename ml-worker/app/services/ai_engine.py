"""Port of test2.py GlobalAIEngine using sklearn (no TensorFlow).

Trains 4 artifacts:
  1. KMeans (8 clusters) on macros - used by smart_swap recommender
  2. LinearRegression (P/F/C -> Cal) - sanity validator
  3. MLPClassifier (5 classes A-E) - NutriScore prediction
  4. MLPClassifier (top 8 categories) - food category prediction

Data is loaded from Postgres `foods` table (NOT from CSV at runtime).
"""
from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from app.core.state import state

# Macros used for KMeans + LR (test2.py: ['calories','protein_g','fat_g','carbs_g'])
KMEANS_FEATURES = ["calories", "protein_g", "fat_g", "carbs_g"]

# NutriScore features (test2.py: 8 features per 100g)
NUTRISCORE_FEATURES = [
    "calories", "protein_g", "fat_g", "carbs_g",
    "sugar_g", "saturated_fat_g", "sodium_mg", "fiber_g",
]

# Category features (same shape as nutriscore for simpler input model)
CATEGORY_FEATURES = NUTRISCORE_FEATURES


async def _load_foods() -> pd.DataFrame:
    """Pull all `foods` rows into a DataFrame for training."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            SELECT id, food_id_hash, food_name, food_type, food_category,
                   food_name_vi, food_name_en, search_aliases,
                   calories, protein_g, fat_g, carbs_g, fiber_g, sugar_g,
                   saturated_fat_g, sodium_mg, nutriscore_grade, health_score,
                   contains_gluten, contains_dairy, contains_nuts,
                   contains_soy, contains_eggs, contains_fish
            FROM foods
        """))
        rows = result.mappings().all()

    df = pd.DataFrame(rows)
    logger.info(f"Loaded {len(df)} foods from Postgres")
    return df


def _train_kmeans_lr(df: pd.DataFrame) -> dict[str, Any]:
    """Cluster foods by macros + train calorie linear regressor."""
    sub = df.dropna(subset=KMEANS_FEATURES).copy()
    if len(sub) < 50:
        raise RuntimeError(f"Not enough training rows: {len(sub)}")

    X = sub[KMEANS_FEATURES].astype(float).values

    # Linear regression as sanity check (P/F/C -> Cal). 4kcal/g protein, 9 fat, 4 carb.
    lr = LinearRegression().fit(sub[["protein_g", "fat_g", "carbs_g"]].values,
                                sub["calories"].values)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    kmeans = KMeans(
        n_clusters=8,
        init="k-means++",
        random_state=42,
        n_init=10,
    ).fit(X_scaled)

    sub["cluster_id"] = kmeans.labels_
    # kmeans_foods_df = subset with cluster labels (Smart Swap only)
    state.write(kmeans_foods_df=sub.reset_index(drop=True))

    return {
        "kmeans_inertia": float(kmeans.inertia_),
        "lr_r2": float(lr.score(sub[["protein_g","fat_g","carbs_g"]].values, sub["calories"].values)),
    }, scaler, kmeans, lr, sub[["id", "cluster_id"]]


async def _async_bulk_update(cluster_df: pd.DataFrame) -> None:
    """Async bulk UPDATE foods SET cluster_id = ? WHERE id = ?."""
    pairs = list(zip(cluster_df["id"].astype(int), cluster_df["cluster_id"].astype(int)))
    if not pairs:
        return
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("UPDATE foods SET cluster_id = :cid WHERE id = :fid"),
            [{"cid": cid, "fid": fid} for fid, cid in pairs],
        )
        await session.commit()
    logger.info(f"✅ Persisted cluster_id for {len(pairs)} foods to DB")


async def _bulk_update_cluster_ids(cluster_df: pd.DataFrame) -> None:
    """Write cluster_id values back to DB without crossing event loops."""
    try:
        await _async_bulk_update(cluster_df)
    except Exception as e:
        logger.warning(f"⚠️  cluster_id bulk update skipped: {e}")


def _train_nutriscore(df: pd.DataFrame) -> dict[str, Any]:
    """MLP for A-E NutriScore - 5 classes, balanced class weights."""
    sub = df.dropna(subset=["nutriscore_grade"]).copy()
    sub = sub[sub["nutriscore_grade"].isin(["A","B","C","D","E"])]
    if len(sub) < 100:
        logger.warning(f"NutriScore: only {len(sub)} rows - skipping")
        return {"nutriscore_status": "skipped_too_few_rows"}, None, None, None

    sub[NUTRISCORE_FEATURES] = sub[NUTRISCORE_FEATURES].fillna(0).astype(float)

    le = LabelEncoder()
    y = le.fit_transform(sub["nutriscore_grade"].values)
    scaler = StandardScaler()
    X = scaler.fit_transform(sub[NUTRISCORE_FEATURES].values)

    # MLPClassifier ~ Keras Sequential (Dense 128 + Dense 64 + Softmax 5)
    mlp = MLPClassifier(
        hidden_layer_sizes=(128, 64),
        activation="relu",
        solver="adam",
        max_iter=100,
        early_stopping=True,
        validation_fraction=0.2,
        n_iter_no_change=5,
        random_state=42,
    )
    mlp.fit(X, y)

    return {
        "nutriscore_train_acc": float(mlp.score(X, y)),
        "nutriscore_val_loss": (lambda v: float(v) if v is not None else None)(getattr(mlp, "best_loss_", None)),
        "nutriscore_classes": le.classes_.tolist(),
        "nutriscore_n_samples": int(len(sub)),
    }, scaler, le, mlp


def _train_category(df: pd.DataFrame) -> dict[str, Any]:
    sub = df.dropna(subset=["food_category"]).copy()
    if len(sub) < 100:
        logger.warning(f"Category: only {len(sub)} rows - skipping")
        return {"category_status": "skipped_too_few_rows"}, None, None, None

    top8 = sub["food_category"].value_counts().nlargest(8).index
    sub = sub[sub["food_category"].isin(top8)].copy()
    sub[CATEGORY_FEATURES] = sub[CATEGORY_FEATURES].fillna(0).astype(float)

    le = LabelEncoder()
    y = le.fit_transform(sub["food_category"].values)
    scaler = StandardScaler()
    X = scaler.fit_transform(sub[CATEGORY_FEATURES].values)

    mlp = MLPClassifier(
        hidden_layer_sizes=(128,),
        activation="relu",
        solver="adam",
        max_iter=50,
        early_stopping=True,
        validation_fraction=0.2,
        n_iter_no_change=5,
        random_state=42,
    )
    mlp.fit(X, y)

    return {
        "category_train_acc": float(mlp.score(X, y)),
        "category_classes": le.classes_.tolist(),
        "category_n_samples": int(len(sub)),
    }, scaler, le, mlp


async def train_all() -> dict[str, Any]:
    """Run full training pipeline. Updates `state` atomically when done."""
    t0 = time.time()
    logger.info("🧠 ML Engine: training pipeline started")

    df = await _load_foods()
    if len(df) == 0:
        raise RuntimeError("foods table is empty - run seed first")

    metrics: dict[str, Any] = {"n_foods": len(df)}

    # Persist full foods snapshot first so Healthy recommendation is always available,
    # even if KMeans training fails or is skipped due to insufficient macro data.
    state.write(foods_df=df.copy())

    logger.info("[1/3] KMeans + LR ...")
    m1, sc_km, kmeans, lr, cluster_df = _train_kmeans_lr(df)
    metrics.update(m1)
    # Persist cluster_id back to DB so admin dashboard and next restart can read it.
    # Best-effort: failure here logs a warning but does not fail training.
    await _bulk_update_cluster_ids(cluster_df)

    logger.info("[2/3] MLP NutriScore ...")
    m2, sc_n, le_n, mlp_n = _train_nutriscore(df)
    metrics.update(m2)

    logger.info("[3/3] MLP Category ...")
    m3, sc_c, le_c, mlp_c = _train_category(df)
    metrics.update(m3)

    metrics["train_seconds"] = round(time.time() - t0, 2)

    state.write(
        scaler_kmeans=sc_km,
        kmeans=kmeans,
        lr=lr,
        scaler_nutriscore=sc_n,
        label_encoder_nutriscore=le_n,
        mlp_nutriscore=mlp_n,
        scaler_category=sc_c,
        label_encoder_category=le_c,
        mlp_category=mlp_c,
        train_metrics=metrics,
        is_trained=True,
    )

    logger.success(f"✅ Training done in {metrics['train_seconds']}s | metrics={metrics}")
    return metrics


# ----- Inference helpers -----

def predict_nutriscore(macros: dict[str, float]) -> dict[str, Any]:
    if not state.is_trained or state.mlp_nutriscore is None:
        raise RuntimeError("Models not trained yet")
    feat = np.array([[macros.get(k, 0.0) for k in NUTRISCORE_FEATURES]], dtype=float)
    X = state.scaler_nutriscore.transform(feat)
    proba = state.mlp_nutriscore.predict_proba(X)[0]
    idx = int(np.argmax(proba))
    return {
        "grade": str(state.label_encoder_nutriscore.inverse_transform([idx])[0]),
        "confidence": round(float(proba[idx]), 4),
        "all_probs": {
            cls: round(float(p), 4)
            for cls, p in zip(state.label_encoder_nutriscore.classes_, proba)
        },
    }


def predict_category(macros: dict[str, float]) -> dict[str, Any]:
    if not state.is_trained or state.mlp_category is None:
        raise RuntimeError("Category model not trained yet")
    feat = np.array([[macros.get(k, 0.0) for k in CATEGORY_FEATURES]], dtype=float)
    X = state.scaler_category.transform(feat)
    proba = state.mlp_category.predict_proba(X)[0]
    idx = int(np.argmax(proba))
    return {
        "category": str(state.label_encoder_category.inverse_transform([idx])[0]),
        "confidence": round(float(proba[idx]), 4),
    }
