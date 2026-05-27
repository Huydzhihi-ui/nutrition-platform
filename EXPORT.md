# 📦 Hướng dẫn export & chạy lại

Project chạy hoàn toàn local qua Docker — không cần cài Python/Node tay,
không cần kết nối server, chỉ cần Docker Desktop.

## Yêu cầu trên máy người nhận

- macOS / Windows / Linux
- **Docker Desktop ≥ 4.x**, RAM cấp ≥ 8GB cho Docker (Settings → Resources)
- Khoảng 5GB ổ cứng cho images
- Gemini API key (free): https://aistudio.google.com/apikey

## Cách 1 — Zip (1 chiều, để review)

### Trên máy gốc

```bash
cd "/Users/Jason/Downloads/Claude Code /nutrition-platform"
bash scripts/make-export-zip.sh
# → tạo file ~/Downloads/nutrition-platform-YYYY-MM-DD.zip
```

### Người nhận

```bash
# 1. Unzip vào thư mục bất kỳ
unzip nutrition-platform-2026-05-03.zip
cd nutrition-platform

# 2. Tạo .env từ template, dán Gemini key
cp .env.example .env
# Mở .env, điền GEMINI_API_KEY và đổi SECRET_KEY thành random 32+ ký tự
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# 3. Boot stack (lần đầu pull image ~2GB, ~5 phút)
docker compose up -d

# 4. Mở browser
#    http://localhost:3000        ← App chính
#    http://localhost:8000/docs   ← Swagger backend
#    http://localhost:8090        ← Kafka UI
#    http://localhost:8001/docs   ← Swagger ml-worker
```

### Apply migration + seed data lần đầu

```bash
# Migrate DB
docker compose exec backend alembic upgrade head

# Promote 1 user lên admin (sau khi register)
docker exec np-postgres psql -U postgres -d nutrition \
  -c "UPDATE users SET role='ADMIN' WHERE email='your@email.com';"

# Đăng ký Debezium connector cho CDC
curl -X POST http://localhost:8083/connectors \
  -H "Content-Type: application/json" \
  -d @debezium/register-postgres-connector.json

# Seed 35K foods + train ML (qua API, cần token admin)
# Hoặc chạy seed_foods.py trực tiếp:
docker compose exec backend python -m app.seed.seed_foods
```

## Cách 2 — Git (collaboration)

### Setup remote 1 lần

```bash
# Trên máy gốc
cd "/Users/Jason/Downloads/Claude Code /nutrition-platform"
git remote add origin git@github.com:<username>/nutrition-platform.git
git push -u origin main
```

### Partner clone về

```bash
git clone git@github.com:<username>/nutrition-platform.git
cd nutrition-platform
cp .env.example .env  # rồi điền GEMINI_API_KEY

# CSV data không trong git, copy riêng qua Drive vào data/
# Hoặc partner tự download lại:
#   - https://fdc.nal.usda.gov/ (USDA)
#   - https://world.openfoodfacts.org/data (OFF)

docker compose up -d
```

### Workflow PR

```bash
git checkout -b feat/my-feature
# code, test
git add . && git commit -m "feat: x"
git push origin feat/my-feature
# → Tạo PR trên GitHub
```

## Troubleshooting người nhận

| Triệu chứng | Khắc phục |
|---|---|
| `Cannot connect to Docker daemon` | Mở Docker Desktop, đợi icon stable |
| `port 3000 already in use` | `lsof -i :3000` rồi `kill <PID>` |
| ml-worker `unhealthy` ~3 phút | Bình thường — đang train + embed FAISS |
| Login `Could not validate credentials` | Token hết hạn, frontend tự refresh hoặc redirect login |
| Chatbot trả "không có data" | ml-worker chưa ready, hoặc chưa seed foods |

## Cấu trúc folder

```
nutrition-platform/
├── backend/              FastAPI + auth + CDC consumer
├── ml-worker/            sklearn + SBERT/FAISS + Gemini
├── frontend/             Next.js 14 + Tailwind + Recharts
├── debezium/             CDC connector config
├── data/                 5 CSV (gitignored, copy riêng)
├── scripts/              SQL + bash helpers
├── docs/                 ERD, agents config
├── .scratch/             Local issue tracker
├── .claude/              Matt Pocock skills (gitignored optional)
├── docker-compose.yml    8 services
└── README.md             Tổng quan dự án
```
