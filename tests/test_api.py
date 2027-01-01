import sqlite3
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resume_ab.api import create_app, placement_limit
from resume_ab.categories import FIELD_DESCRIPTIONS
from resume_ab.cohort import FIELD_IDS, MATCH_BUDGET, OVERALL_POOL, field_pool
from resume_ab.place import rescore_categories, select_category_anchor
from resume_ab.present import version_payload
from resume_ab.store import Store
from resume_ab.textlog import configure_text_log
from tests.fakes import ScriptedJudge

CATEGORIES = {"impact", "depth", "leadership", "fit", "trajectory", "clarity"}

RESUME = """Ada Lovelace
ada.lovelace@example.test
(415) 555-0199
18 Birch Street
Austin, TX 78701
https://linkedin.com/in/ada
github.com/ada/ranking

Software engineer intern

Experience
- Intern at Northwind Labs. Cut p95 latency from 900ms to 240ms on the list endpoint.
- Built a queue for index rebuilds used by two campus departments.
Education
- State university, computer science, expected 2027.
"""

SECOND = """Grace Hopper
grace.hopper@example.test
212-555-0133
9 Harbor Lane
Boston, MA 02115

Software engineer intern

Experience
- Intern at Harbor & Finch. Shipped a seller checklist used by 1200 signups.
- Rewrote a flaky test suite so the main branch stayed green.
Education
- State university, computer science, expected 2026.
"""


def _client(tmp_path: Path) -> tuple[TestClient, ScriptedJudge, Store]:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    judge = ScriptedJudge()
    app = create_app(store, judge, sync=True)
    return TestClient(app), judge, store


def _signup(
    client: TestClient, email: str, company: str, discipline: str = "software"
) -> None:
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace" if "ada" in email else "Grace Hopper",
            "company": company,
            "discipline": discipline,
        },
    )
    assert response.status_code == 200, response.text


def test_upload_redacts_before_the_judge_and_stays_under_the_match_budget(
    tmp_path: Path,
):
    text_log = configure_text_log(tmp_path / "data")
    client, judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")

    response = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"note": "First version", "draft": "false"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["label"] == "v1"
    assert body["standing"]["status"] == "rated"
    assert 1 <= body["standing"]["matchesPlayed"] <= MATCH_BUDGET
    assert body["standing"]["band"]
    assert set(body["categories"]) == CATEGORIES
    assert "ada.lovelace@example.test" not in response.text
    assert "555-0199" not in response.text

    pool_calls = [call for call in judge.calls if not call[2]]
    category_calls = [call for call in judge.calls if call[2]]
    assert 1 <= len(pool_calls) <= MATCH_BUDGET * 2
    assert len(category_calls) == 1
    assert all(not categories for _left, _right, categories in pool_calls)
    blob = "\n".join(judge.seen)
    assert "ada.lovelace@example.test" not in blob
    assert "Ada Lovelace" not in blob
    assert "Birch Street" not in blob
    assert "Northwind Labs" in blob
    assert "linkedin.com" not in blob

    stored = store.get_resume(body["id"])
    assert stored is not None
    assert stored.redacted_text is not None
    assert "ada.lovelace@example.test" not in stored.redacted_text
    logged = text_log.read_text(encoding="utf-8")
    assert "extracted" in logged
    redacted_log = logged.split(" redacted ", 1)[1]
    assert "ada.lovelace@example.test" not in redacted_log
    assert "Northwind Labs" in redacted_log


def test_category_scores_sit_on_the_headline(tmp_path: Path):
    client, judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    first = client.post(
        "/versions",
        files={"file": ("one.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert first.status_code == 200, first.text
    body = first.json()
    resume_id = body["id"]
    stored = store.get_resume(resume_id)
    assert stored is not None and stored.user_id is not None
    assert store.previous_published(stored.user_id, stored.created_at) is None
    assert set(body["categories"]) == CATEGORIES
    _assert_categories_match_headline(store, resume_id, body)

    pool_id = field_pool("software")
    outcomes = []
    for opponent_id, probability in store.match_outcomes(pool_id, resume_id):
        opponent = store.get_resume(opponent_id)
        if opponent is not None and opponent.anchor_slot is not None:
            outcomes.append((opponent_id, probability))
    assert outcomes
    assert all(
        probability == pytest.approx(judge.probability) for _id, probability in outcomes
    )
    anchors = [
        candidate
        for candidate in store.candidates(pool_id)
        if candidate.anchor_slot is not None
    ]
    headline = store.memberships_for(resume_id)[OVERALL_POOL].elo
    expected = select_category_anchor(anchors, headline, outcomes)
    assert expected is not None
    anchor = store.get_resume(expected.id)
    assert anchor is not None and anchor.is_synthetic
    category_calls = [call for call in judge.calls if call[2]]
    assert len(category_calls) == 1
    left, right, _categories = category_calls[0]
    assert left == stored.redacted_text
    assert right == anchor.redacted_text
    assert right != stored.redacted_text

    calls_after_first = len(judge.calls)
    second = client.post(
        "/versions",
        files={"file": ("two.txt", SECOND.encode(), "text/plain")},
        data={"note": "Added a metric", "draft": "false"},
    )
    assert second.status_code == 200, second.text
    later = second.json()
    assert later["label"] == "v2"
    assert set(later["categories"]) == CATEGORIES
    second_resume = store.get_resume(later["id"])
    assert second_resume is not None and second_resume.redacted_text is not None
    _assert_categories_match_headline(store, later["id"], later)

    second_category_calls = [
        call for call in judge.calls[calls_after_first:] if call[2]
    ]
    assert len(second_category_calls) == 1
    assert second_category_calls[0][0] == second_resume.redacted_text
    assert second_category_calls[0][1] == stored.redacted_text
    assert len(judge.calls) - calls_after_first <= MATCH_BUDGET * 2 + 1


def _assert_categories_match_headline(store: Store, resume_id: str, body: dict) -> None:
    headline = store.memberships_for(resume_id)[OVERALL_POOL].elo
    scores = store.category_scores(resume_id)
    assert set(scores) == CATEGORIES
    assert sum(scores.values()) / len(scores) == pytest.approx(headline)
    for elo in scores.values():
        assert elo == pytest.approx(headline)
        assert abs(elo - headline) <= 200
    assert all(
        value == body["ratings"]["overall"] for value in body["categories"].values()
    )


def test_inflated_categories_recenter_and_rescore_from_the_cache(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    resume_id = uploaded.json()["id"]
    inflated = {category_id: 1500.0 for category_id in CATEGORIES}
    inflated["impact"] = 1800.0
    store.set_categories(resume_id, inflated)
    resume = store.get_resume(resume_id)
    assert resume is not None
    shown = version_payload(store, resume)
    headline = shown["ratings"]["overall"]
    assert shown["categories"]["impact"] == headline + 200
    for category_id, value in shown["categories"].items():
        if category_id == "impact":
            continue
        assert value == headline - 40

    rescore_categories(store)
    _assert_categories_match_headline(
        store, resume_id, client.get("/versions").json()[0]
    )


class _CategoryFailJudge(ScriptedJudge):
    def compare(self, left, right, role_description, *, categories: bool = False):
        if categories:
            raise RuntimeError("category judge failed")
        return super().compare(left, right, role_description, categories=categories)


class _CategoryGate(ScriptedJudge):
    """Holds the quality-score comparison until released. Ladder matches finish immediately."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()

    def compare(self, left, right, role_description, *, categories: bool = False):
        if categories:
            self.started.set()
            if not self.release.wait(15):
                raise TimeoutError("category gate was not released")
        return super().compare(left, right, role_description, categories=categories)


def test_category_scores_land_before_the_major_is_rated(tmp_path: Path):
    """A rated major is what makes the page stop polling, so scores must already be stored."""
    judge = _CategoryGate()
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    client = TestClient(create_app(store, judge, sync=False))
    _signup(client, "ada@example.test", "Northwind")
    try:
        response = client.post(
            "/versions",
            files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
            data={"draft": "false"},
        )
        assert response.status_code == 200, response.text
        assert judge.started.wait(10), "category scoring never started"
        deadline = time.monotonic() + 0.4
        while time.monotonic() < deadline:
            body = client.get("/versions").json()[0]
            assert body["standing"]["status"] != "rated"
            assert body["categories"] == {}
            time.sleep(0.05)
        judge.release.set()
        deadline = time.monotonic() + 10
        body = client.get("/versions").json()[0]
        while time.monotonic() < deadline:
            body = client.get("/versions").json()[0]
            if (
                body["standing"]["status"] == "rated"
                and set(body["categories"]) == CATEGORIES
            ):
                break
            time.sleep(0.05)
        assert body["standing"]["status"] == "rated"
        assert set(body["categories"]) == CATEGORIES
    finally:
        judge.release.set()


def test_category_failure_leaves_a_rated_version_without_scores(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    client = TestClient(create_app(store, _CategoryFailJudge(), sync=True))
    _signup(client, "ada@example.test", "Northwind")
    response = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["standing"]["status"] == "rated"
    assert body["categories"] == {}


def test_second_version_learns_categories_and_a_unique_company_is_visible(
    tmp_path: Path,
):
    client, judge, _store = _client(tmp_path)
    _signup(client, "ada@example.test", "Only Clinic")
    first = client.post(
        "/versions",
        files={"file": ("one.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert first.status_code == 200, first.text
    calls_after_first = len(judge.calls)

    second = client.post(
        "/versions",
        files={"file": ("two.txt", SECOND.encode(), "text/plain")},
        data={"note": "Added a metric", "draft": "false"},
    )
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["label"] == "v2"
    assert set(body["categories"]) == {
        "impact",
        "depth",
        "leadership",
        "fit",
        "trajectory",
        "clarity",
    }
    category_calls = [call for call in judge.calls[calls_after_first:] if call[2]]
    assert len(category_calls) == 1
    assert len(judge.calls) - calls_after_first <= MATCH_BUDGET * 2 + 1

    first_id = first.json()["id"]
    assert first_id in _store.played_with(OVERALL_POOL, body["id"])
    lab = client.post("/compare", json={"aId": first_id, "bId": body["id"]})
    assert lab.status_code == 200
    assert {item["id"] for item in lab.json()["categories"]} == CATEGORIES

    other = TestClient(client.app)
    _signup(other, "grace@example.test", "Tiny Bank")
    peer = other.post(
        "/versions",
        files={"file": ("peer.txt", SECOND.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert peer.status_code == 200, peer.text
    standing = peer.json()["standing"]
    assert "widened" not in standing
    assert any(card["company"] == "Only Clinic" for card in standing["neighbors"])


def test_delete_removes_text_and_the_public_card(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    resume_id = uploaded.json()["id"]
    assert _kept_files(store) == []

    other = TestClient(client.app)
    _signup(other, "grace@example.test", "Harbor")
    other.post(
        "/versions",
        files={"file": ("two.txt", SECOND.encode(), "text/plain")},
        data={"draft": "false"},
    )

    deleted = client.delete("/me")
    assert deleted.status_code == 200
    assert client.get("/me").status_code == 401
    gone = store.get_resume(resume_id)
    assert gone is not None
    assert gone.redacted_text is None
    assert gone.tombstoned

    refreshed = other.get("/versions")
    assert refreshed.status_code == 200
    neighbors = refreshed.json()[0]["standing"]["neighbors"]
    assert all(card["company"] != "Northwind" for card in neighbors)


def _kept_files(store: Store) -> list[Path]:
    return [path for path in store.blob_dir.rglob("*") if path.is_file()]


def test_login_and_private_versions(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    client.post("/auth/logout")
    denied = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
    )
    assert denied.status_code == 401

    wrong = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": "nope-nope"}
    )
    assert wrong.status_code == 401
    ok = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": "correct-horse"}
    )
    assert ok.status_code == 200
    assert ok.json()["discipline"] == "software"

    other = TestClient(client.app)
    _signup(other, "grace@example.test", "Harbor")
    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    resume_id = uploaded.json()["id"]
    hidden = other.post(f"/versions/{resume_id}/publish")
    assert hidden.status_code == 404


def test_named_upload_and_delete_one_resume(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")

    named = client.post(
        "/versions",
        files={"file": ("summer-intern.txt", RESUME.encode(), "text/plain")},
        data={"label": "Summer intern", "draft": "false"},
    )
    assert named.status_code == 200, named.text
    body = named.json()
    assert body["label"] == "Summer intern"
    resume_id = body["id"]
    stored = store.get_resume(resume_id)
    assert stored is not None
    digest = stored.content_sha256
    matches = store._conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE left_sha = ? OR right_sha = ?",
        (digest, digest),
    ).fetchone()["n"]
    assert matches > 0

    stranger = TestClient(client.app)
    assert stranger.delete(f"/versions/{resume_id}").status_code == 401
    _signup(stranger, "grace@example.test", "Harbor")
    assert stranger.delete(f"/versions/{resume_id}").status_code == 404
    assert client.delete("/versions/anchor-intern-0").status_code == 404
    anchor = store.get_resume("anchor-intern-0")
    assert anchor is not None and anchor.redacted_text

    deleted = client.delete(f"/versions/{resume_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True}
    assert client.get("/versions").json() == []
    me = client.get("/me")
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.test"

    gone = store.get_resume(resume_id)
    assert gone is not None
    assert gone.tombstoned
    assert gone.redacted_text is None
    assert gone.content_sha256 == digest
    still = store._conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE left_sha = ? OR right_sha = ?",
        (digest, digest),
    ).fetchone()["n"]
    assert still == matches

    draft = client.post(
        "/versions",
        files={"file": ("campus-rewrite.txt", SECOND.encode(), "text/plain")},
        data={"label": "Campus rewrite", "draft": "true"},
    )
    assert draft.status_code == 200, draft.text
    assert draft.json()["label"] == "Campus rewrite"
    assert client.get("/versions").json() == []
    published = client.post(f"/versions/{draft.json()['id']}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["label"] == "Campus rewrite"
    assert [item["label"] for item in client.get("/versions").json()] == [
        "Campus rewrite"
    ]

    longer = RESUME.replace(
        "Software engineer intern",
        "Software engineer intern\n- Kept a lab notebook for the ranking study.\n",
    )
    capped = client.post(
        "/versions",
        files={"file": ("long-name.txt", longer.encode(), "text/plain")},
        data={"label": "L" * 90, "draft": "false"},
    )
    assert capped.status_code == 200, capped.text
    assert capped.json()["label"] == "L" * 80


def test_rename_after_upload_keeps_the_score(tmp_path: Path):
    client, judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")

    uploaded = client.post(
        "/versions",
        files={"file": ("summer-intern.txt", RESUME.encode(), "text/plain")},
        data={"label": "v1", "note": "First pass", "draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    before = uploaded.json()
    resume_id = before["id"]
    stored = store.get_resume(resume_id)
    assert stored is not None
    digest = stored.content_sha256
    text = stored.redacted_text
    matches = store._conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE left_sha = ? OR right_sha = ?",
        (digest, digest),
    ).fetchone()["n"]
    calls = len(judge.calls)

    renamed = client.patch(
        f"/versions/{resume_id}", json={"label": "  Summer intern  "}
    )
    assert renamed.status_code == 200, renamed.text
    body = renamed.json()
    assert body["label"] == "Summer intern"
    assert body["id"] == resume_id
    assert body["note"] == "First pass"
    assert body["fileName"] == before["fileName"]
    assert body["uploadedAt"] == before["uploadedAt"]
    assert body["ratings"] == before["ratings"]
    assert body["standing"]["status"] == before["standing"]["status"]
    fresh = store.get_resume(resume_id)
    assert fresh is not None
    assert fresh.label == "Summer intern"
    assert fresh.redacted_text == text
    assert fresh.content_sha256 == digest
    assert fresh.published
    assert not fresh.tombstoned
    still = store._conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE left_sha = ? OR right_sha = ?",
        (digest, digest),
    ).fetchone()["n"]
    assert still == matches
    assert len(judge.calls) == calls
    assert [item["label"] for item in client.get("/versions").json()] == [
        "Summer intern"
    ]

    same = client.patch(f"/versions/{resume_id}", json={"label": "Summer intern"})
    assert same.status_code == 200
    assert same.json()["label"] == "Summer intern"

    for blank in ("", "   ", "\n\t", "\x00"):
        refused = client.patch(f"/versions/{resume_id}", json={"label": blank})
        assert refused.status_code == 400, blank
        assert refused.json()["detail"] == "Name this résumé."
    assert store.get_resume(resume_id).label == "Summer intern"

    messy = client.patch(f"/versions/{resume_id}", json={"label": "Fall\r\nterm\x00"})
    assert messy.status_code == 200, messy.text
    assert messy.json()["label"] == "Fallterm"
    assert "\n" not in messy.json()["label"]

    capped = client.patch(f"/versions/{resume_id}", json={"label": "N" * 90})
    assert capped.status_code == 200, capped.text
    assert capped.json()["label"] == "N" * 80

    huge = client.patch(f"/versions/{resume_id}", json={"label": "n" * 2_001})
    assert huge.status_code == 422
    missing = client.patch(f"/versions/{resume_id}", json={})
    assert missing.status_code == 422
    assert store.get_resume(resume_id).label == "N" * 80

    stranger = TestClient(client.app)
    assert (
        stranger.patch(f"/versions/{resume_id}", json={"label": "Stolen"}).status_code
        == 401
    )
    _signup(stranger, "grace@example.test", "Harbor")
    assert (
        stranger.patch(f"/versions/{resume_id}", json={"label": "Stolen"}).status_code
        == 404
    )
    assert (
        stranger.patch(f"/versions/{resume_id}", json={"label": " "}).status_code == 404
    )
    assert store.get_resume(resume_id).label == "N" * 80

    anchor = store.get_resume("anchor-intern-0")
    assert anchor is not None
    assert (
        client.patch("/versions/anchor-intern-0", json={"label": "Stolen"}).status_code
        == 404
    )
    assert (
        client.patch("/versions/does-not-exist", json={"label": "Nope"}).status_code
        == 404
    )
    assert store.get_resume("anchor-intern-0").label == anchor.label
    assert store.get_resume("anchor-intern-0").redacted_text == anchor.redacted_text

    freed = client.post(
        "/versions",
        files={"file": ("next.txt", _variant("next"), "text/plain")},
        data={"draft": "false"},
    )
    assert freed.status_code == 200, freed.text
    assert freed.json()["label"] == "v1"

    duplicate = client.post(
        "/versions",
        files={"file": ("copy.txt", _variant("copy"), "text/plain")},
        data={"label": "N" * 80, "draft": "false"},
    )
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["label"] == "N" * 80

    draft = client.post(
        "/versions",
        files={"file": ("campus-rewrite.txt", _variant("draft"), "text/plain")},
        data={"label": "Scratch", "draft": "true"},
    )
    assert draft.status_code == 200, draft.text
    draft_id = draft.json()["id"]
    renamed_draft = client.patch(
        f"/versions/{draft_id}", json={"label": "Campus rewrite"}
    )
    assert renamed_draft.status_code == 200, renamed_draft.text
    assert renamed_draft.json()["label"] == "Campus rewrite"
    assert draft_id not in {item["id"] for item in client.get("/versions").json()}
    published = client.post(f"/versions/{draft_id}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["label"] == "Campus rewrite"

    deleted = client.delete(f"/versions/{resume_id}")
    assert deleted.status_code == 200
    assert (
        client.patch(f"/versions/{resume_id}", json={"label": "Gone"}).status_code
        == 404
    )
    gone = store.get_resume(resume_id)
    assert gone is not None and gone.label in (None, "")


def _variant(marker: str) -> bytes:
    return RESUME.replace(
        "- Built a queue for index rebuilds used by two campus departments.",
        f"- Built a queue for index rebuilds used by two campus departments.\n- Note {marker}.",
    ).encode()


def test_auto_labels_skip_names_still_on_the_ladder(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")

    def upload(name: str, marker: str, **data: str):
        response = client.post(
            "/versions",
            files={"file": (name, _variant(marker), "text/plain")},
            data=data,
        )
        assert response.status_code == 200, response.text
        return response.json()

    named = upload("named.txt", "named", label="v2", draft="false")
    assert named["label"] == "v2"
    automatic = upload("auto.txt", "auto", draft="false")
    assert automatic["label"] == "v1"

    draft = upload("draft.txt", "draft", draft="true")
    assert draft["label"] == "Draft"
    stored = store.get_resume(draft["id"])
    assert stored is not None and stored.label is None
    published = client.post(f"/versions/{draft['id']}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["label"] == "v3"

    explicit = upload("explicit.txt", "explicit", label="Draft", draft="true")
    assert explicit["label"] == "Draft"
    kept = client.post(f"/versions/{explicit['id']}/publish")
    assert kept.status_code == 200, kept.text
    assert kept.json()["label"] == "Draft"

    deleted = client.delete(f"/versions/{automatic['id']}")
    assert deleted.status_code == 200
    reused = upload("reused.txt", "reused", draft="false")
    assert reused["label"] == "v1"
    labels = [item["label"] for item in client.get("/versions").json()]
    assert labels.count("v1") == 1
    assert labels.count("v2") == 1
    assert labels.count("v3") == 1


def test_overflow_keeps_the_rating_and_drops_the_oldest_text(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    user = store.create_user(
        email="ada@example.test",
        password="correct-horse",
        name_on_resume="Ada Lovelace",
        level="intern",
        industry="software",
        company="Northwind",
    )
    ids = []
    for index in range(21):
        resume, created = store.add_resume(
            user=user,
            file_name=f"v{index}.txt",
            source_type="plain",
            redacted_text=f"Experience\n- Version {index} at Northwind Labs with enough text to store.\n",
            note="",
            published=True,
        )
        assert created
        ids.append(resume.id)

    oldest = store.get_resume(ids[0])
    newest = store.get_resume(ids[-1])
    assert oldest is not None and newest is not None
    assert oldest.redacted_text is None
    assert oldest.purged
    assert newest.redacted_text is not None
    assert newest.label == "v21"


def _profile(company: str, discipline: str = "software") -> dict:
    return {
        "nameOnResume": "Ada Lovelace",
        "company": company,
        "discipline": discipline,
    }


def test_discipline_is_required_and_copied_onto_the_resume(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    missing = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
        },
    )
    assert missing.status_code == 422

    created = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "discipline": "software",
        },
    )
    assert created.status_code == 200, created.text
    assert created.json()["discipline"] == "software"
    assert created.json()["scoresPublic"] is False
    assert "industry" not in created.json()
    assert "level" not in created.json()
    assert "focus" not in created.json()

    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"note": "First version", "draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    body = uploaded.json()
    assert "industry" not in body
    assert body["company"] == "Northwind"
    assert body["discipline"] == "software"
    assert body["fields"]["software"]["status"] == "rated"
    overall = store.memberships_for(body["id"])[OVERALL_POOL]
    major = store.memberships_for(body["id"])[field_pool("software")]
    assert overall.status == "rated"
    assert major.status == "rated"
    assert body["ratings"]["overall"] == round(overall.elo)
    assert body["fields"]["software"]["elo"] == round(major.elo)
    assert body["overallStanding"]["status"] == "rated"
    assert body["fields"]["aerospace"]["elo"] is None
    assert "roleStatus" not in body

    moved = client.patch("/me", json=_profile("Other Co", "aerospace"))
    assert moved.status_code == 200, moved.text
    assert moved.json()["discipline"] == "aerospace"

    rejected = client.patch("/me", json=_profile("Other Co", "flight"))
    assert rejected.status_code == 400
    assert client.get("/me").json()["discipline"] == "aerospace"

    uploaded_next = client.post(
        "/versions",
        files={"file": ("next.txt", SECOND.encode(), "text/plain")},
        data={"note": "After the profile edit", "draft": "false"},
    )
    assert uploaded_next.status_code == 200, uploaded_next.text
    fresh = uploaded_next.json()
    assert fresh["company"] == "Other Co"
    assert fresh["discipline"] == "aerospace"
    assert fresh["fields"]["aerospace"]["status"] == "rated"

    versions = client.get("/versions").json()
    assert versions[0]["discipline"] == "software"
    assert versions[0]["company"] == "Northwind"
    assert versions[0]["fields"]["software"]["standing"]["status"] == "rated"
    assert "standing" not in versions[0]["fields"]["aerospace"]
    assert versions[1]["id"] == fresh["id"]
    assert versions[1]["discipline"] == "aerospace"
    assert versions[1]["fields"]["aerospace"]["standing"]["status"] == "rated"
    assert "standing" not in versions[1]["fields"]["software"]


def test_unrated_discipline_does_not_borrow_the_headline_elo(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    first = client.post(
        "/versions",
        files={"file": ("one.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    second = client.post(
        "/versions",
        files={"file": ("two.txt", SECOND.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    left = first.json()
    right = second.json()
    assert left["fields"]["aerospace"]["elo"] is None
    assert right["fields"]["aerospace"]["elo"] is None
    assert isinstance(left["ratings"]["overall"], int)
    assert left["overallStanding"]["status"] == "rated"
    assert OVERALL_POOL in store.memberships_for(left["id"])
    assert store.memberships_for(left["id"])[field_pool("software")].status == "rated"
    assert "intern" not in store.memberships_for(left["id"])
    assert "newgrad" not in store.memberships_for(left["id"])

    compared = client.post(
        "/compare",
        json={"aId": left["id"], "bId": right["id"], "role": "aerospace"},
    )
    assert compared.status_code == 200, compared.text
    body = compared.json()
    assert body["role"] == "aerospace"
    assert body["eloA"] is None
    assert body["eloB"] is None
    assert isinstance(body["pB"], float)

    headline = client.post(
        "/compare",
        json={"aId": left["id"], "bId": right["id"], "role": "software"},
    )
    assert headline.status_code == 200, headline.text
    headline_body = headline.json()
    assert headline_body["eloA"] == headline_body["a"]["fields"]["software"]["elo"]
    assert headline_body["eloB"] == headline_body["b"]["fields"]["software"]["elo"]

    rated_left = client.post(f"/versions/{left['id']}/fields/aerospace")
    rated_right = client.post(f"/versions/{right['id']}/fields/aerospace")
    assert rated_left.status_code == 200, rated_left.text
    assert rated_right.status_code == 200, rated_right.text
    placed = client.post(
        "/compare",
        json={"aId": left["id"], "bId": right["id"], "role": "aerospace"},
    )
    assert placed.status_code == 200, placed.text
    placed_body = placed.json()
    assert placed_body["a"]["fields"]["aerospace"]["status"] == "rated"
    assert placed_body["eloA"] == placed_body["a"]["fields"]["aerospace"]["elo"]
    assert placed_body["eloB"] == placed_body["b"]["fields"]["aerospace"]["elo"]
    assert isinstance(placed_body["eloA"], int)


def test_unknown_discipline_is_rejected_and_a_second_rate_does_not_call_the_judge(
    tmp_path: Path,
):
    client, judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    resume_id = uploaded.json()["id"]
    assert "software" in FIELD_IDS
    assert "mechanical" in FIELD_IDS
    assert "ai" not in FIELD_IDS
    assert FIELD_DESCRIPTIONS["software"].startswith("Software engineer.")
    categories_before = set(store.category_scores(resume_id))

    before = len(judge.calls)
    rated = client.post(f"/versions/{resume_id}/fields/mechanical")
    assert rated.status_code == 200, rated.text
    payload = rated.json()
    assert payload["fields"]["mechanical"]["status"] == "rated"
    assert isinstance(payload["fields"]["mechanical"]["elo"], int)
    assert len(judge.calls) > before
    assert all(not call[2] for call in judge.calls[before:])
    assert set(store.category_scores(resume_id)) == categories_before

    after = len(judge.calls)
    unknown = client.post(f"/versions/{resume_id}/fields/nope")
    assert unknown.status_code == 404
    again = client.post(f"/versions/{resume_id}/fields/mechanical")
    assert again.status_code == 200
    assert len(judge.calls) == after


def test_focus_column_migration_is_safe_to_repeat(tmp_path: Path):
    database = tmp_path / "ladder.db"
    connection = sqlite3.connect(database)
    connection.execute(
        """
        CREATE TABLE users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            name_on_resume TEXT NOT NULL,
            level TEXT NOT NULL,
            industry TEXT NOT NULL,
            company TEXT,
            created_at TEXT NOT NULL,
            deleted_at TEXT
        )
        """
    )
    connection.execute(
        """
        INSERT INTO users (
            id, email, password_hash, name_on_resume, level, industry, company, created_at
        ) VALUES ('user-1', 'ada@example.test', 'hash', 'Ada Lovelace', 'intern', 'software', 'Northwind', '2026-01-01T00:00:00+00:00')
        """
    )
    connection.commit()
    connection.close()

    store = Store(database, tmp_path / "blobs")
    store.close()
    store = Store(database, tmp_path / "blobs")
    existing = store.get_user("user-1")
    assert existing is not None
    assert existing.focus == ""
    assert existing.discipline == ""
    assert existing.scores_public is False
    created = store.create_user(
        email="grace@example.test",
        password="correct-horse",
        name_on_resume="Grace Hopper",
        level="intern",
        industry="biotech",
        company=None,
        focus="bme",
        discipline="biomedical",
    )
    assert created.focus == "bme"
    assert created.discipline == "biomedical"
    store.close()


def test_friends_see_discipline_scores_only_after_they_connect_or_scores_are_public(
    tmp_path: Path,
):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    uploaded = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    headline = uploaded.json()["fields"]["software"]["elo"]
    overall_elo = uploaded.json()["ratings"]["overall"]
    assert isinstance(headline, int)
    assert isinstance(overall_elo, int)

    grace = TestClient(client.app)
    _signup(grace, "grace@example.test", "Harbor")
    found = client.get("/people", params={"q": "Grace"})
    assert found.status_code == 200, found.text
    matches = found.json()
    assert len(matches) == 1
    assert matches[0]["name"] == "Grace Hopper"
    assert "email" not in matches[0]
    assert "scores" not in matches[0]
    grace_id = matches[0]["id"]

    stranger = TestClient(client.app)
    assert stranger.get("/people", params={"q": "Ada"}).status_code == 401

    hidden = grace.get(f"/people/{_me_id(store, 'ada@example.test')}")
    assert hidden.status_code == 200, hidden.text
    assert "scores" not in hidden.json()
    assert "email" not in hidden.json()

    ada_id = hidden.json()["id"]
    requested = grace.post(f"/people/{ada_id}/request")
    assert requested.status_code == 200, requested.text
    assert requested.json()["connection"] == "outgoing"
    assert "scores" not in grace.get(f"/people/{ada_id}").json()

    incoming = client.get("/people/connections").json()["incoming"]
    assert [person["id"] for person in incoming] == [grace_id]
    accepted = client.post(f"/people/{grace_id}/accept")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["connection"] == "connected"
    visible = grace.get(f"/people/{ada_id}").json()
    software = next(score for score in visible["scores"] if score["id"] == "software")
    overall_score = next(
        score for score in visible["scores"] if score["id"] == "overall"
    )
    aerospace = next(score for score in visible["scores"] if score["id"] == "aerospace")
    assert visible["discipline"] == "software"
    assert software["elo"] == headline
    assert software["status"] == "rated"
    assert overall_score["elo"] == overall_elo
    assert overall_score["status"] == "rated"
    assert aerospace["status"] == "not_rated"
    assert "categories" not in visible
    friend = grace.get("/people", params={"q": "Ada"}).json()[0]
    assert (
        next(score["elo"] for score in friend["scores"] if score["id"] == "software")
        == headline
    )

    withdrawn = client.delete(f"/people/{grace_id}")
    assert withdrawn.status_code == 200
    assert "scores" not in grace.get(f"/people/{ada_id}").json()
    private = grace.get("/people", params={"q": "Ada"}).json()[0]
    assert private["name"] == "Ada Lovelace"
    assert private["id"] == ada_id
    assert "scores" not in private

    grace.patch("/me/scores", json={"public": True})
    public = client.get(f"/people/{grace_id}").json()
    assert public["scoresPublic"] is True
    assert "scores" in public
    public_search = client.get("/people", params={"q": "Grace"}).json()[0]
    assert public_search["name"] == "Grace Hopper"
    assert "scores" in public_search

    client.delete("/me")
    assert grace.get("/people/connections").json() == {
        "incoming": [],
        "outgoing": [],
        "connected": [],
    }
    assert grace.get("/people", params={"q": "Ada"}).json() == []


def test_crossed_connection_requests_end_as_one_accepted_pair(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    grace = TestClient(client.app)
    _signup(grace, "grace@example.test", "Harbor")
    other = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store._conn.execute("PRAGMA busy_timeout = 3000")
    other._conn.execute("PRAGMA busy_timeout = 3000")
    ada_id = _me_id(store, "ada@example.test")
    grace_id = _me_id(store, "grace@example.test")
    barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def ask(source: Store, left: str, right: str) -> None:
        barrier.wait()
        try:
            source.request_connection(left, right)
        except BaseException as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=ask, args=(store, ada_id, grace_id)),
        threading.Thread(target=ask, args=(other, grace_id, ada_id)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()
    other.close()
    assert errors == []
    row = store.connection_row(ada_id, grace_id)
    assert row is not None
    assert row["status"] == "accepted"


def _me_id(store: Store, email: str) -> str:
    row = store._conn.execute(
        "SELECT id FROM users WHERE email = ?", (email,)
    ).fetchone()
    assert row is not None
    return row["id"]


def test_placement_limit_rejects_a_bad_env_and_keeps_the_default(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("LADDER_MAX_PLACEMENTS", raising=False)
    assert placement_limit() == 2
    monkeypatch.setenv("LADDER_MAX_PLACEMENTS", "4")
    assert placement_limit() == 4
    monkeypatch.setenv("LADDER_MAX_PLACEMENTS", "0")
    assert placement_limit() == 2
    monkeypatch.setenv("LADDER_MAX_PLACEMENTS", "nope")
    assert placement_limit() == 2
    assert placement_limit(1) == 1
    assert placement_limit(0) == 2
    assert placement_limit(10_000) == 32
    monkeypatch.setenv("LADDER_MAX_PLACEMENTS", "100")
    assert placement_limit() == 32


class _GatedJudge:
    """Blocks inside compare until release, and records how many overlap."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._script_lock = threading.Lock()
        self._gate = threading.Event()
        self._scripted = ScriptedJudge()
        self.in_flight = 0
        self.max_seen = 0
        self.entries = 0

    def compare(self, left, right, role_description, *, categories: bool = False):
        with self._lock:
            self.in_flight += 1
            self.entries += 1
            self.max_seen = max(self.max_seen, self.in_flight)
        try:
            if not self._gate.wait(15):
                raise TimeoutError("placement gate was not released")
            with self._script_lock:
                return self._scripted.compare(
                    left, right, role_description, categories=categories
                )
        finally:
            with self._lock:
                self.in_flight -= 1

    def release(self) -> None:
        self._gate.set()

    def wait_for(self, count: int, timeout: float = 5) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self.in_flight >= count:
                    return True
            time.sleep(0.01)
        return False


def text_for(index: int) -> str:
    return (
        RESUME
        + f"\n- Project {index} shipped a campus tool used by {index + 12} students.\n"
    )


def test_a_burst_of_uploads_cannot_open_one_judge_thread_per_resume(tmp_path: Path):
    cap = 2
    burst = 4
    judge = _GatedJudge()
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    client = TestClient(create_app(store, judge, sync=False, max_placements=cap))
    _signup(client, "ada@example.test", "Northwind")
    ids: list[str] = []
    try:
        for index in range(burst):
            text = text_for(index)
            response = client.post(
                "/versions",
                files={"file": (f"resume-{index}.txt", text.encode(), "text/plain")},
                data={"draft": "false"},
            )
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["standing"]["status"] == "placing"
            ids.append(body["id"])
        assert judge.wait_for(cap)
        assert judge.max_seen == cap
        assert judge.in_flight == cap
        assert judge.entries == cap
        duplicate = client.post(
            "/versions",
            files={"file": ("resume-0.txt", text_for(0).encode(), "text/plain")},
            data={"draft": "false"},
        )
        assert duplicate.status_code == 200, duplicate.text
        assert judge.max_seen == cap
        assert judge.entries == cap
        judge.release()
        deadline = time.monotonic() + 15
        statuses: dict[str, str] = {}
        while time.monotonic() < deadline:
            listed = {row["id"]: row for row in client.get("/versions").json()}
            statuses = {
                resume_id: listed[resume_id]["standing"]["status"] for resume_id in ids
            }
            if statuses and all(status == "rated" for status in statuses.values()):
                break
            time.sleep(0.05)
        assert statuses == {resume_id: "rated" for resume_id in ids}
        assert judge.max_seen == cap
        assert judge.entries > cap
    finally:
        judge.release()


def _store_with_user(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    user = store.create_user(
        email="ada@example.test",
        password="correct-horse",
        name_on_resume="Ada Lovelace",
        level="intern",
        industry="software",
        company="Northwind",
    )
    return store, user


def _add(store: Store, user, text: str, *, published: bool = False):
    return store.add_resume(
        user=user,
        file_name="resume.txt",
        source_type="plain",
        redacted_text=text,
        note="",
        published=published,
    )


def test_uploading_a_purged_version_again_restores_its_text(tmp_path: Path):
    store, user = _store_with_user(tmp_path)
    first, created = _add(store, user, text_for(0))
    assert created
    for index in range(1, 21):
        _add(store, user, text_for(index))
    purged = store.get_resume(first.id)
    assert purged is not None and purged.redacted_text is None and purged.purged

    again, stored = _add(store, user, text_for(0), published=True)
    assert stored
    assert again.id == first.id
    assert again.redacted_text == text_for(0)
    assert again.published and again.label == "v1"
    live = [
        row
        for row in store._conn.execute(
            "SELECT id FROM resumes WHERE user_id = ? AND purged = 0", (user.id,)
        )
    ]
    assert len(live) == 20

    duplicate, stored = _add(store, user, text_for(0), published=True)
    assert duplicate.id == first.id and not stored


def test_two_resumes_with_the_same_text_each_keep_their_matches(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    for resume_id in ("first", "second"):
        store.save_match(
            pool_id="intern",
            left_id=resume_id,
            left_sha="a" * 64,
            right_id="anchor",
            right_sha="b" * 64,
            p_left=0.7,
            model="m",
        )
    assert store.played_with("intern", "first") == {"anchor"}
    assert store.played_with("intern", "second") == {"anchor"}


def test_matches_from_an_older_database_move_to_the_id_key(tmp_path: Path):
    from resume_ab.store import SCHEMA

    database = tmp_path / "ladder.db"
    old_schema = SCHEMA.replace(
        "UNIQUE (pool_id, left_id, right_id)", "UNIQUE (pool_id, left_sha, right_sha)"
    )
    assert old_schema != SCHEMA
    connection = sqlite3.connect(database)
    connection.executescript(old_schema)
    connection.execute(
        """
        INSERT INTO matches (id, pool_id, left_id, right_id, left_sha, right_sha, p_left, model, created_at)
        VALUES ('m1', 'intern', 'first', 'anchor', ?, ?, 0.7, 'm', '2026-01-01T00:00:00+00:00')
        """,
        ("a" * 64, "b" * 64),
    )
    connection.commit()
    connection.close()

    store = Store(database, tmp_path / "blobs")
    sql = store._conn.execute(
        "SELECT sql FROM sqlite_master WHERE name = 'matches'"
    ).fetchone()[0]
    assert "left_id, right_id)" in sql
    store.save_match(
        pool_id="intern",
        left_id="second",
        left_sha="a" * 64,
        right_id="anchor",
        right_sha="b" * 64,
        p_left=0.6,
        model="m",
    )
    rows = store._conn.execute(
        "SELECT id, left_id, p_left FROM matches ORDER BY left_id"
    ).fetchall()
    assert [(row["id"], row["left_id"], row["p_left"]) for row in rows][0] == (
        "m1",
        "first",
        0.7,
    )
    assert len(rows) == 2
    store.close()
    Store(database, tmp_path / "blobs").close()


class _DeletingJudge(ScriptedJudge):
    """Deletes the uploader's résumés during the first matchup."""

    def __init__(self) -> None:
        super().__init__()
        self.on_first_call = None

    def compare(self, left, right, role_description, *, categories: bool = False):
        result = super().compare(left, right, role_description, categories=categories)
        if self.on_first_call is not None and len(self.calls) == 1:
            self.on_first_call()
        return result


def test_deleting_a_version_mid_placement_stops_its_text_reaching_the_judge(
    tmp_path: Path,
):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    judge = _DeletingJudge()
    client = TestClient(create_app(store, judge, sync=True))
    _signup(client, "ada@example.test", "Northwind")
    user = store.authenticate("ada@example.test", "correct-horse")
    assert user is not None
    judge.on_first_call = lambda: [
        store.delete_resume(user.id, resume.id)
        for resume in store.list_published(user.id)
    ]

    response = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert response.status_code == 200, response.text
    assert len(judge.calls) == 1
    assert store.incomplete_jobs() == []


def test_the_version_list_reads_each_pool_once(tmp_path: Path, monkeypatch):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    for index in range(3):
        response = client.post(
            "/versions",
            files={"file": (f"v{index}.txt", text_for(index).encode(), "text/plain")},
            data={"draft": "false"},
        )
        assert response.status_code == 200, response.text
    reads: list[str] = []
    original = store.pool_rows
    monkeypatch.setattr(
        store, "pool_rows", lambda pool_id: reads.append(pool_id) or original(pool_id)
    )
    listed = client.get("/versions")
    assert listed.status_code == 200
    assert len(listed.json()) == 3
    assert reads == [OVERALL_POOL, field_pool("software")]


def test_unsupported_files_are_refused_before_anything_is_written(tmp_path: Path):
    client, judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    for name in ("resume.exe", "resume", "resume.doc"):
        response = client.post(
            "/versions",
            files={"file": (name, RESUME.encode(), "application/octet-stream")},
        )
        assert response.status_code == 400
        assert response.json()["detail"] == "Use a .pdf, .docx, .tex, or .txt résumé."
    incoming = store.blob_dir / "incoming"
    assert not incoming.exists() or list(incoming.iterdir()) == []
    assert judge.calls == []


def test_school_is_on_the_profile_and_falls_back_to_the_resume(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    created = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "school": "University of Michigan",
            "discipline": "software",
        },
    )
    assert created.status_code == 200, created.text
    assert created.json()["school"] == "University of Michigan"

    moved = client.patch(
        "/me",
        json={
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "school": "Cornell University",
            "discipline": "software",
        },
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["school"] == "Cornell University"

    cleared = client.patch(
        "/me",
        json={
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "school": "",
            "discipline": "software",
        },
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["school"] is None

    uploaded = client.post(
        "/versions",
        files={
            "file": (
                "resume.txt",
                b"Ada Lovelace\nEducation\nUniversity of California, San Diego\n"
                b"B.S. Computer Science\nExperience\nIntern at Northwind Labs.\n",
                "text/plain",
            )
        },
        data={"note": "School on the resume", "draft": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    assert client.get("/me").json()["school"] == "University of California, San Diego"

    grace = TestClient(client.app)
    _signup(grace, "grace@example.test", "Harbor")
    card = grace.get("/people", params={"q": "Ada"}).json()[0]
    assert card["school"] == "University of California, San Diego"
    assert "email" not in card

    too_long = client.patch(
        "/me",
        json={
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "school": "S" * 121,
            "discipline": "software",
        },
    )
    assert too_long.status_code == 400


def test_drafts_stay_off_the_ladder_until_kept(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    assert client.get("/drafts").status_code == 401
    _signup(client, "ada@example.test", "Northwind")
    published = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"label": "Current", "draft": "false"},
    )
    assert published.status_code == 200, published.text
    published_id = published.json()["id"]

    draft = client.post(
        "/versions",
        files={"file": ("rewrite.txt", SECOND.encode(), "text/plain")},
        data={"label": "Lab rewrite", "draft": "true"},
    )
    assert draft.status_code == 200, draft.text
    draft_id = draft.json()["id"]
    assert draft.json()["label"] == "Lab rewrite"
    assert [item["id"] for item in client.get("/versions").json()] == [published_id]
    listed = client.get("/drafts")
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [draft_id]
    stored = store.get_resume(draft_id)
    assert stored is not None and stored.published is False

    compared = client.post(
        "/compare",
        json={"aId": published_id, "bId": draft_id, "role": "overall"},
    )
    assert compared.status_code == 200, compared.text
    assert compared.json()["a"]["id"] == published_id
    assert compared.json()["b"]["id"] == draft_id

    kept = client.post(f"/versions/{draft_id}/publish")
    assert kept.status_code == 200, kept.text
    assert client.get("/drafts").json() == []
    assert {item["id"] for item in client.get("/versions").json()} == {
        published_id,
        draft_id,
    }


def test_the_lab_keeps_five_drafts(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    first = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert first.status_code == 200, first.text

    draft_ids = []
    for index in range(5):
        text = RESUME.replace(
            "Cut p95 latency from 900ms to 240ms",
            f"Cut p95 latency from 900ms to {230 - index}ms",
        )
        response = client.post(
            "/versions",
            files={"file": (f"draft-{index}.txt", text.encode(), "text/plain")},
            data={"label": f"Draft {index}", "draft": "true"},
        )
        assert response.status_code == 200, response.text
        draft_ids.append(response.json()["id"])
    assert [item["id"] for item in client.get("/drafts").json()] == draft_ids

    blocked = client.post(
        "/versions",
        files={
            "file": (
                "draft-5.txt",
                RESUME.replace("900ms", "800ms").encode(),
                "text/plain",
            )
        },
        data={"label": "Draft 5", "draft": "true"},
    )
    assert blocked.status_code == 400, blocked.text
    assert "five drafts" in blocked.json()["detail"]

    again = client.post(
        "/versions",
        files={
            "file": (
                "draft-0-again.txt",
                RESUME.replace(
                    "Cut p95 latency from 900ms to 240ms",
                    "Cut p95 latency from 900ms to 230ms",
                ).encode(),
                "text/plain",
            )
        },
        data={"label": "Draft 0", "draft": "true"},
    )
    assert again.status_code == 200, again.text
    assert again.json()["id"] == draft_ids[0]

    discarded = client.delete(f"/versions/{draft_ids[0]}")
    assert discarded.status_code == 200, discarded.text
    assert draft_ids[0] not in {item["id"] for item in client.get("/drafts").json()}
    freed = client.post(
        "/versions",
        files={
            "file": (
                "draft-5.txt",
                RESUME.replace("900ms", "800ms").encode(),
                "text/plain",
            )
        },
        data={"label": "Draft 5", "draft": "true"},
    )
    assert freed.status_code == 200, freed.text
    assert len(client.get("/drafts").json()) == 5


def test_a_malformed_pdf_is_a_clean_400(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client, "ada@example.test", "Northwind")
    response = client.post(
        "/versions",
        files={
            "file": (
                "resume.pdf",
                b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 9 0 R >>\ntrailer << /Root 1 0 R >>",
                "application/pdf",
            )
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Could not read that résumé."
    assert list((store.blob_dir / "incoming").iterdir()) == []
