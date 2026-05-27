# Benchmark Notebooks — Minh chứng tái lập

Thư mục này chứa script tái lập cho phần thí nghiệm bổ sung của Mục 4.3.6 trong báo cáo đồ án.

## Các file

| File | Mục đích |
|---|---|
| `benchmark_classifiers_and_kmeans.py` | Phiên bản 1: 5-fold benchmark cho NutriScore + Category + KMeans k=4..12 |
| `benchmark_results.json` | Kết quả raw của phiên bản 1 (per-fold scores + Wilcoxon) |
| `atwater_consistency_check.py` | Kiểm tra circularity Atwater trong OFF + lọc USDA residual ≤ 100 |
| `atwater_check_results.json` | Kết quả kiểm tra Atwater — bằng chứng circularity của OFF |
| `repeated_cv_and_kmeans_swap_eval.py` | Phiên bản cuối: **10×5-fold repeated CV** + Smart Safe Swap task-level k=5 vs k=8 |
| `repeated_cv_and_kmeans_results.json` | Kết quả raw 10×5 CV (50 paired obs/model) + Wilcoxon p < 0.001 |

## Cách chạy

```bash
pip install pandas numpy scikit-learn xgboost lightgbm scipy
# Mỗi file chạy độc lập, kết quả ghi ra /tmp/*.json
python3 atwater_consistency_check.py
python3 repeated_cv_and_kmeans_swap_eval.py
```

## Đảm bảo tái lập

- `random_state=42` cho mọi mô hình, train/test split, KMeans
- `StratifiedKFold(n_splits=5, shuffle=True, random_state=42 + repeat)` cho mỗi repeat — fold splits CỐ ĐỊNH dùng chung cho mọi mô hình trong cùng fold để cho phép paired statistical test
- Toàn bộ preprocessing (StandardScaler) đặt trong `sklearn.Pipeline` và fit RIÊNG trong từng training fold → chống data leakage
- Hyperparameter ghi rõ trong code (RF: n_estimators=300, min_samples_leaf=2; XGBoost: n_estimators=300, max_depth=6, lr=0.1; LightGBM: tương tự XGBoost; MLP: hidden=(128,64), max_iter=300, early_stopping=True)

## Kết quả chính

### Phân tích nhất quán Atwater (atwater_consistency_check.py)
- OFF: 51.4% dòng có |energy - (4P+9F+4C)| ≤ 5 kcal, 90.0% ≤ 20 kcal
  → Bằng chứng OFF `energy_kcal` được tính từ macros (circularity)
- USDA all: R² = 0.40
- USDA sau lọc |diff| ≤ 100 kcal (89.1% dòng): R² = 0.9938, hệ số P/F/C ≈ 3.93/8.74/3.88
  → USDA cũng tuân thủ Atwater ở phần lớn dòng; ~10% outlier kéo R² xuống

### 10×5-fold repeated CV — NutriScore (n=2,850)
| Mô hình | F1-w mean ± 95% CI |
|---|---|
| Majority | 0.1083 ± 0.0000 |
| LogReg | 0.5170 ± 0.0060 |
| RF | 0.7759 ± 0.0039 |
| XGBoost | 0.7808 ± 0.0040 |
| LightGBM | **0.7860 ± 0.0035** (best) |
| MLP | 0.7371 ± 0.0071 |

Wilcoxon paired: RF/XGB/LGB vs MLP all p < 1e-13.

### 10×5-fold repeated CV — Food Category (n=32,652)
| Mô hình | F1-w mean ± 95% CI |
|---|---|
| Majority | 0.1899 ± 0.0000 |
| LogReg | 0.2800 ± 0.0012 |
| RF | **0.7084 ± 0.0015** (best) |
| XGBoost | 0.6997 ± 0.0014 |
| LightGBM | 0.6874 ± 0.0013 |
| MLP | 0.5904 ± 0.0037 |

Wilcoxon paired: RF/XGB/LGB vs MLP all p ≈ 1.78e-15.

### Smart Safe Swap task-level — k=5 vs k=8
| Metric | k=5 | k=8 |
|---|---|---|
| P(≥3 same-cluster candidates) | 1.0000 | 1.0000 |
| Safe rate (≥3 sau allergen filter) | 1.0000 | 1.0000 |
| Mean macro distance (z-space) | 0.0555 | 0.0553 |
| Mean health_score Δ | -0.1714 | -0.1251 |

→ k=5 và k=8 gần như tương đương trên task swap; k=5 nên được ưu tiên vì tối ưu toán học (Silhouette).

## Hạn chế đã thừa nhận trong báo cáo

1. Hyperparameter dùng mặc định/kinh nghiệm; chưa có grid search hay Bayesian optimization
2. Source proxy dựa trên `nutriscore_grade` (có → OFF, không → USDA) — không phải nhãn nguồn thực sự
3. Atwater circularity của OFF là cảnh báo phương pháp, không phải bằng chứng OFF "sạch"
4. Silhouette KMeans tính trên sample n=5,000 (do O(n²) trên 34K mẫu)
