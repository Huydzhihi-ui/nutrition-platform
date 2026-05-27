# Data Directory

5 file CSV gốc (USDA + OpenFoodFacts) được seed vào Postgres bằng `backend/app/seed/seed_foods.py`.

| File                                  | Rows  | Nội dung                                     |
|---------------------------------------|-------|----------------------------------------------|
| comprehensive_foods_usda.csv          | 40K   | Master food + nutrition (USDA)               |
| foods_health_scores_allergens.csv     | 5.5K  | OpenFoodFacts + nutriscore + macros          |
| foods_allergens.csv                   | 3.3K  | Dị ứng (gluten, dairy, nuts, soy, eggs, fish)|
| foods_dietary_restrictions.csv        | 5K    | Nutriscore + nova_group                      |
| healthy_foods_database.csv            | 9K    | Food + health_score                          |

CSV không commit vào Git (nặng). Cần copy 5 file vào folder này trước khi chạy seed.

## Dataset tiếng Việt / chuẩn hóa search

Chuẩn hóa các CSV nguồn sang dạng có cột tên tiếng Việt trước khi seed:

```bash
PYTHONPATH=backend python -m app.seed.translate_food_csvs
```

Nếu CSV USDA đã được dịch bên ngoài và có nguy cơ làm đổi các cột dinh dưỡng,
overlay lại tên Việt lên file USDA gốc sạch:

```bash
PYTHONPATH=backend python -m app.seed.translate_food_csvs \
  --usda-baseline /path/to/original/comprehensive_foods_usda.csv
```

Script giữ tên gốc để merge/search, đồng thời thêm các cột dịch:

- USDA: `food_name_vi`, `food_category_vi`, `food_type_vi`.
- `healthy_foods_database.csv`: `food_name_vi`, `food_type_vi`.
- OpenFoodFacts CSVs: `product_name_vi`; file có categories/type sẽ có thêm `categories_vi` / `food_type_vi`.

Nếu `comprehensive_foods_usda.csv` đã có `food_name_vi` được dịch sẵn, seed pipeline ưu tiên bản dịch đó và chỉ fallback sang localizer deterministic khi ô dịch trống.

Seed pipeline hiện chuẩn hóa dữ liệu sang tiếng Việt khi insert vào Postgres:

- `food_name`: tên hiển thị tiếng Việt để user search/chọn món dễ hơn.
- `food_name_vi`: cùng tên tiếng Việt, giữ tương thích với code cũ.
- `food_name_en`: tên gốc tiếng Anh từ USDA/OpenFoodFacts.
- `search_aliases`: alias có dấu, không dấu, tên gốc tiếng Anh, type/category.
- `food_type`, `food_category`: taxonomy tiếng Việt đơn giản.

Xuất một file CSV đã merge và chuẩn hóa để kiểm tra thủ công:

```bash
PYTHONPATH=backend python -m app.seed.export_normalized_foods
```

File output mặc định: `data/normalized_foods_vi.csv` (không commit vì `data/*.csv` bị ignore).

Cập nhật Postgres đang có dữ liệu cũ sang dữ liệu song ngữ:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed.update_food_localization
```

Sau đó retrain/reload ML worker để đọc lại `food_name_en` và `search_aliases`.
