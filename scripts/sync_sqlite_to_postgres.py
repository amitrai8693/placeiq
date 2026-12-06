"""
Idempotent one-time sync from local backend/placeiq.db (SQLite) to a target PostgreSQL database.
Usage:
    set TARGET_DATABASE_URL=postgresql://...
    ./.venv/Scripts/python.exe scripts/sync_sqlite_to_postgres.py
"""

import os
import sys
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.chdir(BACKEND_DIR)

from app.core.database import Base  # noqa: E402
import app.models  # noqa: E402, F401
import app.models.timscdr  # noqa: E402, F401


def normalize_pg_url(raw: str) -> str:
    url = (raw or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        try:
            import psycopg  # noqa: F401
        except ImportError:
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def main() -> int:
    sqlite_path = os.path.join(BACKEND_DIR, "placeiq.db")
    target_raw = (
        os.environ.get("TARGET_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("POSTGRES_URL")
        or ""
    )
    target_url = normalize_pg_url(target_raw)

    if not target_url or not (target_url.startswith("postgresql://") or target_url.startswith("postgresql+")):
        print("ERROR: Set TARGET_DATABASE_URL (or DATABASE_URL) to a valid postgresql:// URI.")
        return 1

    if not os.path.isfile(sqlite_path):
        print(f"ERROR: Local SQLite DB not found at {sqlite_path}")
        return 1

    src_engine = create_engine(f"sqlite:///{sqlite_path}")
    dst_engine = create_engine(target_url, pool_pre_ping=True)

    Base.metadata.create_all(bind=dst_engine)

    valid_pks: dict[str, set] = {}

    with src_engine.connect() as src_conn, dst_engine.begin() as dst_conn:
        for table in Base.metadata.sorted_tables:
            pk_cols = [c.name for c in table.primary_key.columns]
            single_pk = pk_cols[0] if len(pk_cols) == 1 else None

            existing_count = dst_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            if existing_count > 0:
                print(f"SKIP {table.name}: target already has {existing_count} rows")
                if single_pk:
                    valid_pks[table.name] = {
                        r[0] for r in dst_conn.execute(select(table.c[single_pk])).fetchall()
                    }
                continue

            raw_rows = [dict(r._mapping) for r in src_conn.execute(select(table)).fetchall()]
            if not raw_rows:
                valid_pks[table.name] = set()
                continue

            # Guard against legacy SQLite rows whose FK targets were deleted when PRAGMA foreign_keys was off
            fk_checks = [
                (fk.parent.name, fk.column.table.name, fk.parent.nullable)
                for fk in table.foreign_keys
                if fk.column.table.name in valid_pks
            ]
            clean_rows = []
            for row in raw_rows:
                drop_row = False
                for col_name, target_tbl, is_nullable in fk_checks:
                    val = row.get(col_name)
                    if val is not None and val not in valid_pks[target_tbl]:
                        if is_nullable:
                            row[col_name] = None
                        else:
                            drop_row = True
                            break
                if not drop_row:
                    clean_rows.append(row)

            if not clean_rows:
                valid_pks[table.name] = set()
                continue

            stmt = pg_insert(table).values(clean_rows).on_conflict_do_nothing()
            dst_conn.execute(stmt)
            print(f"SYNC {table.name}: inserted {len(clean_rows)} rows")

            if single_pk:
                valid_pks[table.name] = {r[single_pk] for r in clean_rows}
            if "id" in table.c and getattr(table.c.id.type, "python_type", None) is int:
                dst_conn.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {table.name}), 1), true)"
                    )
                )

    print("DONE: Postgres sync and sequence reset complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
