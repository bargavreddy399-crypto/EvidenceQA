"""Safe schema verification & additive migration helper for SQLite."""
from pathlib import Path
import sys

from sqlalchemy import inspect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import Base, engine, init_db  # noqa: E402


def main():
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    expected = set(Base.metadata.tables.keys())
    missing = expected - existing

    if missing:
        print(f"Creating missing tables: {sorted(missing)}")
        init_db()
    else:
        print("All expected tables already exist.")

    # Verify columns of each table against ORM metadata
    inspector = inspect(engine)
    for table_name, table in Base.metadata.tables.items():
        db_cols = {c["name"] for c in inspector.get_columns(table_name)}
        orm_cols = {c.name for c in table.columns}
        missing_cols = orm_cols - db_cols
        if missing_cols:
            print(f"[WARNING] Table '{table_name}' is missing columns: {sorted(missing_cols)}")
            print("          Add them via ALTER TABLE or backup and recreate the SQLite DB.")
        else:
            print(f"  [OK] {table_name} ({len(db_cols)} columns)")


if __name__ == "__main__":
    main()
