# Validation Checklist — Nutrition Platform v2.0

Chạy checklist này sau mỗi lần implement để xác nhận đúng spec.

---

## V1. Database Integrity

| # | Kiểm tra | Lệnh | Kết quả mong đợi |
|---|---------|------|-----------------|
| V1-1 | Migration chạy được | `docker compose exec backend alembic upgrade head` | Exit 0, không error |
| V1-2 | Unique constraint `users.email` | `INSERT users với email trùng` | PostgreSQL ERROR 23505 |
| V1-3 | Unique constraint `user_profiles.user_id` | `INSERT user_profiles với user_id trùng` | PostgreSQL ERROR 23505 |
| V1-4 | FK cascade: xóa user → profile xóa | `DELETE users WHERE id=X; SELECT * FROM user_profiles WHERE user_id=X` | 0 rows |
| V1-5 | FK cascade: xóa user → meal_logs xóa | `DELETE users WHERE id=X; SELECT COUNT(*) FROM meal_logs WHERE user_id=X` | 0 |
| V1-6 | FK SET NULL: xóa food → meal_log giữ, food_id=NULL | `DELETE foods WHERE id=X; SELECT food_id, food_name_snapshot FROM meal_logs WHERE food_id=X` | food_id=NULL, food_name_snapshot vẫn có |
| V1-7 | Không có orphan records | `SELECT * FROM user_profiles WHERE user_id NOT IN (SELECT id FROM users)` | 0 rows |
| V1-8 | DailyGoal unique per user per date | `INSERT daily_goals (user_id=1, date='2026-01-01') hai lần` | Lần 2 ERROR 23505 |

---

## V2. Business Logic

| # | Kiểm tra | Cách test | Kết quả mong đợi |
|---|---------|----------|-----------------|
| V2-1 | BMR tính đúng (nam) | `medical_engine.calculate_bmr(70, 175, 25, "nam")` | 1648.75 |
| V2-2 | BMR tính đúng (nữ) | `medical_engine.calculate_bmr(60, 165, 30, "nu")` | 1296.0 |
| V2-3 | TDEE tính đúng | `calculate_tdee(1648.75, "light")` | 1648.75 × 1.375 = 2267.0 |
| V2-4 | Target (lose) | `calculate_target_cal(2267.0, "lose")` | 1767.0 |
| V2-5 | Profile save → BMR/TDEE/target_cal được persist vào DB | PUT /users/me/profile, GET profile | bmr/tdee/target_cal không null |
| V2-6 | Dashboard aggregate đúng | Log 2 bữa (200cal + 300cal), GET dashboard | consumed_cal = 500 |

---

## V3. Recommendation

| # | Kiểm tra | Cách test | Kết quả mong đợi |
|---|---------|----------|-----------------|
| V3-1 | Recommendation không trả món chứa allergen | User có `allergies=["contains_gluten"]`, gọi swap/healthy | Không có món nào `contains_gluten=True` trong candidates |
| V3-2 | Smart Swap có reason_tags | Gọi GET /recommendations/swap?food_name=chicken | candidates[0] có `reason_tags: [...]` |
| V3-3 | Smart Swap có nutrition_delta | Như V3-2 | candidates[0] có `nutrition_delta: {calories, protein_g, fat_g, carbs_g}` |
| V3-4 | Smart Swap có score | Như V3-2 | candidates[0] có `score: float` |
| V3-5 | Smart Swap với food_id | Gọi GET /recommendations/swap?food_id=123 | `match_confidence: "exact"` |
| V3-6 | Healthy không phụ thuộc KMeans | Food có health_score nhưng thiếu protein_g → vẫn xuất hiện trong healthy | Có trong recommendations |
| V3-7 | Healthy empty state có reason | Gọi healthy với max_cal=1 (không có món nào dưới 1 cal) | `reason` field không null/empty |
| V3-8 | ML Worker offline → 503 rõ ràng | Stop ml-worker container, gọi swap | 503 với message tiếng Việt |
| V3-9 | `blocked_unsafe_count` chính xác | Tạo user có allergen, gọi swap | blocked_unsafe_count = đúng số lượng thực sự bị loại |
| V3-10 | Candidates sort đúng | Gọi swap → kiểm tra score candidates[0] ≥ candidates[1] | True |

---

## V4. Frontend UX

| # | Kiểm tra | Thao tác | Kết quả mong đợi |
|---|---------|---------|-----------------|
| V4-1 | Recommend page — empty input validation | Xóa ô tìm kiếm → click Tìm | Không gọi API; hiện hint "Nhập tên món" |
| V4-2 | Recommend page — invalid maxCal | Xóa số maxCal → click Lọc | Không gọi API; input highlight lỗi |
| V4-3 | Recommend page — API error | Dừng backend → click Tìm | Error card hiện, không crash |
| V4-4 | Recommend page — empty candidates | Gọi với allergen block tất cả | Hiện message "Không tìm thấy..." thay vì list rỗng |
| V4-5 | Dashboard — period switch | Click Tuần/Tháng/Năm | Loading state xuất hiện, data refresh |
| V4-6 | Dashboard — mobile | Resize xuống 375px | Không vỡ layout |
| V4-7 | Dashboard error state | Dừng backend → mở dashboard | Error message, không crash |
| V4-8 | reason_tags hiển thị | Gọi swap thành công | Badges màu xanh dưới tên món |
| V4-9 | nutrition_delta hiển thị | Như V4-8 | Delta calories/protein với dấu +/- |

---

## V5. API Contract

| # | Kiểm tra | Cách test | Kết quả mong đợi |
|---|---------|----------|-----------------|
| V5-1 | OpenAPI spec tự sinh | `curl http://localhost:8000/openapi.json` | JSON hợp lệ |
| V5-2 | `/api/v1/recommendations/swap` có `food_id` param | Xem OpenAPI | Parameter xuất hiện |
| V5-3 | SwapResult schema có `reason_tags`, `nutrition_delta`, `score` | Xem OpenAPI | Fields xuất hiện trong schema |
| V5-4 | TypeScript không có lỗi | `cd frontend && npm run build` | Exit 0 |
| V5-5 | `frontend/lib/api.ts` SwapResult khớp backend | So sánh fields | Không có field mismatch |

---

## V6. System Health

| # | Kiểm tra | Lệnh | Kết quả mong đợi |
|---|---------|------|-----------------|
| V6-1 | Toàn bộ services start | `docker compose up -d && docker compose ps` | All running |
| V6-2 | Backend healthy | `curl http://localhost:8000/health` | 200 OK |
| V6-3 | ML Worker train | POST /admin/train (admin token) | `is_trained: true` |
| V6-4 | Kafka topics | `docker compose exec kafka kafka-topics --list --bootstrap-server localhost:9092` | `nutrition.public.*` topics xuất hiện |
| V6-5 | Backend pytest | `docker compose exec backend pytest backend/tests/ -v` | Tất cả PASS hoặc ghi rõ SKIP lý do |
| V6-6 | Frontend TypeScript | `docker compose exec frontend npm run build 2>&1 \| tail -5` | No TypeScript errors |

---

## V7. CSDL Principles Compliance

| # | Nguyên tắc | Kiểm tra |
|---|-----------|---------|
| V7-1 | 3NF cho dữ liệu nghiệp vụ | Xem architecture.md §2 — denormalization phải có lý do |
| V7-2 | Không có N+1 query trong dashboard | SQLAlchemy query log: dashboard chỉ có 1-2 queries |
| V7-3 | Index trên cột hay query | `\d meal_logs` trong psql: có index user_id, log_date |
| V7-4 | Allergen là hard filter (constraint behavior) | V3-1 pass |
| V7-5 | Snapshot nutrition trong meal_logs | Sửa food calories trong DB → GET meal_logs cũ vẫn trả giá trị cũ |

---

## Cách chạy validation nhanh

```bash
# 1. Start stack
cd ~/Downloads/"Claude Code"/nutrition-platform
docker compose up -d

# 2. Wait for healthy
docker compose ps

# 3. Chạy backend tests
docker compose exec backend pytest -v 2>&1 | tail -30

# 4. Trigger ML train
curl -X POST http://localhost:8000/api/v1/admin/train \
     -H "X-Ml-Admin-Token: $(grep ML_ADMIN_TOKEN .env | cut -d= -f2)" \
     | python3 -m json.tool

# 5. Test swap với food_name
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
        -H "Content-Type: application/json" \
        -d '{"email":"test@example.com","password":"testpass"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -s "http://localhost:8000/api/v1/recommendations/swap?food_name=chicken&top_k=3" \
     -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

# 6. Frontend build
cd frontend && npm run build
```
