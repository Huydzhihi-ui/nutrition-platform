-- Promote a user to admin role.
-- NOTE: SQLAlchemy stores Python enum NAMES in Postgres ENUM (not values),
-- so we use uppercase 'ADMIN', not 'admin'.
-- API responses still show lowercase ('admin') because StrEnum.__str__ = value.
--
-- Usage:
--   docker exec np-postgres psql -U postgres -d nutrition -c "UPDATE users SET role='ADMIN' WHERE email='catherine@test.com';"
UPDATE users SET role = 'ADMIN' WHERE email = 'catherine@test.com';
SELECT id, email, role FROM users WHERE role = 'ADMIN';
