#!/usr/bin/env python3
"""V2 experiments:
- Re-run classification benchmark and SAVE per-fold scores
- Compute 95% CI (t-distribution) and paired Wilcoxon test (RF vs MLP)
- KMeans benchmark: k=4..12 with 3 metrics (Silhouette, Davies-Bouldin, Calinski-Harabasz)
- PCA 2D coordinates of cluster centroids for visualization
"""
import json
import numpy as np
import pandas as pd
import warnings
warnings.filterwarnings("ignore")
from scipy import stats

from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.metrics import (r2_score, mean_absolute_error, accuracy_score,
                              f1_score, silhouette_score, davies_bouldin_score,
                              calinski_harabasz_score)
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.dummy import DummyClassifier
from sklearn.utils.class_weight import compute_sample_weight
import xgboost as xgb
import lightgbm as lgb

RNG = 42
np.random.seed(RNG)

DATA = "/Users/Jason/Downloads/Claude Code/nutrition-platform/data/normalized_foods_vi.csv"
df = pd.read_csv(DATA, low_memory=False)
df["src"] = np.where(df["nutriscore_grade"].notna(), "OFF", "USDA")
print(f"Loaded {len(df)} rows\n")

# ============================================================
# 1) NutriScore benchmark — save per-fold scores
# ============================================================
print("=" * 60)
print("BENCHMARK 1: NutriScore with per-fold scores + stat tests")
print("=" * 60)
features = ["calories", "protein_g", "fat_g", "saturated_fat_g",
            "carbs_g", "sugar_g", "fiber_g", "sodium_mg"]
nutri_df = df[df["nutriscore_grade"].notna()].copy()
n_before_drop = len(nutri_df)
nutri_df = nutri_df.dropna(subset=features + ["nutriscore_grade"])
n_after_drop = len(nutri_df)
print(f"NutriScore: {n_before_drop} có nutriscore, sau dropna 8 features → {n_after_drop}")

X = nutri_df[features].values
y = LabelEncoder().fit_transform(nutri_df["nutriscore_grade"].astype(str).values)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RNG)
fold_splits = list(cv.split(X, y))  # FIXED — same folds for all models

models = {
    "Majority baseline":             DummyClassifier(strategy="most_frequent", random_state=RNG),
    "Logistic Regression":           LogisticRegression(max_iter=2000, random_state=RNG, class_weight="balanced"),
    "Random Forest":                 RandomForestClassifier(n_estimators=300, max_depth=None, min_samples_leaf=2, random_state=RNG, n_jobs=-1, class_weight="balanced"),
    "XGBoost":                       xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, random_state=RNG, n_jobs=-1, eval_metric="mlogloss", verbosity=0),
    "LightGBM":                      lgb.LGBMClassifier(n_estimators=300, max_depth=-1, learning_rate=0.1, num_leaves=31, random_state=RNG, n_jobs=-1, class_weight="balanced", verbose=-1),
    "MLP (128,64)":                  MLPClassifier(hidden_layer_sizes=(128,64), max_iter=300, early_stopping=True, random_state=RNG),
}

per_fold = {name: {"acc": [], "f1": []} for name in models}

for fold_idx, (tr, te) in enumerate(fold_splits):
    for name, base_clf in models.items():
        # Re-instantiate via clone-ish: re-construct with same hyperparams
        # Actually for simplicity we re-create
        pipe = Pipeline([("scaler", StandardScaler()), ("clf", base_clf)])
        pipe.fit(X[tr], y[tr])
        pred = pipe.predict(X[te])
        per_fold[name]["acc"].append(accuracy_score(y[te], pred))
        per_fold[name]["f1"].append(f1_score(y[te], pred, average="weighted"))

# Compute 95% CI (t-distribution, n=5 → t_{0.025, 4} = 2.776)
T_CRIT_4DF = 2.776
def stats95(arr):
    a = np.asarray(arr)
    m = a.mean(); s = a.std(ddof=1)
    sem = s / np.sqrt(len(a))
    ci = T_CRIT_4DF * sem
    return m, s, ci

print("\n| Mô hình | Acc (mean ± 95% CI) | F1-w (mean ± 95% CI) |")
nutri_stats = {}
for name in models:
    a_m, a_s, a_ci = stats95(per_fold[name]["acc"])
    f_m, f_s, f_ci = stats95(per_fold[name]["f1"])
    nutri_stats[name] = {
        "acc_mean": float(a_m), "acc_std": float(a_s), "acc_ci95": float(a_ci),
        "f1_mean":  float(f_m), "f1_std":  float(f_s), "f1_ci95":  float(f_ci),
        "acc_folds": [float(x) for x in per_fold[name]["acc"]],
        "f1_folds":  [float(x) for x in per_fold[name]["f1"]],
    }
    print(f"| {name:25s} | {a_m:.4f} ± {a_ci:.4f} | {f_m:.4f} ± {f_ci:.4f} |")

# Paired Wilcoxon: RF vs MLP, XGB vs MLP, LGB vs MLP
print("\n--- Paired Wilcoxon signed-rank test (n=5 folds, F1-weighted) ---")
mlp_f1 = per_fold["MLP (128,64)"]["f1"]
wilcoxon_results = {}
for name in ["Random Forest", "XGBoost", "LightGBM", "Logistic Regression"]:
    other = per_fold[name]["f1"]
    delta = np.array(other) - np.array(mlp_f1)
    try:
        stat, p = stats.wilcoxon(other, mlp_f1, alternative="two-sided", zero_method="wilcox")
    except ValueError as e:
        stat, p = (float("nan"), float("nan"))
    wilcoxon_results[name] = {
        "delta_mean": float(delta.mean()),
        "wilcoxon_stat": float(stat) if not np.isnan(stat) else None,
        "p_value": float(p) if not np.isnan(p) else None,
        "fold_deltas": [float(x) for x in delta],
    }
    print(f"  {name:25s} vs MLP  Δ F1={delta.mean():+.4f}  W={stat}  p={p:.4f}")

# ============================================================
# 2) Food Category benchmark — same protocol
# ============================================================
print("\n" + "=" * 60)
print("BENCHMARK 2: Food Category (8-class) with per-fold scores")
print("=" * 60)
cat_df = df.dropna(subset=["food_type", "calories", "protein_g", "fat_g", "carbs_g"]).copy()
top8 = cat_df["food_type"].value_counts().head(8).index.tolist()
cat_df = cat_df[cat_df["food_type"].isin(top8)]
extra = ["fiber_g", "sugar_g", "sodium_mg"]
feat_cat = ["calories", "protein_g", "fat_g", "carbs_g"]
for c in extra:
    if cat_df[c].notna().mean() > 0.5:
        cat_df[c] = cat_df[c].fillna(cat_df[c].median())
        feat_cat.append(c)

Xc = cat_df[feat_cat].values
yc = LabelEncoder().fit_transform(cat_df["food_type"].astype(str).values)
print(f"Food Category: n={len(cat_df)}, features={feat_cat}")

cv2 = StratifiedKFold(n_splits=5, shuffle=True, random_state=RNG)
fold_splits_cat = list(cv2.split(Xc, yc))

models_cat = {
    "Majority baseline":             DummyClassifier(strategy="most_frequent", random_state=RNG),
    "Logistic Regression":           LogisticRegression(max_iter=2000, random_state=RNG, class_weight="balanced"),
    "Random Forest":                 RandomForestClassifier(n_estimators=300, max_depth=None, min_samples_leaf=2, random_state=RNG, n_jobs=-1, class_weight="balanced"),
    "XGBoost":                       xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, random_state=RNG, n_jobs=-1, eval_metric="mlogloss", verbosity=0),
    "LightGBM":                      lgb.LGBMClassifier(n_estimators=300, learning_rate=0.1, random_state=RNG, n_jobs=-1, class_weight="balanced", verbose=-1),
    "MLP (128,64)":                  MLPClassifier(hidden_layer_sizes=(128,64), max_iter=200, early_stopping=True, random_state=RNG),
}

per_fold_cat = {name: {"acc": [], "f1": []} for name in models_cat}
for fold_idx, (tr, te) in enumerate(fold_splits_cat):
    for name, base_clf in models_cat.items():
        pipe = Pipeline([("scaler", StandardScaler()), ("clf", base_clf)])
        pipe.fit(Xc[tr], yc[tr])
        pred = pipe.predict(Xc[te])
        per_fold_cat[name]["acc"].append(accuracy_score(yc[te], pred))
        per_fold_cat[name]["f1"].append(f1_score(yc[te], pred, average="weighted"))

cat_stats = {}
print("\n| Mô hình | Acc (mean ± 95% CI) | F1-w (mean ± 95% CI) |")
for name in models_cat:
    a_m, a_s, a_ci = stats95(per_fold_cat[name]["acc"])
    f_m, f_s, f_ci = stats95(per_fold_cat[name]["f1"])
    cat_stats[name] = {
        "acc_mean": float(a_m), "acc_std": float(a_s), "acc_ci95": float(a_ci),
        "f1_mean":  float(f_m), "f1_std":  float(f_s), "f1_ci95":  float(f_ci),
        "acc_folds": [float(x) for x in per_fold_cat[name]["acc"]],
        "f1_folds":  [float(x) for x in per_fold_cat[name]["f1"]],
    }
    print(f"| {name:25s} | {a_m:.4f} ± {a_ci:.4f} | {f_m:.4f} ± {f_ci:.4f} |")

print("\n--- Paired Wilcoxon: vs MLP (F1-weighted) ---")
mlp_f1_cat = per_fold_cat["MLP (128,64)"]["f1"]
wilcoxon_cat = {}
for name in ["Random Forest", "XGBoost", "LightGBM"]:
    other = per_fold_cat[name]["f1"]
    delta = np.array(other) - np.array(mlp_f1_cat)
    stat, p = stats.wilcoxon(other, mlp_f1_cat, alternative="two-sided")
    wilcoxon_cat[name] = {"delta_mean": float(delta.mean()), "wilcoxon_stat": float(stat), "p_value": float(p)}
    print(f"  {name:25s} vs MLP  Δ F1={delta.mean():+.4f}  W={stat}  p={p:.4f}")

# ============================================================
# 3) KMeans benchmark — k=4..12 with 3 metrics
# ============================================================
print("\n" + "=" * 60)
print("BENCHMARK 3: KMeans k=4..12 — Silhouette / DB / CH")
print("=" * 60)
clust_features = ["calories", "protein_g", "fat_g", "carbs_g"]
clust_df = df.dropna(subset=clust_features).copy()
# Light outlier trim (mirror report)
for col in clust_features:
    q99 = clust_df[col].quantile(0.999)
    clust_df = clust_df[clust_df[col] <= q99]
print(f"Clustering n = {len(clust_df)} (after 99.9 percentile trim)")
Xk = StandardScaler().fit_transform(clust_df[clust_features].values)

# Sample for speed of metric computation (Silhouette is O(n²))
sample_size = min(5000, len(Xk))
rng = np.random.default_rng(RNG)
sample_idx = rng.choice(len(Xk), size=sample_size, replace=False)

kmeans_results = []
for k in range(4, 13):
    km = KMeans(n_clusters=k, n_init=10, max_iter=300, random_state=RNG)
    labels = km.fit_predict(Xk)
    sil = silhouette_score(Xk[sample_idx], labels[sample_idx])
    db  = davies_bouldin_score(Xk, labels)
    ch  = calinski_harabasz_score(Xk, labels)
    inertia = km.inertia_
    kmeans_results.append({
        "k": k, "silhouette": float(sil), "davies_bouldin": float(db),
        "calinski_harabasz": float(ch), "inertia": float(inertia)
    })
    print(f"  k={k:2d}  Silhouette={sil:.4f}  DB={db:.4f}  CH={ch:.1f}  Inertia={inertia:.1f}")

# PCA 2D for visualization (centroids only)
km_best = KMeans(n_clusters=8, n_init=10, random_state=RNG).fit(Xk)
pca = PCA(n_components=2, random_state=RNG).fit(Xk)
pca_centroids = pca.transform(km_best.cluster_centers_).tolist()
print(f"\nPCA explained variance ratio: {pca.explained_variance_ratio_}")
print(f"PCA 2D centroids (k=8): {pca_centroids}")

# ============================================================
# SAVE ALL RESULTS
# ============================================================
out = {
    "nutri_stats": nutri_stats,
    "nutri_n_before_drop": int(n_before_drop),
    "nutri_n_after_drop": int(n_after_drop),
    "wilcoxon_nutri_vs_mlp": wilcoxon_results,
    "cat_stats": cat_stats,
    "cat_n": int(len(cat_df)),
    "wilcoxon_cat_vs_mlp": wilcoxon_cat,
    "kmeans": kmeans_results,
    "kmeans_n": int(len(clust_df)),
    "pca_explained_variance": pca.explained_variance_ratio_.tolist(),
    "pca_centroids_k8": pca_centroids,
}
with open("/tmp/exp_v2.json", "w") as f:
    json.dump(out, f, indent=2)
print("\nResults saved to /tmp/exp_v2.json")
