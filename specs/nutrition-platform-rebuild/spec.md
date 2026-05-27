# Nutrition Platform — Product Specification

**Phiên bản:** 2.0 (SDD Rebuild)  
**Ngày:** 2026-05-12  
**Tác giả:** Claude Code (Senior Full-Stack Engineer role)  
**Mục đích:** Đây là nguồn sự thật duy nhất về yêu cầu sản phẩm. Code chỉ là output của spec này.

---

## 1. Bối cảnh & Mục tiêu Đồ án

Nutrition Platform là nền tảng dinh dưỡng cá nhân hóa, được xây dựng như đồ án tốt nghiệp với mục tiêu:

1. **Demo được** — chạy bằng `docker compose up -d`, không cần setup phức tạp.
2. **Học thuật nghiêm túc** — áp dụng đúng mô hình quan hệ, chuẩn hóa CSDL, và kỹ thuật Recommendation System (RS) từ tài liệu học thuật (RS_Quan.docx, CSDL).
3. **Sản phẩm thực** — không phải đồ chơi, có auth, CDC pipeline, ML inference thực.
4. **Dễ evaluate** — người đánh giá có thể hiểu flow trong 10 phút.

---

## 2. Người dùng chính (Actors)

| Actor | Mô tả | Nhu cầu chính |
|-------|-------|---------------|
| **User** | Người dùng cá nhân theo dõi dinh dưỡng | Ghi log bữa ăn, xem dashboard, nhận gợi ý |
| **Admin** | Quản trị viên hệ thống | Xem users, trigger ML train, kiểm tra CDC health |
| **Người đánh giá đồ án** | Hội đồng bảo vệ | Demo flow nhanh, đọc architecture, xem code quality |

---

## 3. Use Cases chính

### UC-01: Đăng ký / Đăng nhập
- **Actor:** User (mới)
- **Flow chính:** Nhập email + password → Nhận JWT access + refresh token → Lưu vào localStorage qua Zustand store
- **Variant:** OAuth (Google/Zalo) → Redirect callback → Lưu token tương tự
- **Business rule:** Password phải ≥ 8 ký tự. Email phải unique trong DB.

### UC-02: Hoàn thiện hồ sơ sức khỏe
- **Actor:** User (đã đăng nhập, lần đầu)
- **Flow chính:** Nhập cân nặng, chiều cao, tuổi, giới tính, mức hoạt động, mục tiêu, dị ứng → Backend tính BMR/TDEE/target_cal → Lưu vào `user_profiles`
- **Business rule:** Tính toán BMR/TDEE/target **chỉ** qua `medical_engine.py`. Frontend không tự tính. Kết quả được cache vào `user_profiles.bmr`, `.tdee`, `.target_cal`.

### UC-03: Tính BMI/BMR/TDEE/Target Calories
- **Actor:** Backend service (triggered khi user upsert profile)
- **Công thức:** Mifflin-St Jeor (đã implement trong `medical_engine.py`)
  - BMR (nam) = 10×W + 6.25×H − 5×A + 5
  - BMR (nữ) = 10×W + 6.25×H − 5×A − 161
  - TDEE = BMR × activity_multiplier
  - Target = TDEE ± 500 kcal (lose/gain), = TDEE (maintain)
- **Constraint:** Giá trị phải được persist vào DB, không tính lại mỗi request.

### UC-04: Ghi log bữa ăn
- **Actor:** User
- **Flow chính:** Tìm kiếm món ăn → Chọn món → Nhập khẩu phần (grams) → Hệ thống tính nutrition → Lưu `meal_logs` với snapshot nutrition
- **Business rule:** Snapshot nutrition (calories, protein, fat, carbs) phải lưu tại thời điểm log để báo cáo lịch sử không thay đổi khi food table update. Đây là lý do denormalize (xem architecture.md).

### UC-05: Dashboard dinh dưỡng
- **Actor:** User
- **Flow chính:** Chọn kỳ (ngày/tuần/tháng/năm) → Xem tổng calo, macros, biểu đồ, highlights
- **Business rule:** Dashboard aggregate phải được tính server-side (`GROUP BY log_date`). Frontend chỉ render dữ liệu từ API.

### UC-06: Gợi ý món ăn — Smart Swap
- **Actor:** User
- **Flow:** 
  1. User tìm món gốc (text hoặc food_id từ search)
  2. Backend lấy allergies từ profile → Forward sang ML Worker
  3. ML Worker tìm candidates cùng cluster, similar macros, allergen-safe, sort theo score
  4. Trả về danh sách với `reason_tags`, `nutrition_delta`, `score`
- **Business rule:** 
  - Allergen là hard filter — không bao giờ trả món chứa allergen của user.
  - Nếu có `food_id`, dùng chính xác (exact match). Nếu chỉ có `food_name`, dùng ranking match.
  - Response phải có `reason_tags` và `nutrition_delta`.

### UC-07: Gợi ý món ăn — Healthy Recommendation
- **Actor:** User
- **Flow:**
  1. User nhập ngân sách calo (hoặc lấy `remaining_cal` từ dashboard)
  2. Backend lấy allergies → Forward sang ML Worker
  3. ML Worker filter theo `calories ≤ max_cal`, sort theo `health_score` giảm dần
  4. Trả về danh sách có `reason`
- **Business rule:**
  - Healthy recommendation phải dùng **full foods snapshot** — không phụ thuộc KMeans subset.
  - KMeans fail không được làm Healthy fail.
  - Phải có empty/error state rõ ràng trên frontend.

### UC-08: Chatbot dinh dưỡng tiếng Việt
- **Actor:** User
- **Flow:** User gửi câu hỏi → Backend lưu vào `chat_messages` → Forward sang ML Worker → Gemini trả lời → Lưu assistant message
- **Business rule:** 
  - Có fallback khi ML/Gemini offline: thông báo rõ ràng, không crash.
  - Chatbot không được bịa số liệu dinh dưỡng nếu không có nguồn.

### UC-09: Admin quản lý hệ thống
- **Actor:** Admin
- **Flow:**
  - Xem danh sách users, set role, deactivate
  - Trigger ML training
  - Xem CDC events (Debezium → Kafka → Backend)
  - Xem service health (backend, ml-worker, kafka, postgres)
  - Xem và query DB (admin DB manager)

---

## 4. Business Rules (Bất biến hệ thống)

| ID | Rule | Source |
|----|------|--------|
| BR-01 | Allergen là **hard filter**: recommendation không bao giờ trả món chứa allergen của user | `medical_engine.py`, `allergens.py` |
| BR-02 | BMR/TDEE/target_cal tính **chỉ** tại `medical_engine.py` | Centralized |
| BR-03 | Snapshot nutrition lưu vào `meal_logs` tại thời điểm log | Data integrity |
| BR-04 | `backend` là source of truth — frontend không tự tính business logic phức tạp | Architecture |
| BR-05 | ML Worker offline → graceful degrade, không trả 500 | Resilience |
| BR-06 | Mọi thay đổi schema DB phải qua Alembic migration | Ops |
| BR-07 | Recommendation phải có `reason_tags` và `score` | Transparency |
| BR-08 | Healthy recommendation dùng full foods_df, không phụ thuộc KMeans subset | Correctness |
| BR-09 | Smart Swap ranking dựa trên scoring công thức rõ ràng, không phụ thuộc thứ tự DataFrame | Correctness |

---

## 5. Non-functional Requirements

| Category | Requirement |
|----------|-------------|
| **Deployability** | `docker compose up -d` → toàn bộ stack chạy trong 3 phút |
| **Resilience** | ML Worker offline → backend trả graceful response, không 500 |
| **Validation** | Input validation tại API layer (Pydantic) và DB constraint |
| **Language** | UI tiếng Việt, rõ ràng, không rối |
| **API Contract** | OpenAPI spec tự sinh từ FastAPI; TypeScript types khớp |
| **State Management** | Frontend: Zustand cho auth state; React state cho UI |
| **Testing** | pytest cho backend logic quan trọng; TypeScript không có lỗi |
| **Mobile** | Layout không vỡ trên mobile (responsive Tailwind) |

---

## 6. Assumptions (Giả định được ghi rõ)

- **RS Method:** Version hiện tại dùng **content-based + KMeans clustering** (không phải collaborative filtering), vì không có đủ user-item rating matrix. Điều này được ghi rõ trong architecture.md và UI mô tả đúng thuật toán.
- **Vietnamese food names:** `food_name_vi` hiện có nhưng không luôn đầy đủ. Smart Swap search cả `food_name` lẫn `food_name_vi`.
- **Scale:** MVP cho demo 1–100 users, không cần horizontal scaling.
- **Debezium CDC:** Mục đích demo architecture microservices + real-time sync, không phải production requirement.
- **Gemini API key:** Phải có trong `.env` để chatbot hoạt động; nếu không có, chatbot degraded gracefully.
- **Future features UI:** Các tính năng trong roadmap (`roadmap.md`) được hiển thị trên giao diện ở trạng thái **disabled** (mờ, không clickable, badge "Đang phát triển"). Chúng **không được giả vờ hoạt động**. Component dùng chung: `frontend/components/future-feature-card.tsx`. Danh sách chi tiết và dependency xem `roadmap.md`.
