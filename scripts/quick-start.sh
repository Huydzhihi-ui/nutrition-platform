#!/usr/bin/env bash
# Quick start cho người nhận: tự setup .env, boot stack, migrate, seed
set -e

cd "$(dirname "$0")/.."

echo "🚀 Nutrition Platform — Quick Start"
echo ""

# 1. .env
if [ ! -f .env ]; then
  echo "📝 Tạo .env từ template..."
  cp .env.example .env
  # Sinh SECRET_KEY random
  SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
  sed -i.bak "s|SECRET_KEY=.*|SECRET_KEY=$SECRET|" .env && rm -f .env.bak
  echo "   ✓ Đã sinh SECRET_KEY mới"
  echo ""
  echo "⚠️  CẦN LÀM TAY: mở .env, điền GEMINI_API_KEY (lấy từ https://aistudio.google.com/apikey)"
  echo "   Rồi chạy lại script này."
  exit 1
fi

# Verify GEMINI_API_KEY
if grep -q "AIza-paste-your-real-key-here\|AIza" .env && ! grep -q "AIzaSy" .env; then
  echo "⚠️  Mở .env và điền GEMINI_API_KEY thật trước khi tiếp tục."
  exit 1
fi

# 2. Boot stack
echo "🐳 Boot Docker stack (lần đầu pull ~5 phút)..."
docker compose up -d

# 3. Đợi backend healthy
echo ""
echo "⏳ Đợi backend healthy..."
for i in {1..30}; do
  if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
    echo "   ✓ Backend ready"
    break
  fi
  sleep 5
done

# 4. Migrate
echo ""
echo "🔧 Migrate database..."
docker compose exec -T backend alembic upgrade head

# 5. Đăng ký Debezium connector
echo ""
echo "📡 Register Debezium CDC connector..."
sleep 5  # đợi debezium connect
curl -s -X POST http://localhost:8083/connectors \
  -H "Content-Type: application/json" \
  -d @debezium/register-postgres-connector.json > /dev/null && echo "   ✓ Connector registered" || echo "   (đã có hoặc Debezium chưa ready, chạy tay sau)"

echo ""
echo "✅ DONE!"
echo ""
echo "Truy cập:"
echo "   App:      http://localhost:3000"
echo "   Backend:  http://localhost:8000/docs"
echo "   Kafka UI: http://localhost:8090"
echo "   ML:       http://localhost:8001/docs"
echo ""
echo "Bước tiếp:"
echo "   1. Vào http://localhost:3000/register tạo account"
echo "   2. Promote thành admin:"
echo "      docker exec np-postgres psql -U postgres -d nutrition -c \\"
echo "        \"UPDATE users SET role='ADMIN' WHERE email='your@email';\""
echo "   3. Login → Admin Panel → Seed 35K foods + Retrain ML (qua /admin)"
