"""Phase 1 tests for health endpoint and SQLite initialization."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.database import check_db_connection, init_db
from app.main import create_app


def test_sqlite_init_and_health_check(tmp_path: Path, monkeypatch) -> None:
    """SQLite initializes cleanly and passes connection check."""
    db_file = tmp_path / "test_expera.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    get_settings.cache_clear()

    resolved = init_db()
    assert resolved == db_file
    assert db_file.exists()
    assert check_db_connection() is True

    get_settings.cache_clear()


def test_health_endpoint(tmp_path: Path, monkeypatch) -> None:
    """GET /api/health returns 200 with connected database status."""
    db_file = tmp_path / "api_health.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "expera-backend"
    assert payload["environment"] == "test"
    assert payload["database"] == "connected"

    get_settings.cache_clear()
