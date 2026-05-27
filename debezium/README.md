# Debezium Connector Registration

Sau khi `docker compose up` chạy ổn định (đợi ~30s cho Debezium boot), đăng ký connector:

```bash
curl -X POST http://localhost:8083/connectors \
  -H "Content-Type: application/json" \
  -d @debezium/register-postgres-connector.json
```

Kiểm tra connector đã chạy:

```bash
curl http://localhost:8083/connectors/nutrition-postgres-connector/status | jq
```

Topics CDC sẽ xuất hiện sau khi có data thay đổi:

- `nutrition.public.meal_logs`
- `nutrition.public.custom_foods`
- `nutrition.public.user_profiles`
- `nutrition.public.foods`

Theo dõi events qua Kafka UI: http://localhost:8090

## Note

Phải chạy Alembic migrations TRƯỚC khi đăng ký connector — Debezium sẽ fail
nếu các bảng `table.include.list` chưa tồn tại.
