#!/usr/bin/env bash
# =============================================================================
# Layer 2C end-to-end runbook
# Run from project root: bash scripts/layer2c-runbook.sh
# =============================================================================
set -e

BASE=http://localhost:8000/api/v1
EMAIL=catherine@test.com
PASSWORD=12345678

echo "🔑 Login..."
TOKEN=$(curl -s -X POST $BASE/auth/login -H "Content-Type: application/json" \
    -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" \
    | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
echo "  token: ${TOKEN:0:30}..."

echo ""
echo "🥗 Seed foods (long-running, ~3-5 min)..."
curl -s -X POST $BASE/admin/seed -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo ""
echo "🧠 Retrain ML Worker (~30-60s)..."
curl -s -X POST $BASE/admin/retrain -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo ""
echo "📡 Register Debezium connector..."
curl -s -X POST $BASE/admin/debezium/register -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo ""
echo "✅ DONE. Layer 2C ready."
