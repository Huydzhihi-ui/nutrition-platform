# Bao cao ra soat tinh nang Recommendation

Ngay ra soat: 2026-05-12

Pham vi doc code:
- Backend API: `backend/app/api/v1/recommendations.py`, `backend/app/services/ml_client.py`, `backend/app/schemas/ml_response.py`
- ML worker: `ml-worker/app/services/recommender.py`, `ml-worker/app/services/ai_engine.py`, `ml-worker/app/api/recommendations.py`
- Frontend: `frontend/app/(user)/recommend/page.tsx`, `frontend/app/(user)/discover/page.tsx`, `frontend/lib/api.ts`
- Lien quan du lieu: `backend/app/models/food.py`, `backend/app/models/user.py`, `backend/app/core/allergens.py`

## 1. Tom tat luong hien tai

Tinh nang recommendation hien co 2 API chinh:

1. Smart Swap
   - Frontend goi `GET /recommendations/swap?food_name=...&top_k=...`.
   - Backend lay `allergies` tu `UserProfile`, sau do proxy sang ml-worker.
   - ML worker tim mon co ten chua chuoi `food_name`, lay mon dau tien, tim cac mon cung `cluster_id` va calo trong khoang +/-10%, roi loc di ung.

2. Healthy Recommendation
   - Frontend goi `GET /recommendations/healthy?max_cal=...&top_k=...`.
   - Backend lay `allergies` tu profile va proxy sang ml-worker.
   - ML worker lay cac mon co `calories <= max_cal`, co `health_score`, loc di ung, sap xep theo `health_score` giam dan.

ML worker khong doc truc tiep tu CSV khi request. Luc train, `ml-worker/app/services/ai_engine.py` doc bang `foods` tu Postgres, train KMeans, gan `cluster_id` vao DataFrame trong RAM (`state.foods_df`). Recommendation sau do chay tren DataFrame nay.

## 2. Diem tot

- Backend da an thong tin di ung nguoi dung o server side, frontend khong can gui `allergies` thu cong.
- Co module allergen dung chung logic ten truong `contains_gluten`, `contains_dairy`, `contains_nuts`, `contains_soy`, `contains_eggs`, `contains_fish`.
- `MLClient` co validation bang Pydantic va graceful degrade khi ml-worker loi/offline.
- API response co typed contract o backend va TypeScript type o frontend.

## 3. Van de va rui ro chinh

### P1 - Smart Swap co the tra ket qua kem lien quan vi match mon goc qua substring va lay match dau tien

Vi tri:
- `ml-worker/app/services/recommender.py:34-38`

Hien tai:
```python
matches = df[df["food_name"].str.contains(food_name, case=False, na=False)]
target = matches.iloc[0]
```

Rui ro:
- Query ngan nhu `chicken`, `beef`, `rice` co the match rat nhieu mon; lay dong dau tien phu thuoc thu tu DataFrame, khong phai mon phu hop nhat.
- Chua dung `food_name_vi`, trong khi UI ghi "EN hoac VI".
- Chua co ranking theo similarity ten mon, category, nutriscore, macro distance.

De xuat sua:
- Chuyen input uu tien sang `food_id` neu nguoi dung chon tu search/autocomplete.
- Neu van nhap text, ranking match theo:
  1. exact match `food_name` / `food_name_vi`,
  2. prefix match,
  3. fuzzy similarity / trigram tu backend search,
  4. substring match sau cung.
- Response nen tra them `matched_candidates` hoac `match_confidence` de UI biet khi nao can yeu cau nguoi dung chon lai.

### P1 - Smart Swap khong sap xep ung vien theo do gan nhau

Vi tri:
- `ml-worker/app/services/recommender.py:43-57`

Hien tai chi loc:
- cung `cluster_id`
- calo trong +/-10%
- khong chua chuoi ten mon goc
- an toan di ung

Rui ro:
- Ket qua phu thuoc thu tu DataFrame.
- Cung cluster va gan calo chua du de "tuong tu"; co the lech protein/fat/carbs, loai mon, hoac muc do lanh manh.
- Vong lap dung khi du `top_k`, nen `blocked_unsafe_count` chi dem tren phan da duyet, khong phai tong so ung vien unsafe.

De xuat sua:
- Tinh diem cho tung ung vien:
  - macro distance tren vector da scale: calories, protein, fat, carbs
  - cong diem neu cung `food_category` / `food_type`
  - cong diem neu `health_score` cao hon mon goc
  - tru diem neu nutriscore kem hon
- Sap xep theo `score` roi moi lay `top_k`.
- Duyet het candidate pool de tinh dung `blocked_unsafe_count`, dong thoi tra `total_candidates`.

### P1 - Healthy Recommendation bi phu thuoc vao `state.foods_df` cua KMeans nen co the bo sot mon

Vi tri:
- `ml-worker/app/services/ai_engine.py:61-77`
- `ml-worker/app/services/recommender.py:87-95`

`state.foods_df` duoc tao tu `sub = df.dropna(subset=KMEANS_FEATURES)`, nghia la chi giu mon co du `calories`, `protein_g`, `fat_g`, `carbs_g`. Healthy recommendation sau do cung dung `state.foods_df`.

Rui ro:
- Mon co `health_score` va `calories` hop le nhung thieu mot macro se bi loai khoi Healthy, du Healthy khong can KMeans.
- Neu KMeans train fail do it row macro thi Healthy cung khong dung duoc, du van co du lieu `health_score`.

De xuat sua:
- Tach state:
  - `state.foods_df`: full foods snapshot cho recommendation/filter/search.
  - `state.kmeans_foods_df`: subset co du macro va co `cluster_id` cho Smart Swap.
- Healthy dung full snapshot, chi filter `calories.notna()` va `health_score.notna()`.
- KMeans fail/skip khong nen lam Healthy fail neu du lieu Healthy van du.

### P2 - DB co cot `foods.cluster_id` nhung training khong ghi nguoc DB

Vi tri:
- `backend/app/models/food.py` co `cluster_id`
- `ml-worker/app/services/ai_engine.py:75-77` chi gan vao DataFrame trong RAM

Rui ro:
- Sau restart ml-worker, cluster mat cho den khi train lai.
- Admin/DB khong xem duoc cluster that su.
- Backend search/detail tra `cluster_id` trong model nhung gia tri DB co the null hoac stale.

De xuat sua:
- Sau train KMeans, bulk update `foods.cluster_id` theo `id`.
- Hoac bo cot DB neu chu truong chi dung in-memory, de tranh hieu sai.
- Neu ghi DB, them `cluster_version` / `trained_at` neu can truy vet.

### P2 - Loi ml-worker bi backend bien thanh 503 chung chung

Vi tri:
- `backend/app/services/ml_client.py:77-86`
- `backend/app/api/v1/recommendations.py:35-37`, `:52-54`

Hien tai `MLClient` tra `None` cho 503, 4xx, 5xx, network, schema mismatch. Endpoint backend deu tra "ML Worker chua train hoac dang offline".

Rui ro:
- Loi input, schema mismatch, bug logic va offline deu hien cung mot thong bao.
- Frontend/QA kho khoanh vung loi.

De xuat sua:
- `MLClient` nen tra ket qua loi co category: `not_ready`, `bad_request`, `upstream_error`, `timeout`, `invalid_schema`.
- Backend map:
  - not_ready/offline -> 503
  - bad request -> 400/422
  - invalid schema -> 502
- Response frontend hien thong bao dung ngu canh.

### P2 - Frontend thieu error state va empty state cho recommendation

Vi tri:
- `frontend/app/(user)/recommend/page.tsx:21-29`, `:107-128`
- `frontend/app/(user)/discover/page.tsx:42-45`, `:110-113`, `:133-155`

Rui ro:
- Neu API loi, `finally` tat loading nhung khong hien loi.
- Healthy neu `recommendations` rong va co `reason` thi trang `/recommend` khong hien reason, chi hien list rong.
- Input `maxCal` co the thanh `NaN` khi nguoi dung xoa o number input; sau do URL gui `max_cal=NaN`.

De xuat sua:
- Them `error` state rieng cho Smart Swap va Healthy.
- Validate `swapQuery.trim().length > 0`, `Number.isFinite(maxCal) && maxCal > 0`.
- Hien `healthyResult.reason` khi list rong.
- Dung component chung cho UI Smart Swap/Healthy de tranh trung lap giua `/recommend` va `/discover`.

### P2 - Schema ml-worker qua long, backend/frontend co the lech contract

Vi tri:
- `ml-worker/app/schemas/common.py` dung `list[dict]` cho candidate.
- `backend/app/schemas/ml_response.py` co `FoodCandidate` typed hon.

Rui ro:
- ML worker co the tra thieu/sai field ma OpenAPI cua worker khong bat.
- Backend moi phat hien sau khi call qua HTTP.

De xuat sua:
- Dinh nghia Pydantic model dung chung trong ml-worker:
  - `FoodCandidateOut`
  - `SwapOriginalOut`
  - `SwapOut`
  - `HealthyOut`
- Dong bo backend schema bang generated OpenAPI/type generation hoac shared package noi bo.

### P3 - Chua co test truc tiep cho recommender trong ml-worker

Hien co test cho `MLClient` o backend, nhung khong thay test cho:
- chon mon goc dung khi co nhieu match,
- loc allergen trong DataFrame,
- sap xep Smart Swap,
- Healthy khong bo sot mon co `health_score`,
- empty/result reason.

De xuat sua:
- Them unit test cho `ml-worker/app/services/recommender.py` bang DataFrame nho, monkeypatch `state.foods_df`.
- Them test integration backend endpoint mock ml-worker de check profile allergies duoc forward dung.
- Them test frontend hoac e2e cho loi API/empty state neu co setup Playwright.

## 4. De xuat thiet ke sua recommendation

### 4.1. API

Nen doi Smart Swap thanh mot trong hai cach:

Phuong an A - uu tien nhanh va it thay doi:
- Giu `food_name`, them `food_id` optional.
- Neu co `food_id`, dung chinh xac mon goc.
- Neu chi co `food_name`, dung ranking text va tra `match_confidence`.

Phuong an B - dung cho UX tot hon:
- Frontend search mon truoc bang `/foods?q=...`, nguoi dung chon item.
- Recommendation goi `/recommendations/swap?food_id=123&top_k=5`.
- Endpoint `food_name` chi de fallback/demo.

Khuyen nghi: Phuong an B cho san pham, Phuong an A neu can sua nhanh.

### 4.2. Scoring Smart Swap

Cong thuc goi y:

```text
score =
  0.55 * macro_similarity
+ 0.20 * same_category_bonus
+ 0.15 * health_score_delta
+ 0.10 * nutriscore_bonus
- allergen_penalty
```

Trong do:
- `macro_similarity = 1 / (1 + distance_scaled)`
- `same_category_bonus = 1` neu cung `food_category`, `0.5` neu cung `food_type`, nguoc lai `0`
- `health_score_delta` chuan hoa 0..1
- candidate co conflict allergen bi loai truoc, khong chi tru diem

Response nen bo sung:
- `score`
- `reason_tags`: `["same_cluster", "similar_calories", "higher_health_score", "same_category"]`
- `nutrition_delta`: chenh lech calories/protein/fat/carbs voi mon goc

### 4.3. Healthy Recommendation ca nhan hoa

Hien tai Healthy chi toi uu `health_score` va `max_cal`. Nen them personalization tu profile:
- `target_cal` / remaining calories trong ngay
- `goal`: lose/maintain/gain
- macro target: protein cao hon khi lose/gain muscle, carb/fat can bang
- dietary restrictions
- allergy la hard filter

API co the nhan:
- `meal_type` optional: breakfast/lunch/dinner/snack
- `remaining_cal` optional, mac dinh lay tu dashboard ngay hien tai
- `exclude_recent_days` de tranh lap mon

### 4.4. Kien truc du lieu

Nen tach:
- Full food snapshot cho recommendation chung.
- KMeans subset cho Smart Swap.
- Cache/training metadata.

Goi y state:

```python
foods_df: pd.DataFrame              # all foods
kmeans_foods_df: pd.DataFrame       # rows with complete KMeans features + cluster_id
scaler_kmeans
kmeans
train_metrics
```

Neu muon recommendation dung duoc sau restart:
- auto train khi startup neu DB co du lieu, hoac
- load model artifact tu disk/object storage, hoac
- backend fallback query DB khi ml-worker chua ready.

## 5. Thu tu sua de nghi

1. Fix frontend error/empty state va validate input. Day la viec nho, giam loi UX ngay.
2. Tach `foods_df` va `kmeans_foods_df`; de Healthy khong phu thuoc vao KMeans subset.
3. Doi Smart Swap sang `food_id` hoac ranking match text tot hon.
4. Sap xep Smart Swap bang score thay vi thu tu DataFrame.
5. Lam chat schema cho ml-worker response.
6. Them unit test cho recommender va integration test backend recommendations.
7. Quyet dinh co ghi `cluster_id` ve DB hay bo cot nay de tranh stale data.

## 6. Cac file nen sua neu implement

- `ml-worker/app/core/state.py`
  - Them `kmeans_foods_df`.
- `ml-worker/app/services/ai_engine.py`
  - Giu full DataFrame trong `state.foods_df`.
  - Chi gan cluster vao subset va luu `state.kmeans_foods_df`.
  - Optional bulk update `foods.cluster_id`.
- `ml-worker/app/services/recommender.py`
  - Healthy dung `state.foods_df`.
  - Smart Swap dung `food_id` hoac match ranking.
  - Them scoring/sort va dem blocked chinh xac.
- `ml-worker/app/schemas/common.py`
  - Doi `list[dict]` thanh model typed.
- `backend/app/api/v1/recommendations.py`
  - Them param `food_id` optional, validate input.
  - Map loi upstream ro hon neu `MLClient` duoc doi.
- `backend/app/services/ml_client.py`
  - Phan loai loi thay vi tra `None` cho moi truong hop.
- `frontend/lib/api.ts`
  - Them `food_id` optional cho swap neu doi API.
- `frontend/app/(user)/recommend/page.tsx`
  - Error state, empty state, validate input.
- `frontend/app/(user)/discover/page.tsx`
  - Tai su dung component chung voi `/recommend`.

## 7. Ket luan

Tinh nang recommendation da co nen tang chay duoc: proxy backend, loc di ung theo profile, KMeans cluster cho Smart Swap va health score cho Healthy. Van de lon nhat nam o chat luong ranking va do on dinh du lieu: Smart Swap dang lay match dau tien va khong sap xep ung vien; Healthy phu thuoc vao DataFrame cua KMeans nen co the bo sot mon; frontend thieu error/empty state.

Neu can sua nhanh cho ban demo, nen lam 3 viec truoc: validate/hien loi frontend, tach DataFrame Healthy khoi KMeans subset, va sap xep Smart Swap theo macro distance + health_score. Neu can dua vao san pham that, nen doi UX sang chon `food_id` tu search/autocomplete truoc khi goi Smart Swap.
