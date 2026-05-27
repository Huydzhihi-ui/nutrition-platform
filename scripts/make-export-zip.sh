#!/usr/bin/env bash
# Export project as zip for sharing (review/partner)
# Excludes: node_modules, .next, __pycache__, .env (real keys), .git, .DS_Store, postgres_data
set -e

cd "$(dirname "$0")/.."
PROJECT_NAME=$(basename "$PWD")
DATE=$(date +%Y-%m-%d)
OUT="$HOME/Downloads/${PROJECT_NAME}-export-${DATE}.zip"

echo "📦 Tạo zip export: $OUT"
echo "   Excluding: node_modules, .next, __pycache__, .env (real keys), .git, .DS_Store"
echo ""

cd ..
zip -r "$OUT" "$PROJECT_NAME" \
  -x "*/node_modules/*" \
  -x "*/.next/*" \
  -x "*/__pycache__/*" \
  -x "*/.git/*" \
  -x "*/.env" \
  -x "*.DS_Store" \
  -x "*.bak*" \
  -x "*.pyc" \
  -x "*/postgres_data/*"

SIZE=$(du -sh "$OUT" | awk '{print $1}')
echo ""
echo "✓ Done: $OUT ($SIZE)"
echo ""
echo "Người nhận chạy:"
echo "  unzip $(basename "$OUT")"
echo "  cd $PROJECT_NAME"
echo "  cp .env.example .env       # rồi điền GEMINI_API_KEY"
echo "  docker compose up -d"
