"""Offline benchmark: uv run pytest -q -s tests/test_placement_load.py."""

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from resume_ab.api import create_app
from resume_ab.store import Store
from tests.test_analytics import TOKEN, _upload
from tests.test_api import _GatedJudge, _signup, text_for


class _PacedJudge(_GatedJudge):
    def compare(self, left, right, role_description, *, categories=False):
        time.sleep(0.01)  # Simulate judge latency while the client polls.
        return super().compare(left, right, role_description, categories=categories)


def test_placement_load(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    judge = _PacedJudge()
    app = create_app(store, judge, max_placements=2, analytics_token=TOKEN)
    with TestClient(app) as client:
        _signup(client, "ada@example.test", "Northwind")
        try:
            for i in range(4):
                _upload(client, f"v{i}.txt", text_for(i), draft="false")
            assert judge.wait_for(2)
            assert len(store.incomplete_jobs()) == 8
        finally:
            judge.release()

        deadline = time.monotonic() + 15
        while True:
            assert time.monotonic() < deadline, "placement queue did not drain"
            response = client.get("/versions")
            assert response.status_code == 200
            versions = response.json()
            assert len(versions) == 4
            statuses = {
                version[key]["status"]
                for version in versions
                for key in ("overallStanding", "standing")
            }
            assert "error" not in statuses
            if statuses == {"rated"}:
                break

        # The last worker records its event just after writing the final status.
        while True:
            response = client.get(
                "/analytics", headers={"Authorization": f"Bearer {TOKEN}"}
            )
            assert response.status_code == 200
            summary = response.json()
            if summary["totals"].get("placement.finished") == 8:
                break
            assert time.monotonic() < deadline, "missing placement events"
    store.close()

    placements = summary["placements"]
    reads = next(
        row
        for row in summary["requests"]
        if row["method"] == "GET" and row["path"] == "/versions"
    )
    print(
        json.dumps(
            {
                "placements": placements,
                "judgeErrors": summary["judgeErrors"],
                "reads": reads,
            }
        )
    )
    assert placements["byStatus"] == {"rated": 8}
    assert placements["medianQueueMs"] > 0
    assert placements["medianAgeMs"] >= placements["medianExecutionMs"]
    assert placements["medianExecutionMs"] >= placements["medianRefitMs"] >= 0
    assert not summary["judgeErrors"]
    assert reads["p95Samples"] > 0 and reads["p95Ms"] >= 0
