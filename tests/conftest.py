"""Pytest configuration using an isolated temporary SQLite database."""
import os
from pathlib import Path
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

# Configure isolated temp DB & upload folder BEFORE importing app
_TMP_DIR = tempfile.TemporaryDirectory(prefix="evidenceqa_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'test_evidenceqa.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMP_DIR.name, "uploads"))
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-123456"
os.environ["CLOUD_AI_BASE_URL"] = ""
os.environ["CLOUD_AI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from app.database import Base, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


@pytest.fixture(scope="session", autouse=True)
def dispose_engine_on_exit():
    yield
    engine.dispose()
    try:
        _TMP_DIR.cleanup()
    except OSError:
        pass


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str, password: str = "StrongPass123", name: str = "Test User"):
    res = client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": password, "institution": "Test Univ"},
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]
