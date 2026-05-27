"""Singleton holding all in-memory ML artifacts.

Updated atomically by `services.ai_engine.train_all()` so requests can never
read a half-trained state.
"""
from dataclasses import dataclass, field
from threading import RLock
from typing import Any

import pandas as pd


@dataclass
class ModelState:
    """All trained artifacts. Each field is None until first training."""
    # Full foods snapshot (all rows from DB). Used by Healthy recommendation.
    foods_df: pd.DataFrame | None = None

    # KMeans subset: rows with complete macro features + cluster_id assigned.
    # Only used by Smart Swap. Separate so Healthy works even if KMeans skipped.
    kmeans_foods_df: pd.DataFrame | None = None

    # KMeans + scaler for clustering on (calories, protein, fat, carbs)
    scaler_kmeans: Any | None = None
    kmeans: Any | None = None

    # Linear regression: (protein, fat, carbs) -> calories  (sanity-check)
    lr: Any | None = None

    # MLPClassifier nutriscore (5 classes A-E) + scaler + label encoder
    scaler_nutriscore: Any | None = None
    label_encoder_nutriscore: Any | None = None
    mlp_nutriscore: Any | None = None

    # MLPClassifier food category (top 8) + scaler + LE
    scaler_category: Any | None = None
    label_encoder_category: Any | None = None
    mlp_category: Any | None = None

    # Metrics from last training
    train_metrics: dict[str, Any] = field(default_factory=dict)
    is_trained: bool = False

    _lock: RLock = field(default_factory=RLock)

    def write(self, **patch):
        """Atomic update."""
        with self._lock:
            for k, v in patch.items():
                setattr(self, k, v)


# Module-level singleton
state = ModelState()
