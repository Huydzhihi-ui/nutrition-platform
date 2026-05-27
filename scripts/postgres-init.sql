-- =============================================================================
-- POSTGRES INIT SCRIPT
-- Runs once on first container boot.
-- Prepares the database for Debezium CDC (logical replication).
-- =============================================================================

-- Replication user for Debezium (separate from app user for security)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'debezium') THEN
        CREATE ROLE debezium WITH LOGIN PASSWORD 'debezium' REPLICATION;
    END IF;
END
$$;

-- Grant the replication user access to the nutrition database
GRANT CONNECT ON DATABASE nutrition TO debezium;
GRANT USAGE ON SCHEMA public TO debezium;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO debezium;

-- Publication: which tables Debezium will track.
-- We declare it now (FOR ALL TABLES) so any table we create later is
-- automatically included. CDC will start producing events once the
-- corresponding tables actually exist (after Alembic migrations run).
CREATE PUBLICATION nutrition_cdc FOR ALL TABLES;

-- Useful extensions (uuid generation, fuzzy text matching for food search)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- =============================================================================
-- Schema is managed by Alembic (backend/alembic). This file only sets up
-- the prerequisites for replication.
-- =============================================================================
