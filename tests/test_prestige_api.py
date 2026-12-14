"""POST /prestige returns cached scores and limits live scoring."""

from pathlib import Path

from fastapi.testclient import TestClient

from resume_ab import prestige
from resume_ab.api import create_app
from resume_ab.limits import RateLimiter
from resume_ab.prestige import cache_key, load_cache, save_cache
from resume_ab.store import Store
from tests.fakes import ScriptedJudge


def _client(
    tmp_path: Path, limiter: RateLimiter | None = None
) -> tuple[TestClient, Store]:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    app = create_app(store, ScriptedJudge(), sync=True, rate_limiter=limiter)
    return TestClient(app), store


def _signup(client: TestClient) -> None:
    response = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "discipline": "software",
        },
    )
    assert response.status_code == 200, response.text


def _score_into_cache(score: int = 55):
    calls: list[tuple[str, str, Path]] = []

    def fake(company, major, *, path, refresh=False):
        calls.append((company, major, path))
        key = cache_key(company, major)
        data = load_cache(path)
        assert key is not None
        data["scores"][key] = score
        save_cache(data, path)
        return score, 1.0

    return fake, calls


def test_prestige_requires_a_session(tmp_path: Path):
    client, _store = _client(tmp_path)
    response = client.post(
        "/prestige",
        json={"items": [{"company": "Northwind", "major": "software"}]},
    )
    assert response.status_code == 401


def test_prestige_returns_a_cached_score_without_scoring(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    client, store = _client(tmp_path)
    _signup(client)
    overlay = store.blob_dir.parent / "job-prestige.json"
    save_cache({"rubric": "ten", "scores": {"northwind|software": 42}}, overlay)

    def boom(*_args, **_kwargs):
        raise AssertionError("cached companies must not be scored")

    monkeypatch.setattr("resume_ab.api.score_company", boom)
    response = client.post(
        "/prestige",
        json={"items": [{"company": "Northwind", "major": "software"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"scores": {"northwind|software": 42}}


def test_prestige_scores_a_missing_company(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    client, store = _client(tmp_path)
    _signup(client)
    fake, calls = _score_into_cache()
    monkeypatch.setattr("resume_ab.api.score_company", fake)
    response = client.post(
        "/prestige",
        json={"items": [{"company": "Nestlé", "major": "software"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"scores": {"nestle|software": 55}}
    assert calls[0][2] == store.blob_dir.parent / "job-prestige.json"

    again = client.post(
        "/prestige",
        json={"items": [{"company": "Nestlé", "major": "software"}]},
    )
    assert again.status_code == 200, again.text
    assert again.json() == {"scores": {"nestle|software": 55}}
    assert len(calls) == 1


def test_prestige_skips_an_unknown_major(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    client, _store = _client(tmp_path)
    _signup(client)

    def boom(*_args, **_kwargs):
        raise AssertionError("unknown majors must not be scored")

    monkeypatch.setattr("resume_ab.api.score_company", boom)
    response = client.post(
        "/prestige",
        json={"items": [{"company": "Northwind", "major": "poetry"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"scores": {}}


def test_prestige_counts_failed_scores_toward_the_request_cap(
    tmp_path: Path, monkeypatch
):
    prestige._failures.clear()
    client, _store = _client(tmp_path)
    _signup(client)
    calls: list[str] = []

    def fail(company, major, *, path, refresh=False):
        calls.append(company)
        raise RuntimeError("judge unavailable")

    monkeypatch.setattr("resume_ab.api.score_company", fail)
    items = [
        {"company": f"Company {index}", "major": "software"} for index in range(12)
    ]
    response = client.post("/prestige", json={"items": items})
    assert response.status_code == 200, response.text
    assert response.json() == {"scores": {}}
    assert len(calls) == 8


def test_prestige_does_not_retry_a_recent_failure(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    client, _store = _client(tmp_path)
    _signup(client)
    calls: list[str] = []

    def fail(company, major, *, path, refresh=False):
        calls.append(company)
        raise RuntimeError("judge unavailable")

    monkeypatch.setattr("resume_ab.api.score_company", fail)
    body = {"items": [{"company": "Failing Co", "major": "software"}]}
    assert client.post("/prestige", json=body).status_code == 200
    assert client.post("/prestige", json=body).status_code == 200
    assert calls == ["Failing Co"]


def test_prestige_limits_scoring_requests(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    now = [0.0]
    client, store = _client(tmp_path, RateLimiter(clock=lambda: now[0]))
    _signup(client)
    fake, calls = _score_into_cache(40)
    monkeypatch.setattr("resume_ab.api.score_company", fake)
    for index in range(30):
        response = client.post(
            "/prestige",
            json={"items": [{"company": f"Firm {index}", "major": "software"}]},
        )
        assert response.status_code == 200, response.text
    blocked = client.post(
        "/prestige",
        json={"items": [{"company": "Firm extra", "major": "software"}]},
    )
    assert blocked.status_code == 429
    assert len(calls) == 30

    overlay = store.blob_dir.parent / "job-prestige.json"
    save_cache(
        {
            "rubric": "ten",
            "scores": {
                **load_cache(overlay)["scores"],
                "cached firm|software": 33,
            },
        },
        overlay,
    )
    hit = client.post(
        "/prestige",
        json={"items": [{"company": "Cached Firm", "major": "software"}]},
    )
    assert hit.status_code == 200, hit.text
    assert hit.json() == {"scores": {"cached firm|software": 33}}


def test_prestige_survives_a_corrupt_overlay(tmp_path: Path, monkeypatch):
    prestige._failures.clear()
    client, store = _client(tmp_path)
    _signup(client)
    overlay = store.blob_dir.parent / "job-prestige.json"
    overlay.write_text("{not json", encoding="utf-8")
    fake, calls = _score_into_cache(61)
    monkeypatch.setattr("resume_ab.api.score_company", fake)
    response = client.post(
        "/prestige",
        json={"items": [{"company": "Northwind", "major": "software"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"scores": {"northwind|software": 61}}
    assert len(calls) == 1
