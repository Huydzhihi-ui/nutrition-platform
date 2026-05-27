# Nutrition Platform — Architecture Document

**Phiên bản:** 2.0  
**Tài liệu tham chiếu:** CSDL_Chap1_2.pdf, CSDL_Chap3.pdf, pth.pdf, SQL.pdf, RS_Quan.docx

---

## 1. Relational Data Model

### 1.1 Danh sách thực thể (Entity Set)

Theo mô hình thực thể - quan hệ (ER Model, Chap 1-2 CSDL):

| Bảng | Khóa chính | Mô tả |
|------|-----------|-------|
| `users` | `id` (INT, serial) | Tài khoản đăng nhập |
| `user_profiles` | `id` (INT) | Hồ sơ sức khỏe, 1-1 với users |
| `foods` | `id` (INT) | Thư viện thực phẩm chuẩn (USDA + OFF) |
| `custom_foods` | `id` (INT) | Thực phẩm do user tạo |
| `meal_logs` | `id` (INT) | Nhật ký bữa ăn |
| `daily_goals` | `id` (INT) | Mục tiêu calo theo ngày |
| `weight_logs` | `id` (INT) | Lịch sử cân nặng |
| `fasting_logs` | `id` (INT) | Lịch sử nhịn ăn gián đoạn |
| `recipes` | `id` (INT) | Công thức nấu ăn của user |
| `recipe_ingredients` | `id` (INT) | Nguyên liệu trong công thức |
| `chat_sessions` | `id` (INT) | Phiên chat |
| `chat_messages` | `id` (INT) | Tin nhắn trong phiên chat |
| `password_resets` | `id` (INT) | Token đặt lại mật khẩu |

### 1.2 Quan hệ và Cardinality

```
users (1) ──────────── (0..1) user_profiles       [1:1, CASCADE DELETE]
users (1) ──────────── (0..N) meal_logs            [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) custom_foods         [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) daily_goals          [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) weight_logs          [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) fasting_logs         [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) recipes              [1:N, CASCADE DELETE]
users (1) ──────────── (0..N) chat_sessions        [1:N, CASCADE DELETE]
recipes (1) ─────────── (0..N) recipe_ingredients  [1:N, CASCADE DELETE]
chat_sessions (1) ───── (0..N) chat_messages       [1:N, CASCADE DELETE]
foods (1) ──────────── (0..N) meal_logs            [1:N, SET NULL on delete]
foods (1) ──────────── (0..N) recipe_ingredients   [1:N, SET NULL on delete]
custom_foods (1) ────── (0..N) meal_logs           [1:N, SET NULL on delete]
```

**Lý do chọn ON DELETE:**
- `CASCADE` cho profile/meals/chat: khi xóa user, toàn bộ dữ liệu cá nhân cũng phải xóa (GDPR-compliant).
- `SET NULL` cho `meal_logs.food_id`: food bị xóa không làm mất lịch sử bữa ăn — `food_name_snapshot` đảm bảo dữ liệu vẫn đọc được.

### 1.3 Foreign Keys

| Bảng con | Cột FK | Tham chiếu | ON DELETE |
|----------|--------|------------|-----------|
| `user_profiles` | `user_id` | `users.id` | CASCADE |
| `meal_logs` | `user_id` | `users.id` | CASCADE |
| `meal_logs` | `food_id` | `foods.id` | SET NULL |
| `meal_logs` | `custom_food_id` | `custom_foods.id` | SET NULL |
| `custom_foods` | `user_id` | `users.id` | CASCADE |
| `daily_goals` | `user_id` | `users.id` | CASCADE |
| `weight_logs` | `user_id` | `users.id` | CASCADE |
| `fasting_logs` | `user_id` | `users.id` | CASCADE |
| `recipes` | `user_id` | `users.id` | CASCADE |
| `recipe_ingredients` | `recipe_id` | `recipes.id` | CASCADE |
| `recipe_ingredients` | `food_id` | `foods.id` | SET NULL |
| `chat_sessions` | `user_id` | `users.id` | CASCADE |
| `chat_messages` | `session_id` | `chat_sessions.id` | CASCADE |

### 1.4 Constraints quan trọng

| Bảng | Constraint | Loại |
|------|-----------|------|
| `users` | `email` UNIQUE | Data integrity |
| `user_profiles` | `user_id` UNIQUE | 1-1 guarantee |
| `daily_goals` | `(user_id, date)` UNIQUE | No duplicate goals per day |
| `foods` | `food_id_hash` UNIQUE | Cross-source dedup |
| `custom_foods` | `food_id_hash` UNIQUE | Stable reference |
| `meal_logs` | CHECK: không null cả `food_id` lẫn `food_name_snapshot` | Luôn có tên hiển thị |

### 1.5 Index Strategy

```sql
-- Query patterns → Index design
-- "Lấy meal logs của user ngày X"
CREATE INDEX ix_meal_logs_user_date ON meal_logs(user_id, log_date);

-- "Tìm kiếm food theo tên" — GIN trigram cho ILIKE search
CREATE INDEX ix_foods_name_trgm ON foods USING gin(food_name gin_trgm_ops);

-- "Lấy chat messages của session"
CREATE INDEX ix_chat_messages_session ON chat_messages(session_id);

-- "Lấy weight logs của user"
CREATE INDEX ix_weight_logs_user ON weight_logs(user_id);

-- "Food theo cluster" (Smart Swap)
CREATE INDEX ix_foods_cluster ON foods(cluster_id);
```

---

## 2. Functional Dependencies & Normalization

### 2.1 Phân tích Functional Dependencies (FD)

Dựa trên tài liệu CSDL Chap 3 (pth.pdf):

**Bảng `users`:**
```
id → email, password_hash, full_name, role, is_active, provider, provider_id, avatar_url, created_at
email → id  (candidate key)
```

**Bảng `user_profiles`:**
```
id → user_id, weight_kg, height_cm, age, gender, activity_level, goal, bmr, tdee, target_cal, allergies, ...
user_id → id  (candidate key — 1-1 relationship)
{weight_kg, height_cm, age, gender} → bmr  (derived — tính bởi Mifflin-St Jeor)
{bmr, activity_level} → tdee  (derived)
{tdee, goal} → target_cal  (derived)
```

**Bảng `foods`:**
```
id → food_id_hash, food_name, food_name_vi, food_type, food_category, calories, protein_g, ..., allergens
food_id_hash → id  (candidate key)
```

**Bảng `meal_logs`:**
```
id → user_id, food_id, food_name_snapshot, meal_type, serving_grams, calories, protein_g, fat_g, net_carbs_g, log_date, logged_at
```

### 2.2 Kiểm tra Chuẩn hóa

**1NF:** Tất cả bảng đều đạt — giá trị nguyên tử. Ngoại lệ có chủ ý: `allergies` và `dietary_restrictions` dùng JSON array trong `user_profiles`. Lý do: danh sách allergen luôn được query/update nguyên vẹn (không filter từng allergen trong SQL), nên denormalize thành JSON là hợp lý.

**2NF:** Đạt — không có bảng nào có partial dependency. Mỗi non-key attribute phụ thuộc hoàn toàn vào khóa chính.

**3NF:** Hầu hết đạt. Ngoại lệ có chủ ý (xem 2.3):

### 2.3 Denormalization có chủ ý

| Trường | Bảng | FD vi phạm | Lý do chấp nhận |
|--------|------|-----------|----------------|
| `bmr`, `tdee`, `target_cal` | `user_profiles` | Phụ thuộc vào weight/height/age/gender/activity/goal | **Cache computed value** — tránh tính lại mỗi request. Được sync khi profile update. |
| `calories`, `protein_g`, `fat_g`, `net_carbs_g` | `meal_logs` | Có thể tính từ `food_id + serving_grams` | **Historical snapshot** — đảm bảo báo cáo lịch sử không thay đổi khi food data cập nhật. Đây là pattern chuẩn cho "immutable fact tables" trong data warehouse. |
| `total_calories`, `total_protein_g`, ... | `recipes` | Tính được từ `recipe_ingredients` | **Aggregate cache** — tránh JOIN + SUM mỗi khi hiển thị recipe list. Được recalc khi save recipe. |
| `food_name_snapshot` | `meal_logs` | Từ `food_id` → `foods.food_name` | **Tombstone protection** — food có thể bị xóa. |
| snapshot macros | `recipe_ingredients` | Từ `food_id + grams` → macros | **Historical consistency** — food nutrition có thể thay đổi. |

**Kết luận:** Tất cả denormalization đều có lý do rõ ràng về tính đúng đắn dữ liệu lịch sử hoặc performance, không phải denormalize tùy tiện.

---

## 3. Query Design

### 3.1 Dashboard Query Strategy

Dashboard cần tổng hợp dữ liệu theo kỳ (ngày/tuần/tháng/năm). Đây là phép **GROUP BY + aggregate** trên bảng `meal_logs`:

```sql
-- Tương đương đại số quan hệ:
-- σ(user_id=? AND log_date BETWEEN start AND end)(meal_logs)
-- → γ(log_date; SUM(calories), SUM(protein_g), SUM(fat_g), SUM(net_carbs_g), COUNT(id))

SELECT
    log_date,
    SUM(calories)   AS total_cal,
    SUM(protein_g)  AS total_protein,
    SUM(fat_g)      AS total_fat,
    SUM(net_carbs_g) AS total_carbs,
    COUNT(id)       AS log_count
FROM meal_logs
WHERE user_id = :user_id
  AND log_date BETWEEN :start_date AND :end_date
GROUP BY log_date
ORDER BY log_date;
```

**Tránh N+1:** Dashboard không load từng meal log riêng lẻ, mà aggregate trực tiếp trong SQL.

### 3.2 Food Search Query Strategy

```sql
-- Tìm kiếm text: dùng GIN trigram index
-- σ(food_name ILIKE '%query%' OR food_name_vi ILIKE '%query%')(foods)
-- → π(id, food_name, food_name_vi, calories, ..., allergens)(result)

SELECT id, food_name, food_name_vi, food_type, food_category,
       calories, protein_g, fat_g, carbs_g, nutriscore_grade, health_score,
       contains_gluten, contains_dairy, contains_nuts, contains_soy, contains_eggs, contains_fish
FROM foods
WHERE food_name ILIKE '%' || :q || '%'
   OR food_name_vi ILIKE '%' || :q || '%'
ORDER BY health_score DESC NULLS LAST
LIMIT :size OFFSET :offset;
```

**GIN index** trên `food_name` giúp ILIKE nhanh hơn seq scan.

### 3.3 Meal History Query Strategy

```sql
-- π(selected_columns)(σ(user_id=? ORDER BY logged_at DESC)(meal_logs))
-- Pagination bằng LIMIT/OFFSET

SELECT ml.*, f.food_name AS food_name_from_table
FROM meal_logs ml
LEFT JOIN foods f ON ml.food_id = f.id
WHERE ml.user_id = :user_id
ORDER BY ml.logged_at DESC
LIMIT :size OFFSET :offset;
```

**LEFT JOIN** vì `food_id` có thể NULL (Quick Add). `food_name_snapshot` đảm bảo luôn có tên.

### 3.4 Recommendation Data Access Strategy

ML Worker load dữ liệu từ Postgres **một lần khi train**, sau đó giữ trong RAM:

```python
# Training phase (async, one-time)
state.foods_df = pd.DataFrame(SELECT * FROM foods)  # full snapshot
state.kmeans_foods_df = state.foods_df.dropna(subset=KMEANS_FEATURES)  # KMeans subset

# Inference phase (in-memory, no DB)
# Smart Swap: query state.kmeans_foods_df
# Healthy:    query state.foods_df (full)
```

**Không có N+1 trong inference** — toàn bộ là DataFrame operations trong RAM.

---

## 4. Recommendation Method

### 4.1 Loại Recommender

**Phiên bản hiện tại: Content-Based Filtering + KMeans Clustering**

Lý do chọn (dựa trên RS_Quan.docx):
- **Collaborative Filtering** yêu cầu ma trận user-item rating (hàng trăm ngàn ratings). Hệ thống này chưa có đủ dữ liệu tương tác người dùng → không thể áp dụng CF hoặc Matrix Factorization.
- **Content-Based Filtering** phù hợp khi có feature phong phú về item (nutrition facts, health_score, allergens, category) mà không cần rating history.
- **KMeans Clustering** (8 clusters) nhóm các món ăn theo macro similarity → Smart Swap trong cùng cluster có macro gần nhau.

**Tuyên bố rõ ràng (không gọi là "AI thông minh" nếu chỉ là sort):**
- Smart Swap = Content-Based Filtering với KMeans neighborhood + scoring formula
- Healthy Recommendation = Filter + sort theo health_score (rule-based với allergen safety)

### 4.2 Input Features

| Feature | Dùng cho | Ghi chú |
|---------|---------|---------|
| `calories`, `protein_g`, `fat_g`, `carbs_g` | KMeans training, macro distance | Bắt buộc cho KMeans |
| `health_score` | Healthy sort, swap score | Từ OpenFoodFacts |
| `nutriscore_grade` | Swap score bonus | A-E scale |
| `food_category`, `food_type` | Swap category bonus | Cùng loại thức ăn |
| `contains_*` (6 allergen flags) | Hard filter | Từ OFF + USDA |
| `cluster_id` | Smart Swap candidate pool | Gán bởi KMeans |

### 4.3 Scoring Formula — Smart Swap

```
score_candidate =
    0.55 × macro_similarity(candidate, target)
  + 0.20 × category_bonus(candidate, target)
  + 0.15 × health_score_delta_normalized(candidate, target)
  + 0.10 × nutriscore_bonus(candidate, target)
```

**Chi tiết:**

```python
# macro_similarity: dựa trên Euclidean distance trên vector chuẩn hóa
vector = [calories, protein_g, fat_g, carbs_g]
distance = euclidean(scaler.transform([candidate]), scaler.transform([target]))
macro_similarity = 1 / (1 + distance)

# category_bonus
if candidate.food_category == target.food_category: bonus = 1.0
elif candidate.food_type == target.food_type: bonus = 0.5
else: bonus = 0.0

# health_score_delta_normalized (0..1)
delta = (candidate.health_score - target.health_score) / 100
health_score_delta = max(0, min(1, (delta + 1) / 2))  # normalize to [0,1]

# nutriscore_bonus: A=1.0, B=0.75, C=0.5, D=0.25, E=0.0, None=0.25
NUTRISCORE_MAP = {"A": 1.0, "B": 0.75, "C": 0.5, "D": 0.25, "E": 0.0}
nutriscore_bonus = NUTRISCORE_MAP.get(candidate.nutriscore_grade, 0.25)
```

**Allergen:** Hard filter trước khi score — candidate có conflict allergen bị loại hoàn toàn, không chỉ trừ điểm.

### 4.4 Response Fields

```python
{
    "found": True,
    "original": {"food_id": 123, "food_name": "...", "calories": 250.0},
    "match_confidence": "exact",  # exact | prefix | substring
    "blocked_unsafe_count": 2,
    "total_candidates_checked": 15,
    "candidates": [
        {
            "food_id": 456,
            "food_name": "...",
            "calories": 240.0,
            "protein_g": 30.0,
            "fat_g": 5.0,
            "health_score": 80,
            "score": 0.87,
            "reason_tags": ["same_cluster", "similar_calories", "higher_health_score", "same_category"],
            "nutrition_delta": {"calories": -10, "protein_g": +2, "fat_g": -1, "carbs_g": 0}
        }
    ]
}
```

### 4.5 Fallback khi ML Worker offline

```
Frontend → Backend /recommendations/swap
          → Backend lấy allergies từ profile
          → Backend gọi ML Worker
          → ML Worker offline → MLClient trả None
          → Backend trả 503 với message rõ ràng:
            {"detail": "ML Worker đang khởi động. Vui lòng thử lại sau 30 giây."}
          → Frontend hiển thị error card, không crash
```

### 4.6 Giới hạn của Phương pháp

| Giới hạn | Mô tả | Cải thiện tương lai |
|----------|-------|-------------------|
| Cold start item | Food mới không có cluster đến khi retrain | Trigger retrain sau bulk import |
| No personalization history | Healthy chỉ dùng allergen, không dùng meal history | Thêm "exclude_recent_days" hoặc CF khi có đủ data |
| KMeans restart | Cluster_id thay đổi mỗi lần retrain | Ghi `cluster_id` về DB sau train |
| Macro-only similarity | Bỏ qua texture, taste, cultural preference | SBERT embedding cho food description |

---

## 5. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Docker Compose Network                        │
│                                                                   │
│  ┌──────────┐     ┌──────────────┐     ┌───────────────────┐   │
│  │ Frontend │────▶│   Backend    │────▶│    PostgreSQL      │   │
│  │ Next.js  │     │   FastAPI    │     │  (WAL logical)    │   │
│  │ :3000    │     │   :8000      │     │    :5432          │   │
│  └──────────┘     └──────┬───────┘     └────────┬──────────┘   │
│                          │                        │               │
│                    ┌─────▼──────┐                │               │
│                    │ ML Worker  │       ┌─────────▼──────────┐  │
│                    │ FastAPI    │       │   Debezium CDC     │  │
│                    │ :8001      │       │   (Kafka Connect)  │  │
│                    └─────┬──────┘       │   :8083            │  │
│                          │               └────────┬───────────┘  │
│                    ┌─────▼──────┐                │               │
│                    │   Gemini   │     ┌──────────▼──────────┐   │
│                    │ (external) │     │  Kafka + ZooKeeper  │   │
│                    └────────────┘     │  :9092              │   │
│                                       └─────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Data flow CDC:**
```
User updates meal_log
→ PostgreSQL WAL entry
→ Debezium captures change
→ Publishes to Kafka topic `nutrition.public.meal_logs`
→ ML Worker subscribes, can update in-memory state
→ Backend CDC consumer can react (e.g., invalidate cache)
```

---

## 6. API Contract (Backend ↔ Frontend)

### Stable endpoints (không thay đổi giữa phiên bản)

| Method | Path | Response |
|--------|------|----------|
| POST | `/api/v1/auth/login` | `{access_token, refresh_token}` |
| GET | `/api/v1/users/me/profile` | `ProfileOut` |
| PUT | `/api/v1/users/me/profile` | `ProfileOut` |
| GET | `/api/v1/foods?q=&page=&size=` | `FoodSearchResponse` |
| POST | `/api/v1/meals` | `MealLogOut` |
| GET | `/api/v1/meals/dashboard/range?period=` | `TimeRangeDashboard` |
| GET | `/api/v1/recommendations/swap?food_name=&food_id=&top_k=` | `SwapResult` |
| GET | `/api/v1/recommendations/healthy?max_cal=&top_k=` | `HealthyResult` |
| POST | `/api/v1/chat/sessions/{id}/ask` | `ChatAskOut` |

### Breaking changes trong v2.0

| Endpoint | Thay đổi | Lý do |
|----------|---------|-------|
| `GET /recommendations/swap` | Thêm `food_id` optional param | Smart Swap chính xác hơn |
| `SwapResult` schema | Thêm `reason_tags`, `nutrition_delta`, `score`, `match_confidence` | Transparency |
| `HealthyResult` schema | Thêm `reason` field khi empty | UX |
| Backend error response | Phân loại lỗi rõ hơn (not_ready vs upstream_error) | Debugging |
