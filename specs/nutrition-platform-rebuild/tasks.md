# Task List — Nutrition Platform v2.0

Mỗi task đủ nhỏ để implement và test độc lập. Thứ tự = thứ tự thực hiện.

---

## BLOCK A — ML Worker Core Fix (P1)

### TASK-A1: Tách state.foods_df và state.kmeans_foods_df
**File:** `ml-worker/app/core/state.py`, `ml-worker/app/services/ai_engine.py`

**Acceptance Criteria:**
- [ ] `AppState` có thêm field `kmeans_foods_df: pd.DataFrame | None`
- [ ] `_train_kmeans_lr()` gán cluster_id vào subset, lưu vào `state.kmeans_foods_df`, không overwrite `state.foods_df`
- [ ] `state.foods_df` chứa toàn bộ foods từ DB (không dropna)
- [ ] `healthy_recommend()` dùng `state.foods_df` (full), filter `calories.notna() & health_score.notna()`
- [ ] `smart_safe_swap()` dùng `state.kmeans_foods_df` (subset có cluster_id)
- [ ] KMeans fail/skip không làm `state.foods_df` bị None

---

### TASK-A2: Smart Swap — food_id param + match ranking
**File:** `ml-worker/app/services/recommender.py`, `ml-worker/app/api/recommendations.py`

**Acceptance Criteria:**
- [ ] `smart_safe_swap()` nhận thêm param `food_id: int | None = None`
- [ ] Nếu `food_id` có, lookup exact row từ `state.kmeans_foods_df` bằng `df[df["id"] == food_id]`
- [ ] Nếu chỉ có `food_name`, ranking match: exact (food_name hoặc food_name_vi) > prefix > substring
- [ ] `match_confidence` trả về `"exact"`, `"prefix"`, hoặc `"substring"`
- [ ] Response có `match_confidence` field

---

### TASK-A3: Smart Swap — Scoring formula + sorted candidates
**File:** `ml-worker/app/services/recommender.py`

**Acceptance Criteria:**
- [ ] Mỗi candidate được tính `score` theo công thức trong architecture.md §4.3
- [ ] Candidates được sort theo `score` giảm dần trước khi lấy `top_k`
- [ ] `blocked_unsafe_count` đếm đúng: duyệt hết candidate pool, không dừng sớm
- [ ] `total_candidates_checked` được trả trong response
- [ ] Mỗi candidate có: `food_id`, `food_name`, `calories`, `protein_g`, `fat_g`, `health_score`, `nutriscore_grade`, `score`, `reason_tags`, `nutrition_delta`
- [ ] `reason_tags` là list string từ: `["same_cluster", "similar_calories", "higher_health_score", "same_category", "same_food_type"]`
- [ ] `nutrition_delta` là dict `{calories, protein_g, fat_g, carbs_g}` (candidate - target)

---

### TASK-A4: ML Worker — Typed schemas
**File:** `ml-worker/app/schemas/common.py`

**Acceptance Criteria:**
- [ ] `FoodCandidateOut` Pydantic model với tất cả fields từ TASK-A3
- [ ] `NutritionDelta` Pydantic model
- [ ] `SwapOriginalOut` Pydantic model
- [ ] `SwapResultOut` Pydantic model dùng `FoodCandidateOut`
- [ ] `HealthyRecommendOut` Pydantic model
- [ ] API endpoint `GET /recommendations/swap` dùng `SwapResultOut` làm response_model
- [ ] API endpoint `GET /recommendations/healthy` dùng `HealthyRecommendOut`

---

## BLOCK B — Backend Fix (P1)

### TASK-B1: Backend — Thêm food_id param vào swap endpoint
**File:** `backend/app/api/v1/recommendations.py`

**Acceptance Criteria:**
- [ ] `GET /recommendations/swap` nhận thêm `food_id: int | None = Query(None)`
- [ ] Nếu `food_id` có, lookup `food_name` từ DB (foods table) trước khi gọi ml-worker
- [ ] Truyền `food_id` sang `MLClient.smart_swap()`
- [ ] Nếu food_id không tồn tại → 404 với message rõ ràng

---

### TASK-B2: Backend MLClient — Thêm food_id vào smart_swap call
**File:** `backend/app/services/ml_client.py`

**Acceptance Criteria:**
- [ ] `smart_swap()` nhận thêm `food_id: int | None = None`
- [ ] Forward `food_id` sang ml-worker trong query params (nếu không None)
- [ ] `SwapResult` schema trong `backend/app/schemas/ml_response.py` cập nhật thêm fields mới (match_confidence, score, reason_tags, nutrition_delta)

---

### TASK-B3: Backend — Error categorization cho recommendations
**File:** `backend/app/api/v1/recommendations.py`

**Acceptance Criteria:**
- [ ] Khi ml-worker offline: 503 + `"ML Worker đang khởi động. Vui lòng thử lại sau."`
- [ ] Message rõ ràng hơn hiện tại `"ML Worker chưa train hoặc đang offline"`
- [ ] Frontend có thể phân biệt lỗi qua message (không cần code mới ở frontend)

---

## BLOCK C — Frontend Fix (P1)

### TASK-C1: Recommend page — Error/empty states + input validation
**File:** `frontend/app/(user)/recommend/page.tsx`

**Acceptance Criteria:**
- [ ] `swapError: string | null` state — hiện khi API throw
- [ ] `healthyError: string | null` state — hiện khi API throw
- [ ] Validate `swapQuery.trim().length > 0` trước khi gọi swap; nếu rỗng hiện inline hint
- [ ] Validate `Number.isFinite(maxCal) && maxCal > 0` trước khi gọi healthy; nếu invalid hiện inline hint
- [ ] `maxCal` input kiểu `number` không cho phép NaN (min=50, max=2000)
- [ ] Khi `swapResult?.candidates.length === 0`, hiện message: `"Không tìm thấy món thay thế an toàn."`
- [ ] Khi `healthyResult?.recommendations.length === 0`, hiện `healthyResult.reason`
- [ ] Khi có error, hiện card màu đỏ/amber với message từ ApiError
- [ ] Loading state đã có, kiểm tra không bị mất
- [ ] Xóa hardcode default `"chicken"` → empty string hoặc placeholder text

### TASK-C2: Discover page — Đồng bộ với recommend page
**File:** `frontend/app/(user)/discover/page.tsx`

**Acceptance Criteria:**
- [ ] Áp dụng cùng error/empty state pattern như TASK-C1
- [ ] Không duplicate logic — extract shared `useSwapRecommend()` hook hoặc shared component nếu có >2 dùng chung

### TASK-C3: Hiển thị reason_tags và nutrition_delta
**File:** `frontend/app/(user)/recommend/page.tsx`, `frontend/app/(user)/discover/page.tsx`

**Acceptance Criteria:**
- [ ] Hiển thị `reason_tags` dưới dạng badges nhỏ dưới tên món
- [ ] Hiển thị `nutrition_delta` với dấu +/- màu xanh/đỏ
- [ ] Map reason_tag tiếng Anh → nhãn tiếng Việt (ví dụ: `same_category` → `"Cùng nhóm thực phẩm"`)

---

## BLOCK D — ML Worker — Persist cluster_id (P2)

### TASK-D1: Persist cluster_id về DB sau train
**File:** `ml-worker/app/services/ai_engine.py`, `ml-worker/app/core/database.py`

**Acceptance Criteria:**
- [ ] Sau KMeans train xong, `_train_kmeans_lr()` chạy bulk update `UPDATE foods SET cluster_id = ? WHERE id = ?`
- [ ] Dùng executemany hoặc bulk update qua SQLAlchemy
- [ ] Nếu bulk update fail, log warning nhưng không fail train pipeline
- [ ] `foods.cluster_id` trong DB phản ánh cluster hiện tại

---

## BLOCK E — Tests (P3)

### TASK-E1: Unit tests ML Worker recommender
**File mới:** `ml-worker/tests/test_recommender.py`

**Acceptance Criteria:**
- [ ] Test `smart_safe_swap` với `food_id` exact match → trả đúng món gốc
- [ ] Test `smart_safe_swap` với `food_name` → match ranking hoạt động
- [ ] Test allergen filter: candidate có allergen conflict bị loại
- [ ] Test `healthy_recommend`: không bỏ sót food có health_score nhưng thiếu một macro
- [ ] Test empty result khi toàn bộ candidates bị allergen block → trả `reason`
- [ ] Test scoring: candidate cùng category có score cao hơn candidate khác category

### TASK-E2: Integration tests Backend recommendations
**File:** `backend/tests/test_recommendations.py` (thêm vào file hiện có nếu có, hoặc tạo mới)

**Acceptance Criteria:**
- [ ] Mock MLClient, kiểm tra allergies được lấy từ profile và forward đúng
- [ ] Test 503 khi MLClient trả None → response message rõ ràng
- [ ] Test food_id param → lookup food_name đúng trước khi gọi MLClient

---

## BLOCK F — Documentation (P3)

### TASK-F1: Cập nhật CLAUDE.md
**Acceptance Criteria:**
- [ ] Phần "Architecture Layers" cập nhật: Layer 3 = ✅ Done
- [ ] Thêm phần "SDD Workflow": Idea → Spec → Plan → Tasks → Implement → Validate
- [ ] Thêm link tới `specs/nutrition-platform-rebuild/`

### TASK-F2: Cập nhật README.md
**Acceptance Criteria:**
- [ ] Hướng dẫn `docker compose up -d` chạy được từng bước
- [ ] Có section "Recommendation System" mô tả đúng thuật toán (content-based + KMeans)
- [ ] Có section "Academic foundation" liệt kê tài liệu CSDL và RS đã áp dụng
