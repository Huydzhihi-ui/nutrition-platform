"""Verify Atwater circularity in OFF and USDA after filtering."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
import warnings
warnings.filterwarnings("ignore")

DATA = "/Users/Jason/Downloads/Claude Code/nutrition-platform/data"
RNG = 42

# --- 1. OFF raw circularity check ---
print("=" * 70)
print("1. OFF raw: energy_kcal vs (4P + 9F + 4C)")
print("=" * 70)
off = pd.read_csv(f"{DATA}/foods_health_scores_allergens.csv")
off = off.dropna(subset=["energy_kcal", "proteins_100g", "fat_100g", "carbs_100g"])
off["atwater"] = 4 * off["proteins_100g"] + 9 * off["fat_100g"] + 4 * off["carbs_100g"]
off["diff"] = off["energy_kcal"] - off["atwater"]
print(f"  n = {len(off)}")
print(f"  median |diff| = {off['diff'].abs().median():.2f} kcal")
print(f"  |diff| <=  5 kcal: {(off['diff'].abs() <= 5).mean()*100:.1f}%")
print(f"  |diff| <= 20 kcal: {(off['diff'].abs() <= 20).mean()*100:.1f}%")
print(f"  |diff| <= 50 kcal: {(off['diff'].abs() <= 50).mean()*100:.1f}%")
print(f"  |diff| > 100 kcal: {(off['diff'].abs() > 100).mean()*100:.1f}%")

# --- 2. Normalized: split by source proxy ---
print("\n" + "=" * 70)
print("2. normalized_foods_vi: R² before/after filtering large residuals")
print("=" * 70)
df = pd.read_csv(f"{DATA}/normalized_foods_vi.csv", low_memory=False)
df["src"] = np.where(df["nutriscore_grade"].notna(), "OFF_proxy", "USDA_proxy")
df = df.dropna(subset=["calories", "protein_g", "fat_g", "carbs_g"]).copy()
df["atwater"] = 4*df["protein_g"] + 9*df["fat_g"] + 4*df["carbs_g"]
df["absdiff"] = (df["calories"] - df["atwater"]).abs()

def fit(sub, label):
    X = sub[["protein_g","fat_g","carbs_g"]].values
    y = sub["calories"].values
    if len(sub) < 50: return None
    Xt, Xv, yt, yv = train_test_split(X, y, test_size=0.2, random_state=RNG)
    m = LinearRegression().fit(Xt, yt)
    p = m.predict(Xv)
    return {
        "label": label, "n": len(sub),
        "R2": r2_score(yv, p), "MAE": mean_absolute_error(yv, p),
        "P": m.coef_[0], "F": m.coef_[1], "C": m.coef_[2],
    }

results = []
for label, sub in [
    ("Toàn bộ",               df),
    ("USDA proxy (all)",      df[df["src"]=="USDA_proxy"]),
    ("USDA proxy, |diff|<=100", df[(df["src"]=="USDA_proxy") & (df["absdiff"]<=100)]),
    ("USDA proxy, |diff|<=50",  df[(df["src"]=="USDA_proxy") & (df["absdiff"]<=50)]),
    ("OFF proxy (all)",       df[df["src"]=="OFF_proxy"]),
    ("OFF proxy, |diff|<=100",df[(df["src"]=="OFF_proxy") & (df["absdiff"]<=100)]),
]:
    r = fit(sub, label)
    if r:
        results.append(r)
        print(f"  {r['label']:28s} n={r['n']:6,}  R²={r['R2']:.4f}  MAE={r['MAE']:6.2f}  P/F/C={r['P']:.2f}/{r['F']:.2f}/{r['C']:.2f}")

# --- 3. Outlier breakdown in USDA ---
print("\n" + "=" * 70)
print("3. USDA proxy: distribution of |residual| from Atwater")
print("=" * 70)
usda = df[df["src"]=="USDA_proxy"]
print(f"  n = {len(usda):,}")
for t in [5, 10, 25, 50, 100, 200]:
    pct = (usda["absdiff"] <= t).mean()*100
    print(f"  |diff| <= {t:3d} kcal: {pct:5.1f}%")

# Save to JSON
import json
with open("/tmp/atwater_check.json", "w") as f:
    json.dump({
        "off_raw": {
            "n": len(off),
            "median_abs_diff": float(off["diff"].abs().median()),
            "pct_within_5": float((off["diff"].abs()<=5).mean()*100),
            "pct_within_20": float((off["diff"].abs()<=20).mean()*100),
            "pct_within_50": float((off["diff"].abs()<=50).mean()*100),
            "pct_over_100": float((off["diff"].abs()>100).mean()*100),
        },
        "regression_results": [
            {k: (float(v) if isinstance(v, (int,float,np.floating)) else v) for k,v in r.items()}
            for r in results
        ],
        "usda_pct_within_100": float((usda["absdiff"]<=100).mean()*100),
        "usda_pct_within_50":  float((usda["absdiff"]<=50).mean()*100),
    }, f, indent=2)
print("\n  Saved to /tmp/atwater_check.json")
