# Enum convention - Postgres vs API

SQLAlchemy stores Python enum **names** (uppercase) in Postgres ENUM types.
The API/response layer shows enum **values** (lowercase) because we use
`StrEnum` whose `__str__` returns the value.

| Python enum            | DB column value | API JSON value |
|------------------------|-----------------|----------------|
| `UserRole.USER`        | `'USER'`        | `"user"`       |
| `UserRole.ADMIN`       | `'ADMIN'`       | `"admin"`      |
| `Gender.MALE`          | `'MALE'`        | `"nam"`        |
| `Gender.FEMALE`        | `'FEMALE'`      | `"nu"`         |
| `MealType.BREAKFAST`   | `'BREAKFAST'`   | `"breakfast"`  |
| `ChatRole.USER`        | `'USER'`        | `"user"`       |

## Implication

When writing raw SQL, use **uppercase** names:

```sql
UPDATE users SET role = 'ADMIN' WHERE email = 'foo@bar.com';   -- ✓ correct
UPDATE users SET role = 'admin' WHERE email = 'foo@bar.com';   -- ✗ ERROR: invalid input
```

When using SQLAlchemy ORM, just pass the enum:
```python
user.role = UserRole.ADMIN   # SQLAlchemy handles conversion
```
