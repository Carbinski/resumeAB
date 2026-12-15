"""Deployment health checks use the application's SQLite connection."""

from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from resume_ab.api import create_app
from resume_ab.store import Store
from tests.fakes import ScriptedJudge


def test_health_requires_a_readable_database(tmp_path: Path) -> None:
    with closing(Store(tmp_path / "ladder.db", tmp_path / "blobs")) as store:
        with TestClient(create_app(store, ScriptedJudge())) as client:
            healthy = client.get("/health")
            assert healthy.status_code == 200
            assert healthy.json() == {"ok": True}

            # The connection still works, but a constant SELECT 1 would miss this.
            store._conn.execute("DROP TABLE users")
            unavailable = client.get("/health")
            assert unavailable.status_code == 503
            assert unavailable.json() == {"ok": False}
