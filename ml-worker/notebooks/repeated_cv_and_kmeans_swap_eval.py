"""Two extra experiments requested by thầy:
1. KMeans task-level eval: k=5 vs k=8 on Smart Safe Swap
2. 10×5-fold repeated CV with Wilcoxon (need 50 paired observations)
"""
import json, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.dummy import DummyClassifier
import xgboost as xgb
import lightgbm as lgb

RNG = 42
np.random.seed(RNG)
DATA = "/Users/Jason/Downloads/Claude Code/nutrition-platform/data/normalized_foods_vi.csv"
df = pd.read_csv(DATA, low_memory=False)

# ============================================================
# Part 1: KMeans task-level eval — Smart Safe Swap
# ============================================================
print("=" * 70)
print("PART 1: KMeans k=5 vs k=8 — Smart Safe Swap task-level eval")
print("=" * 70)

clust_feats = ["calories", "protein_g", "fat_g", "carbs_g"]
allergen_cols = ["contains_gluten","contains_dairy","contains_nuts",
                 "contains_soy","contains_eggs","contains_fish"]
needed = clust_feats + allergen_cols
sub = df.dropna(subset=clust_feats).copy()
for c in allergen_cols:
    sub[c] = sub[c].fillna(False).astype(bool)
# 99.9% outlier trim
for col in clust_feats:
    q99 = sub[col].quantile(0.999)
    sub = sub[sub[col] <= q99]
sub = sub.reset_index(drop=True)
print(f"n = {len(sub):,}")

scaler = StandardScaler().fit(sub[clust_feats])
X = scaler.transform(sub[clust_feats])

def eval_swap(k, sample_size=100, n_replicas=5):
    """For each sampled food, find swap candidates in same cluster.
    Simulate 6 allergen scenarios. Metric:
      - cand_count: how many same-cluster foods (≥3 expected)
      - safe_rate: fraction of foods having ≥3 safe candidates after allergen filter
      - mean_macro_dist: average L2 distance to candidate centroid
      - mean_health_delta: average improvement in health_score
    """
    km = KMeans(n_clusters=k, n_init=10, random_state=RNG).fit(X)
    labels = km.labels_
    rng = np.random.default_rng(RNG)
    metrics_per_replica = []
    for rep in range(n_replicas):
        # sample 100 query foods (different each replica)
        seed = RNG + rep
        rng_r = np.random.default_rng(seed)
        idx = rng_r.choice(len(sub), size=sample_size, replace=False)
        # simulate 6 allergen scenarios (one allergen each)
        cand_counts, safe_yes, macro_dists, health_deltas = [], [], [], []
        for q_idx in idx:
            q_lbl = labels[q_idx]
            q_vec = X[q_idx]
            same_cluster = np.where(labels == q_lbl)[0]
            same_cluster = same_cluster[same_cluster != q_idx]
            cand_counts.append(len(same_cluster))
            for allergen in allergen_cols:
                user_avoids = True  # simulate user has THIS allergen
                # filter candidates: must NOT have this allergen
                safe_mask = ~sub.loc[same_cluster, allergen].values
                safe_cand = same_cluster[safe_mask]
                safe_yes.append(int(len(safe_cand) >= 3))
                if len(safe_cand) >= 3:
                    # take top-3 nearest by macro
                    dists = np.linalg.norm(X[safe_cand] - q_vec, axis=1)
                    top3 = safe_cand[np.argsort(dists)[:3]]
                    macro_dists.append(float(dists[np.argsort(dists)[:3]].mean()))
                    # health delta
                    q_h = sub.loc[q_idx, "health_score"]
                    if pd.notna(q_h):
                        cand_h = sub.loc[top3, "health_score"].dropna()
                        if len(cand_h):
                            health_deltas.append(float(cand_h.mean() - q_h))
        metrics_per_replica.append({
            "median_cand": float(np.median(cand_counts)),
            "p_ge3_cand": float(np.mean([c>=3 for c in cand_counts])),
            "safe_rate": float(np.mean(safe_yes)),
            "mean_macro_dist": float(np.mean(macro_dists)) if macro_dists else None,
            "mean_health_delta": float(np.mean(health_deltas)) if health_deltas else None,
        })
    return metrics_per_replica

print("\nResults (mean over 5 replicas, 100 query foods × 6 allergen scenarios each):")
res_k5 = eval_swap(5, sample_size=100, n_replicas=5)
res_k8 = eval_swap(8, sample_size=100, n_replicas=5)

def agg(reps):
    return {k: float(np.mean([r[k] for r in reps if r[k] is not None])) for k in reps[0]}

agg5, agg8 = agg(res_k5), agg(res_k8)
print(f"\n  Metric                    | k=5            | k=8           ")
print(f"  --------------------------|----------------|---------------")
print(f"  Median # same-cluster cand | {agg5['median_cand']:>13.1f}  | {agg8['median_cand']:>13.1f}")
print(f"  P(≥3 candidates) overall   | {agg5['p_ge3_cand']:>13.4f}  | {agg8['p_ge3_cand']:>13.4f}")
print(f"  Safe rate (≥3 after filter)| {agg5['safe_rate']:>13.4f}  | {agg8['safe_rate']:>13.4f}")
print(f"  Mean macro distance (z-sp) | {agg5['mean_macro_dist']:>13.4f}  | {agg8['mean_macro_dist']:>13.4f}")
print(f"  Mean health_score delta    | {agg5['mean_health_delta']:>+13.4f}  | {agg8['mean_health_delta']:>+13.4f}")

# ============================================================
# Part 2: 10×5-fold repeated CV with Wilcoxon
# ============================================================
print("\n" + "=" * 70)
print("PART 2: 10×5-fold repeated CV — NutriScore + Food Category")
print("=" * 70)

def repeated_cv(X, y, models, n_repeats=10, n_folds=5):
    """Return per-model list of (n_repeats × n_folds) F1-weighted scores."""
    all_scores = {name: [] for name in models}
    for repeat in range(n_repeats):
        cv = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=RNG + repeat)
        for tr, te in cv.split(X, y):
            for name, clf_factory in models.items():
                clf = clf_factory()
                pipe = Pipeline([("scaler", StandardScaler()), ("clf", clf)])
                pipe.fit(X[tr], y[tr])
                pred = pipe.predict(X[te])
                all_scores[name].append(f1_score(y[te], pred, average="weighted"))
    return all_scores

# NutriScore
print("\n[NutriScore]")
features_ns = ["calories","protein_g","fat_g","saturated_fat_g","carbs_g","sugar_g","fiber_g","sodium_mg"]
ns = df[df["nutriscore_grade"].notna()].dropna(subset=features_ns+["nutriscore_grade"]).copy()
print(f"  n = {len(ns)}")
Xns = ns[features_ns].values
yns = LabelEncoder().fit_transform(ns["nutriscore_grade"].astype(str).values)

models_ns = {
    "Majority":  lambda: DummyClassifier(strategy="most_frequent", random_state=RNG),
    "LogReg":    lambda: LogisticRegression(max_iter=2000, random_state=RNG, class_weight="balanced"),
    "RF":        lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, random_state=RNG, n_jobs=-1, class_weight="balanced"),
    "XGBoost":   lambda: xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, random_state=RNG, n_jobs=-1, eval_metric="mlogloss", verbosity=0),
    "LightGBM":  lambda: lgb.LGBMClassifier(n_estimators=300, learning_rate=0.1, random_state=RNG, n_jobs=-1, class_weight="balanced", verbose=-1),
    "MLP":       lambda: MLPClassifier(hidden_layer_sizes=(128,64), max_iter=300, early_stopping=True, random_state=RNG),
}
scores_ns = repeated_cv(Xns, yns, models_ns, n_repeats=10, n_folds=5)

# 95% CI from 50 observations: t_{0.025, 49} ≈ 2.010
T49 = 2.010
print(f"\n  Mô hình   | F1-w mean ± 95% CI (n=50)")
for name, sc in scores_ns.items():
    a = np.array(sc); m = a.mean(); s = a.std(ddof=1); ci = T49 * s / np.sqrt(len(a))
    print(f"  {name:9s} | {m:.4f} ± {ci:.4f}")

# Wilcoxon: RF vs MLP, XGB vs MLP, LGB vs MLP — on 50 paired observations
print(f"\n  Paired Wilcoxon (n=50, F1-w):")
wilcox_ns = {}
mlp_arr = np.array(scores_ns["MLP"])
for name in ["RF","XGBoost","LightGBM"]:
    other = np.array(scores_ns[name])
    delta = other - mlp_arr
    stat, p = stats.wilcoxon(other, mlp_arr, alternative="two-sided")
    wilcox_ns[name] = {"delta_mean": float(delta.mean()), "stat": float(stat), "p": float(p)}
    print(f"    {name:9s} vs MLP  Δ={delta.mean():+.4f}  p={p:.2e}")

# Food Category
print("\n[Food Category]")
cat = df.dropna(subset=["food_type","calories","protein_g","fat_g","carbs_g"]).copy()
top8 = cat["food_type"].value_counts().head(8).index.tolist()
cat = cat[cat["food_type"].isin(top8)]
feat_cat = ["calories","protein_g","fat_g","carbs_g"]
for c in ["fiber_g","sugar_g","sodium_mg"]:
    cat[c] = cat[c].fillna(cat[c].median()); feat_cat.append(c)
print(f"  n = {len(cat)}")
Xc = cat[feat_cat].values
yc = LabelEncoder().fit_transform(cat["food_type"].astype(str).values)

models_cat = {
    "Majority":  lambda: DummyClassifier(strategy="most_frequent", random_state=RNG),
    "LogReg":    lambda: LogisticRegression(max_iter=2000, random_state=RNG, class_weight="balanced"),
    "RF":        lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, random_state=RNG, n_jobs=-1, class_weight="balanced"),
    "XGBoost":   lambda: xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, random_state=RNG, n_jobs=-1, eval_metric="mlogloss", verbosity=0),
    "LightGBM":  lambda: lgb.LGBMClassifier(n_estimators=300, learning_rate=0.1, random_state=RNG, n_jobs=-1, class_weight="balanced", verbose=-1),
    "MLP":       lambda: MLPClassifier(hidden_layer_sizes=(128,64), max_iter=200, early_stopping=True, random_state=RNG),
}
scores_cat = repeated_cv(Xc, yc, models_cat, n_repeats=10, n_folds=5)
print(f"\n  Mô hình   | F1-w mean ± 95% CI (n=50)")
for name, sc in scores_cat.items():
    a = np.array(sc); m = a.mean(); s = a.std(ddof=1); ci = T49 * s / np.sqrt(len(a))
    print(f"  {name:9s} | {m:.4f} ± {ci:.4f}")

print(f"\n  Paired Wilcoxon (n=50, F1-w):")
wilcox_cat = {}
mlp_arr = np.array(scores_cat["MLP"])
for name in ["RF","XGBoost","LightGBM"]:
    other = np.array(scores_cat[name])
    delta = other - mlp_arr
    stat, p = stats.wilcoxon(other, mlp_arr, alternative="two-sided")
    wilcox_cat[name] = {"delta_mean": float(delta.mean()), "stat": float(stat), "p": float(p)}
    print(f"    {name:9s} vs MLP  Δ={delta.mean():+.4f}  p={p:.2e}")

# Save
out = {
    "kmeans_swap": {"k5": agg5, "k8": agg8, "k5_replicas": res_k5, "k8_replicas": res_k8},
    "repeated_cv_nutri": {
        "stats": {name: {
            "mean": float(np.mean(sc)),
            "std":  float(np.std(sc, ddof=1)),
            "ci95": float(T49 * np.std(sc, ddof=1) / np.sqrt(len(sc))),
            "n": len(sc),
        } for name, sc in scores_ns.items()},
        "wilcoxon_vs_mlp": wilcox_ns,
        "raw_scores": {name: [float(x) for x in sc] for name, sc in scores_ns.items()},
    },
    "repeated_cv_cat": {
        "stats": {name: {
            "mean": float(np.mean(sc)),
            "std":  float(np.std(sc, ddof=1)),
            "ci95": float(T49 * np.std(sc, ddof=1) / np.sqrt(len(sc))),
            "n": len(sc),
        } for name, sc in scores_cat.items()},
        "wilcoxon_vs_mlp": wilcox_cat,
    },
}
with open("/tmp/exp_extra.json","w") as f:
    json.dump(out, f, indent=2)
print("\nSaved /tmp/exp_extra.json")
