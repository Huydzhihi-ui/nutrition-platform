# Implementation Plan — Nutrition Platform v2.0

**Nguyên tắc:** Giữ những gì đang chạy tốt. Refactor chỉ những gì sai về logic. Không phá auth.

---

## 1. Giữ nguyên (Keep)

| Component | Lý do |
|-----------|-------|
| `backend/app/models/*` | Schema đúng, đã có Alembic history. Chỉ thêm index nếu thiếu. |
| `backend/app/services/medical_engine.py` | BMR/TDEE/target đúng, centralized. |
| `backend/app/core/` (config, database, security, deps) | Foundation vững, không cần đụng. |
| `backend/app/api/v1/auth.py` | Auth đang hoạt động, không phá. |
| `backend/app/api/v1/foods.py` | Food search đang ổn. |
| `backend/app/api/v1/meals.py` | Meal log + dashboard đang hoạt động. |
| `frontend/lib/auth-store.ts` | Zustand store ổn. |
| `frontend/lib/api.ts` | Typed client ổn, chỉ thêm fields mới. |
| `docker-compose.yml` | Stack đang chạy, không đụng. |
| `ml-worker/app/services/chatbot.py` | Gemini integration ổn. |
| `ml-worker/app/core/allergens.py` | Logic allergen đúng và centralized. |

---

## 2. Refactor (Sửa — không viết lại)

### 2A. ML Worker — Tách state foods_df/kmeans_foods_df [P1]

**File:** `ml-worker/app/core/state.py`, `ml-worker/app/services/ai_engine.py`

**Vấn đề:** `state.foods_df` hiện tại chỉ chứa subset có đủ KMeans features (dropna). Healthy recommendation bị ảnh hưởng khi food thiếu một macro.

**Thay đổi:**
- `state.foods_df`: full DataFrame (tất cả foods từ DB)
- `state.kmeans_foods_df`: subset dropna(KMEANS_FEATURES) + cluster_id (chỉ dùng cho Smart Swap)
- `ai_engine._train_kmeans_lr()`: gán cluster vào subset, persist về `state.kmeans_foods_df`; giữ full df vào `state.foods_df`

### 2B. ML Worker — Smart Swap scoring [P1]

**File:** `ml-worker/app/services/recommender.py`

**Vấn đề:** Smart Swap lấy match đầu tiên theo substring và không sort candidates.

**Thay đổi:**
- Thêm `food_id` optional: nếu có, lookup exact row; nếu không, dùng ranking text (exact > prefix > substring)
- Thêm scoring formula (xem architecture.md §4.3)
- Sort candidates theo score trước khi lấy top_k
- Đếm đúng `blocked_unsafe_count` và `total_candidates_checked`
- Response thêm `reason_tags`, `nutrition_delta`, `score`, `match_confidence`

### 2C. Backend — Phân loại lỗi MLClient [P2]

**File:** `backend/app/services/ml_client.py`, `backend/app/api/v1/recommendations.py`

**Vấn đề:** Mọi lỗi (offline, schema mismatch, timeout) đều trả cùng 503.

**Thay đổi:**
- `_call_ml()` trả `(data | None, error_category: str | None)` thay vì chỉ `data | None`
- Categories: `not_ready`, `timeout`, `upstream_error`, `invalid_schema`
- Backend recommendation endpoints map error_category → HTTP status code phù hợp + message rõ ràng

### 2D. Backend — Thêm food_id param cho swap [P1]

**File:** `backend/app/api/v1/recommendations.py`

**Thay đổi:**
- Thêm `food_id: int | None = None` param
- Forward sang ml-worker

### 2E. Frontend — Error/empty states [P1]

**Files:** `frontend/app/(user)/recommend/page.tsx`, `frontend/app/(user)/discover/page.tsx`

**Vấn đề:** Không có error state riêng; maxCal NaN không được validate.

**Thay đổi:**
- Thêm `swapError: string | null` state
- Thêm `healthyError: string | null` state
- Validate `swapQuery.trim().length > 0` trước khi gọi API
- Validate `Number.isFinite(maxCal) && maxCal > 0`
- Hiển thị `reason` khi `recommendations` rỗng
- Hiển thị error card khi API fail

### 2F. ML Worker — Schema typed [P2]

**File:** `ml-worker/app/schemas/common.py`

**Thay đổi:**
- Định nghĩa `FoodCandidateOut`, `SwapOriginalOut`, `SwapResultOut`, `HealthyResultOut` dùng Pydantic
- Thay thế `list[dict]` bằng typed models

---

## 3. Thêm mới (Add)

### 3A. ML Worker — Persist cluster_id về DB sau train [P2]

**File:** `ml-worker/app/services/ai_engine.py`

**Thêm:** Sau khi KMeans train xong, bulk update `foods.cluster_id` theo `id`. Giúp admin xem cluster thực tế trong DB, và Smart Swap không mất state sau restart (có thể dùng DB thay vì retrain ngay).

### 3B. Backend — Swap nhận food_id, lookup name [P1]

**File:** `backend/app/api/v1/recommendations.py`

**Thêm:** Nếu có `food_id`, lookup `food_name` từ DB trước khi gọi ml-worker (ml-worker search theo food_name).

### 3C. Tests — ML Worker recommender [P3]

**File mới:** `ml-worker/tests/test_recommender.py`

**Nội dung:**
- Test smart_swap với food_id exact match
- Test allergen filter loại đúng candidate
- Test healthy_recommend không bỏ sót food có health_score nhưng thiếu một macro
- Test empty result khi toàn bộ bị allergen block

### 3D. Tests — Backend recommendations integration [P3]

**File mới:** `backend/tests/test_recommendations.py`

**Nội dung:**
- Mock MLClient, kiểm tra allergies được forward đúng từ profile
- Test 503 khi ML offline → message rõ ràng

---

## 4. Xóa (Remove)

| Item | Lý do |
|------|-------|
| `foods.cluster_id` stale DB value | Nếu không implement §3A, thì document rõ đây là nullable/stale. Không xóa cột (cần Alembic). |
| Hardcoded `"chicken"` default trong recommend page | Thay bằng empty input |

---

## 5. Migrations cần thêm

| Migration | Nội dung | Priority |
|-----------|---------|----------|
| Không cần migration mới | Schema đã đúng. Chỉ code layer thay đổi. | — |
| Optional: thêm index `ix_meal_logs_user_date` | Nếu chưa có (check Alembic history) | P3 |

---

## 6. Rủi ro và Giảm thiểu

| Rủi ro | Xác suất | Tác động | Giảm thiểu |
|--------|---------|---------|------------|
| `state.foods_df` quá lớn, OOM | Thấp (USDA ~8k foods) | Trung bình | Kiểm tra kích thước df khi load |
| Smart Swap score formula không đúng macro scale | Trung bình | Thấp (demo) | Có StandardScaler từ KMeans training |
| Breaking change API → frontend broken | Trung bình | Cao | Backward compatible: thêm field, không xóa field cũ |
| KMeans persist cluster_id → race condition | Thấp | Trung bình | Chạy bulk update trong một transaction |

---

## 7. Thứ tự thực hiện (từ cao đến thấp priority)

```
P1 (Implement ngay):
  1. Tách foods_df / kmeans_foods_df trong ml-worker
  2. Smart Swap: food_id param + ranking match text + scoring + response fields
  3. Frontend: error/empty states + input validation cho recommend pages
  4. Backend: food_id param forwarding

P2 (Sau P1):
  5. MLClient error categorization
  6. ML Worker typed schemas
  7. Persist cluster_id về DB sau train

P3 (Nếu còn thời gian):
  8. Unit tests cho recommender
  9. Integration tests cho backend recommendations
  10. Cập nhật README và CLAUDE.md
```

---

## Future Features — UI Policy

Các tính năng trong `roadmap.md` chưa được implement. Chúng được hiển thị trên frontend **chỉ ở trạng thái disabled**:

- Component: `frontend/components/future-feature-card.tsx`
- Style: opacity thấp, grayscale, không clickable, badge "Đang phát triển"
- **Nghiêm cấm:** Giả vờ các tính năng này đã hoạt động hoặc gọi API placeholder

Vị trí hiển thị:
| Trang | Tính năng hiển thị |
|---|---|
| `/recommend` và `/discover` | Collaborative Filtering, Thực đơn tuần, Giỏ đi chợ |
| `/dashboard` | Dự báo cân nặng, Cảnh báo lệch mục tiêu, Báo cáo PDF |
| `/meals` | Nhận diện từ ảnh, Quét mã vạch, Nhập giọng nói |
| `/chat` | Chat theo bệnh lý, Trích dẫn nguồn |
| `/admin/ml` | Model Monitoring, A/B Testing, Data Quality |
