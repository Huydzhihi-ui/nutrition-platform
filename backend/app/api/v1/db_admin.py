"""SSMS-style DB management endpoints (admin-only).

All endpoints require AdminUser.
Read-only by design: /exec rejects anything that's not a SELECT/EXPLAIN/SHOW/WITH-SELECT.
"""
import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import AdminUser

router = APIRouter()


# ----- Schemas -----

class TableInfo(BaseModel):
    name: str
    schema_name: str
    row_count: int
    size_pretty: str


class ColumnInfo(BaseModel):
    name: str
    data_type: str
    is_nullable: bool
    column_default: str | None
    character_maximum_length: int | None


class IndexInfo(BaseModel):
    name: str
    definition: str


class TableSchema(BaseModel):
    table: str
    columns: list[ColumnInfo]
    indexes: list[IndexInfo]
    primary_keys: list[str]


class RowsResponse(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    total: int
    page: int
    size: int


class ExecRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=10000)


class ExecResponse(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    elapsed_ms: float


# ----- Read-only SQL guard -----
# Allow only the listed prefixes after stripping leading whitespace/comments.
_ALLOWED_PREFIXES = ("select", "with", "explain", "show", "table")
_FORBIDDEN_KEYWORDS = (
    "insert", "update", "delete", "drop", "truncate", "alter", "create",
    "grant", "revoke", "vacuum", "comment", "lock",
    # Tránh side-effect functions
    "pg_sleep", "pg_terminate_backend", "pg_cancel_backend",
)


def _validate_readonly_sql(sql: str) -> str:
    """Return cleaned SQL or raise 400 if not safely read-only."""
    cleaned = re.sub(r"--.*?\n", "\n", sql)        # strip line comments
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.S)  # block comments
    cleaned = cleaned.strip().rstrip(";").strip()

    if not cleaned:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Empty SQL")

    # Detect the first keyword
    first = cleaned.lstrip("(").lstrip().split()[0].lower() if cleaned else ""
    if first not in _ALLOWED_PREFIXES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Read-only mode: only SELECT/WITH/EXPLAIN/SHOW are allowed (got: {first.upper()})",
        )

    lowered = cleaned.lower()
    for kw in _FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", lowered):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Read-only mode: keyword '{kw.upper()}' is not allowed",
            )

    # Soft cap on rows returned to avoid huge payloads
    if "limit" not in lowered:
        cleaned += " LIMIT 1000"
    return cleaned


def _row_to_dict(row, keys: list[str]) -> dict[str, Any]:
    """Serialize a Row to JSON-safe dict (dates → iso, decimals → float)."""
    import datetime as _dt
    import decimal as _dec
    out = {}
    for k, v in zip(keys, row):
        if isinstance(v, (_dt.date, _dt.datetime)):
            out[k] = v.isoformat()
        elif isinstance(v, _dec.Decimal):
            out[k] = float(v)
        elif isinstance(v, (bytes, bytearray)):
            out[k] = v.hex()
        else:
            out[k] = v
    return out


# ----- Endpoints -----

@router.get("/db/tables", response_model=list[TableInfo])
async def list_tables(
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all user-defined tables in the public schema with row count + size."""
    rows = (await db.execute(text("""
        SELECT
            t.table_name,
            t.table_schema,
            COALESCE(s.n_live_tup, 0)::bigint AS row_count,
            pg_size_pretty(pg_total_relation_size(quote_ident(t.table_schema)||'.'||quote_ident(t.table_name))) AS size_pretty
        FROM information_schema.tables t
        LEFT JOIN pg_stat_user_tables s
            ON s.relname = t.table_name AND s.schemaname = t.table_schema
        WHERE t.table_schema = 'public' AND t.table_type = 'BASE TABLE'
        ORDER BY t.table_name
    """))).all()
    return [
        TableInfo(
            name=r[0], schema_name=r[1], row_count=r[2], size_pretty=r[3] or "—",
        ) for r in rows
    ]


@router.get("/db/tables/{table}/schema", response_model=TableSchema)
async def table_schema(
    table: str,
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Columns + indexes + primary key for one table."""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", table):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid table name")

    cols = (await db.execute(text("""
        SELECT column_name, data_type, is_nullable, column_default, character_maximum_length
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = :t
        ORDER BY ordinal_position
    """), {"t": table})).all()
    if not cols:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Table '{table}' not found")

    pks = (await db.execute(text("""
        SELECT a.attname
        FROM pg_index i JOIN pg_attribute a
            ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
        WHERE i.indrelid = to_regclass(:rel) AND i.indisprimary
    """), {"rel": f"public.{table}"})).all()

    idxs = (await db.execute(text("""
        SELECT indexname, indexdef FROM pg_indexes
        WHERE schemaname = 'public' AND tablename = :t
        ORDER BY indexname
    """), {"t": table})).all()

    return TableSchema(
        table=table,
        columns=[
            ColumnInfo(
                name=c[0], data_type=c[1], is_nullable=c[2] == "YES",
                column_default=c[3], character_maximum_length=c[4],
            ) for c in cols
        ],
        primary_keys=[r[0] for r in pks],
        indexes=[IndexInfo(name=r[0], definition=r[1]) for r in idxs],
    )


@router.get("/db/tables/{table}/rows", response_model=RowsResponse)
async def table_rows(
    table: str,
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
):
    """Paginated raw rows from a table."""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", table):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid table name")

    total = (await db.execute(text(f'SELECT COUNT(*) FROM public."{table}"'))).scalar_one()

    offset = (page - 1) * size
    result = await db.execute(text(f'SELECT * FROM public."{table}" ORDER BY 1 OFFSET :o LIMIT :l'),
                              {"o": offset, "l": size})
    keys = list(result.keys())
    rows = [_row_to_dict(r, keys) for r in result.all()]

    return RowsResponse(columns=keys, rows=rows, total=total, page=page, size=size)


@router.post("/db/exec", response_model=ExecResponse)
async def exec_sql(
    payload: ExecRequest,
    _: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Execute read-only SQL (SELECT/WITH/EXPLAIN/SHOW only).

    Reject keywords that mutate state. Auto-add LIMIT 1000 if not present.
    """
    import time
    cleaned = _validate_readonly_sql(payload.sql)

    t0 = time.perf_counter()
    try:
        result = await db.execute(text(cleaned))
    except Exception as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"SQL error: {e}")
    elapsed = (time.perf_counter() - t0) * 1000

    keys = list(result.keys()) if result.returns_rows else []
    rows = [_row_to_dict(r, keys) for r in result.all()] if result.returns_rows else []
    return ExecResponse(columns=keys, rows=rows, row_count=len(rows), elapsed_ms=round(elapsed, 2))
