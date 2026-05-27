# Nutrition Platform — Feature Roadmap

**Phiên bản:** 1.0  
**Ngày:** 2026-05-12  
**Trạng thái:** Living document — cập nhật khi scope thay đổi

---

> **Quan trọng — UI Policy:**  
> Các tính năng tương lai được hiển thị trên frontend ở trạng thái **disabled** (mờ, grayscale, badge "Đang phát triển"). Chúng **không hoạt động** và không được giả vờ là đã hoạt động. Component dùng chung: `components/future-feature-card.tsx`.

---

## Short-Term (có thể làm trong phạm vi đồ án / demo)

Các tính năng này không có dependency phức tạp — chủ yếu cần thêm UI và một ít backend logic.

### 1. Thực đơn theo tuần (Weekly Meal Planner)

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Giao diện cho phép lên kế hoạch ăn 7 ngày, mỗi ngày 3-4 bữa, gợi ý tự động dựa trên mục tiêu calo và dị ứng. |
| **Dependency** | Recommendation engine (đã có). Frontend calendar UI. |
| **Dữ liệu cần** | Không cần dữ liệu mới — dùng `foods` table và recommendation API. |
| **Lý do chưa làm** | Cần UI phức tạp (calendar drag-drop). Ngoài phạm vi MVP. |
| **Acceptance criteria** | User có thể xem, chỉnh sửa và lưu thực đơn 7 ngày. Xuất ra danh sách mua sắm. |

---

### 2. Báo cáo PDF dinh dưỡng

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Xuất báo cáo dinh dưỡng theo tuần / tháng dưới dạng PDF có biểu đồ. |
| **Dependency** | Dashboard data API (đã có). PDF generation lib (e.g. `reportlab`, `weasyprint`). |
| **Dữ liệu cần** | `meal_logs`, `weight_logs` — đã có. |
| **Lý do chưa làm** | Cần thêm backend PDF generation endpoint. Không ảnh hưởng core flow. |
| **Acceptance criteria** | `GET /reports/nutrition/pdf?period=month` trả về PDF có biểu đồ calo, macros, và weight trend. |

---

### 3. Cải thiện Food Autocomplete cho Smart Swap

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Khi user gõ tên món để Smart Swap, hiển thị dropdown tìm kiếm thực sự từ `foods` table thay vì chỉ nhập text. |
| **Dependency** | `/api/v1/foods?q=` endpoint (đã có). |
| **Dữ liệu cần** | Không cần mới. |
| **Lý do chưa làm** | UX improvement — không block core recommendation logic. |
| **Acceptance criteria** | Dropdown xuất hiện khi gõ ≥ 2 ký tự, chọn thực phẩm điền `food_id` vào request. |

---

### 4. Chỉnh mục tiêu macro thủ công

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Cho phép user override tỉ lệ P/F/C (mặc định 20/30/50%) thủ công trên Profile. |
| **Dependency** | `user_profiles` table (đã có). Thêm cột `macro_protein_pct`, `macro_fat_pct`, `macro_carbs_pct`. |
| **Dữ liệu cần** | Không cần dữ liệu mới. |
| **Lý do chưa làm** | Cần Alembic migration mới + profile form update. Scope mở rộng nhỏ. |
| **Acceptance criteria** | User có thể đặt tỉ lệ macro. Dashboard hiển thị thanh tiến trình theo tỉ lệ đã chỉnh. |

---

### 5. Admin Data Quality Checks

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Trang admin hiển thị số lượng foods thiếu macro, thiếu nutriscore_grade, trùng food_id_hash. |
| **Dependency** | Admin API và `foods` table (đã có). |
| **Dữ liệu cần** | Không cần mới. |
| **Lý do chưa làm** | Admin utility feature, không ảnh hưởng user flow. |
| **Acceptance criteria** | `/admin/data-quality` endpoint trả về thống kê chất lượng dữ liệu. |

---

### 6. Export lịch sử bữa ăn CSV

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Download toàn bộ `meal_logs` của user dưới dạng CSV. |
| **Dependency** | `meal_logs` API (đã có). |
| **Dữ liệu cần** | Không cần mới. |
| **Lý do chưa làm** | Tính năng tiện ích, không block core flow. |
| **Acceptance criteria** | `GET /meals/export?format=csv` trả về file CSV với đầy đủ cột dinh dưỡng. |

---

## Mid-Term (cần thêm dữ liệu hoặc integration)

Các tính năng này đòi hỏi dataset mới, API bên ngoài, hoặc model riêng.

### 7. Quét mã vạch (Barcode Scan)

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Dùng camera điện thoại quét barcode để tự động lookup thông tin dinh dưỡng. |
| **Dependency** | `@zxing/browser` hoặc camera API. OpenFoodFacts barcode lookup API. |
| **Dữ liệu cần** | Không cần thêm vào DB — lookup real-time qua OpenFoodFacts. |
| **Lý do chưa làm** | Cần camera permission handling, mobile-only UX, và fallback khi barcode không có trong DB. |
| **Acceptance criteria** | User có thể quét barcode → thông tin dinh dưỡng tự điền vào Quick Log. |

---

### 8. Nhận diện món ăn từ ảnh

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Upload ảnh bữa ăn → AI ước tính loại món và khẩu phần. |
| **Dependency** | Vision model (Google Vision API hoặc fine-tuned EfficientNet). Food dataset cho training. |
| **Dữ liệu cần** | Cần dataset ảnh món ăn Việt Nam được label (chưa có). |
| **Lý do chưa làm** | Cần dataset lớn, chi phí training/inference cao, accuracy chưa đủ tốt với food Việt. |
| **Acceptance criteria** | Upload ảnh → top-3 món gợi ý với confidence ≥ 60%. User confirm hoặc chỉnh trước khi log. |

---

### 9. Nhập bằng giọng nói (tiếng Việt)

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Nói "tôi vừa ăn tô phở bò" → hệ thống parse và log bữa ăn. |
| **Dependency** | Web Speech API hoặc Whisper API. NLP parser tiếng Việt cho food entities. |
| **Dữ liệu cần** | Không cần dataset riêng — dùng Whisper transcription + Gemini entity extraction. |
| **Lý do chưa làm** | Cần tích hợp Whisper API, NLP pipeline tiếng Việt food-specific. Độ trễ ~2-4s. |
| **Acceptance criteria** | User nói tên món → hệ thống log đúng ≥ 70% test cases. |

---

### 10. Tạo danh sách mua sắm (Shopping List Generator)

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Từ kế hoạch ăn tuần, tổng hợp nguyên liệu cần mua, gộp trùng lặp. |
| **Dependency** | Weekly Meal Planner (Item #1). `recipe_ingredients` table (đã có). |
| **Dữ liệu cần** | Không cần mới nếu Weekly Planner đã có. |
| **Lý do chưa làm** | Phụ thuộc vào Weekly Meal Planner. |
| **Acceptance criteria** | User xem được danh sách mua sắm gộp, có thể tick off từng item. |

---

### 11. Personalized Weekly Insights

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Email hoặc in-app summary cuối tuần: thiếu macro nào, calo có đạt không, gợi ý cải thiện. |
| **Dependency** | Dashboard aggregation API (đã có). Email service (SendGrid / Resend). |
| **Dữ liệu cần** | Không cần mới. |
| **Lý do chưa làm** | Cần email integration, scheduler (cron job). |
| **Acceptance criteria** | User nhận email tóm tắt mỗi Chủ nhật với stats tuần và 3 gợi ý cải thiện. |

---

### 12. Evaluation Metrics cho Recommendation

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Thu thập implicit feedback (click, log sau recommendation) và tính Precision@K, NDCG. |
| **Dependency** | Event tracking system. `recommendation_events` table mới. |
| **Dữ liệu cần** | Cần user interaction data sau khi deploy thực. |
| **Lý do chưa làm** | Không có ground truth feedback data khi chưa deploy. |
| **Acceptance criteria** | Admin xem Precision@3, Precision@5, click-through rate của mỗi recommendation type. |

---

## Long-Term (cần ML/data pipeline trưởng thành)

Các tính năng này đòi hỏi đủ dữ liệu thực tế, infrastructure nâng cao, hoặc domain expertise.

### 13. Collaborative Filtering

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Gợi ý dựa trên hành vi người dùng tương tự ("người dùng X thích A,B,C → gợi ý D,E"). |
| **Dependency** | User-item interaction matrix có đủ dày đặc (≥ 10,000 user×food interactions). |
| **Dữ liệu cần** | Cần ít nhất vài nghìn users và hàng chục nghìn meal log thực. |
| **Lý do chưa làm** | Cold start problem — với few users, collaborative filtering kém hơn content-based. |
| **Acceptance criteria** | Precision@5 ≥ 0.30 trên holdout set. Latency ≤ 200ms. Graceful cold-start fallback. |

---

### 14. Matrix Factorization / Hybrid Recommender

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Kết hợp content-based (đang có) và collaborative filtering qua matrix factorization (SVD, LightFM). |
| **Dependency** | Collaborative Filtering data (Item #13). Training pipeline mới. |
| **Dữ liệu cần** | Như #13. |
| **Lý do chưa làm** | Phụ thuộc vào đủ interaction data. |
| **Acceptance criteria** | A/B test: hybrid precision ≥ content-based + 10% lift. |

---

### 15. Model Monitoring & Drift Detection

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Theo dõi drift trong phân phối features (macro distribution, category mix) và quality của recommendations theo thời gian. |
| **Dependency** | Data pipeline, monitoring stack (Prometheus/Grafana hoặc MLflow). |
| **Dữ liệu cần** | Historical prediction logs. |
| **Lý do chưa làm** | Cần production traffic để detect drift có ý nghĩa. |
| **Acceptance criteria** | Alert khi recommendation quality drop ≥ 15% hoặc data distribution shift > 2σ. |

---

### 16. A/B Testing Scoring Formula

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | So sánh các biến thể scoring formula (thay đổi trọng số macro/category/health/nutriscore) dựa trên user behavior. |
| **Dependency** | A/B framework (feature flags + traffic split). Evaluation metrics (Item #12). |
| **Dữ liệu cần** | Production traffic ≥ 1000 daily active users. |
| **Lý do chưa làm** | Cần user base đủ lớn để statistical significance. |
| **Acceptance criteria** | Từng experiment có ≥ 500 users mỗi variant. Kết quả statistically significant (p < 0.05). |

---

### 17. Wearable / Health App Integration

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Sync data từ Apple Health, Google Fit, hoặc Garmin để tự động điều chỉnh TDEE. |
| **Dependency** | OAuth integration với health platform APIs. |
| **Dữ liệu cần** | User authorization token. Steps, active calories từ wearable. |
| **Lý do chưa làm** | Cần OAuth setup riêng và data ingestion pipeline cho wearable events. |
| **Acceptance criteria** | TDEE tự cập nhật dựa trên bước chân thực tế. Dashboard hiển thị "Active calories burnt today". |

---

### 18. Clinical Mode (Chuyên gia dinh dưỡng / Bác sĩ)

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Role mới `DIETITIAN` có thể xem dashboard nhiều bệnh nhân, đặt micro-goals theo bệnh lý. |
| **Dependency** | RBAC expansion. Patient-dietitian relationship model. |
| **Dữ liệu cần** | Clinical dataset (micronutrient targets per condition). |
| **Lý do chưa làm** | Cần medical review, regulatory consideration, và UX thiết kế riêng. |
| **Acceptance criteria** | Dietitian xem được danh sách bệnh nhân, add nutrition prescription, nhận alert khi bệnh nhân lệch target. |

---

### 19. Evidence-Based Chatbot với Citation

| Thuộc tính | Chi tiết |
|---|---|
| **Mô tả** | Chatbot trả lời với trích dẫn nguồn từ PubMed, WHO, hoặc VN nutrition guidelines. |
| **Dependency** | RAG pipeline (partial, đã có FAISS). Curated knowledge base từ reliable sources. |
| **Dữ liệu cần** | Corpus bài báo dinh dưỡng đã được review. Vietnamese nutrition guidelines PDF. |
| **Lý do chưa làm** | Cần curation thủ công nguồn tham khảo đáng tin cậy và kiểm định accuracy. |
| **Acceptance criteria** | ≥ 80% câu trả lời có link nguồn hợp lệ. Hallucination rate < 5% trên eval set. |

---

## Tóm tắt Timeline (Gợi ý)

| Giai đoạn | Tính năng | Effort |
|---|---|---|
| **Short-term** (0–3 tháng) | #3, #6, #5 | Thấp |
| **Short-term** (0–3 tháng) | #1, #2, #4 | Trung bình |
| **Mid-term** (3–12 tháng) | #7, #10, #11, #12 | Trung bình–Cao |
| **Mid-term** (3–12 tháng) | #8, #9 | Cao |
| **Long-term** (12+ tháng) | #13–#19 | Rất cao |

---

*Roadmap này phản ánh hướng phát triển dự kiến. Thứ tự ưu tiên có thể thay đổi theo feedback người dùng thực tế và nguồn lực khả dụng.*
