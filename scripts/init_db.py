"""Initialize the EvidenceQA SQLite database."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import init_db  # noqa: E402
from app.models import Base  # noqa: E402


def main():
    init_db()
    tables = sorted(Base.metadata.tables.keys())
    print(f"EvidenceQA database initialized successfully with {len(tables)} tables:")
    for t in tables:
        print(f"  - {t}")


if __name__ == "__main__":
    main()
