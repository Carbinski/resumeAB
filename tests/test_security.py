"""Guards for accounts, uploads, and résumé access."""

import hashlib
import io
import logging
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from resume_ab.api import _MAX_REQUEST_BYTES, create_app
from resume_ab.store import Store, verify_password, write_contained
from resume_ab.textlog import configure_text_log, log_resume_text
from tests.fakes import ScriptedJudge

RESUME = """Ada Lovelace
ada.lovelace@example.test
(415) 555-0199
18 Birch Street
Austin, TX 78701

Software engineer intern

Experience
- Intern at Northwind Labs. Cut p95 latency from 900ms to 240ms on the list endpoint.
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
Education
- State university, computer science, expected 2026.
"""


def _client(
    tmp_path: Path, *, secure_cookie: bool = False
) -> tuple[TestClient, ScriptedJudge, Store]:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    judge = ScriptedJudge()
    app = create_app(store, judge, sync=True, secure_cookie=secure_cookie)
    return TestClient(app), judge, store


def _signup(
    client: TestClient, email: str = "ada@example.test", company: str = "Northwind"
) -> None:
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace" if "ada" in email else "Grace Hopper",
            "discipline": "software",
            "company": company,
        },
    )
    assert response.status_code == 200, response.text


def _upload(client: TestClient, name: str, text: str, **data: str) -> dict:
    response = client.post(
        "/versions",
        files={"file": (name, text.encode(), "text/plain")},
        data=data,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_session_cookie_is_httponly_and_logout_clears_it(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    signup = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "discipline": "software",
            "company": "Northwind",
        },
    )
    assert signup.status_code == 200, signup.text
    issued = signup.headers["set-cookie"].lower()
    assert "ladder_session=" in issued
    assert "httponly" in issued
    assert "samesite=lax" in issued
    assert "path=/" in issued

    logged_out = client.post("/auth/logout")
    assert logged_out.status_code == 200
    cleared = logged_out.headers["set-cookie"].lower()
    assert "httponly" in cleared
    assert "samesite=lax" in cleared
    assert "path=/" in cleared
    assert "max-age=0" in cleared
    assert client.get("/me").status_code == 401


def test_secure_cookie_flag_follows_the_app_setting(tmp_path: Path):
    client, _judge, _store = _client(tmp_path, secure_cookie=True)
    response = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "discipline": "software",
        },
    )
    assert response.status_code == 200, response.text
    assert "secure" in response.headers["set-cookie"].lower()


def test_login_does_not_echo_a_long_password(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    _signup(client)
    password = "p" * 201
    response = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": password}
    )
    assert response.status_code == 422
    assert password not in response.text
    assert response.json()["detail"] == "Check the fields and try again."


def _legacy_hash(password: str, n: int = 2**14, r: int = 8, p: int = 1) -> str:
    salt = bytes(range(16))
    digest = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"


def test_older_password_hashes_still_sign_in_and_are_upgraded(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client)
    stored = store._conn.execute("SELECT password_hash FROM users").fetchone()[
        "password_hash"
    ]
    assert stored.startswith("scrypt$16384$8$5$")

    legacy = _legacy_hash("correct-horse")
    store._conn.execute("UPDATE users SET password_hash = ?", (legacy,))
    store._conn.commit()
    login = {"email": "ada@example.test", "password": "correct-horse"}

    wrong = client.post("/auth/login", json={**login, "password": "wrong-horse"})
    assert wrong.status_code == 401
    assert (
        store._conn.execute("SELECT password_hash FROM users").fetchone()[
            "password_hash"
        ]
        == legacy
    )

    assert client.post("/auth/login", json=login).status_code == 200
    upgraded = store._conn.execute("SELECT password_hash FROM users").fetchone()[
        "password_hash"
    ]
    assert upgraded.startswith("scrypt$16384$8$5$")
    assert verify_password("correct-horse", upgraded)
    assert client.post("/auth/login", json=login).status_code == 200


def test_stored_hashes_cannot_choose_their_own_cost():
    assert verify_password("correct-horse", _legacy_hash("correct-horse"))
    assert not verify_password("correct-horse", _legacy_hash("correct-horse", n=2**10))
    assert not verify_password("correct-horse", _legacy_hash("correct-horse", p=2))
    assert not verify_password(
        "correct-horse", "scrypt$1073741824$8$1$" + "00" * 16 + "00" * 32
    )


def test_deleted_account_cannot_be_recovered_and_drops_the_name(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client)
    uploaded = _upload(
        client,
        "resume.txt",
        RESUME,
        label="Ada summer",
        note="Private note",
        draft="false",
    )
    resume_id = uploaded["id"]
    user_id = store.get_resume(resume_id).user_id

    deleted = client.delete("/me")
    assert deleted.status_code == 200
    row = store._conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    assert row["deleted_at"]
    assert row["name_on_resume"] == ""
    assert row["company"] is None
    assert row["school"] is None
    assert not verify_password("correct-horse", row["password_hash"])
    again = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": "correct-horse"}
    )
    assert again.status_code == 401

    gone = store.get_resume(resume_id)
    assert gone is not None
    assert gone.redacted_text is None
    assert gone.label in (None, "")
    assert gone.note == ""
    assert gone.file_name is None
    assert gone.tombstoned


def test_other_people_and_anchors_cannot_be_read_or_removed(tmp_path: Path):
    client, judge, store = _client(tmp_path)
    _signup(client)
    mine = _upload(
        client,
        "resume.txt",
        RESUME,
        label="Mine",
        note="Ada private note",
        draft="true",
    )
    calls_before = len(judge.calls)

    stranger = TestClient(client.app)
    assert stranger.delete(f"/versions/{mine['id']}").status_code == 401
    assert (
        stranger.patch(f"/versions/{mine['id']}", json={"label": "Stolen"}).status_code
        == 401
    )
    _signup(stranger, "grace@example.test", "Harbor")
    theirs = _upload(
        stranger,
        "two.txt",
        SECOND,
        label="Theirs",
        note="Grace private note",
        draft="true",
    )

    assert stranger.delete(f"/versions/{mine['id']}").status_code == 404
    assert (
        stranger.patch(f"/versions/{mine['id']}", json={"label": "Stolen"}).status_code
        == 404
    )
    assert (
        stranger.patch(f"/versions/{mine['id']}", json={"label": " "}).status_code
        == 404
    )
    assert store.get_resume(mine["id"]).label == "Mine"
    assert stranger.post(f"/versions/{mine['id']}/publish").status_code == 404
    assert stranger.post(f"/versions/{mine['id']}/fields/software").status_code == 404
    compared = stranger.post(
        "/compare",
        json={"aId": theirs["id"], "bId": mine["id"], "role": "overall"},
    )
    assert compared.status_code == 404
    assert "Ada private note" not in compared.text
    assert "Northwind Labs" not in compared.text
    assert len(judge.calls) == calls_before

    anchor_id = "anchor-intern-0"
    anchor = store.get_resume(anchor_id)
    assert anchor is not None and anchor.redacted_text
    snippet = anchor.redacted_text[:80]
    anchor_label = anchor.label
    for response in (
        client.delete(f"/versions/{anchor_id}"),
        client.patch(f"/versions/{anchor_id}", json={"label": "Stolen"}),
        client.post(f"/versions/{anchor_id}/publish"),
        client.post(f"/versions/{anchor_id}/fields/software"),
        client.post(
            "/compare", json={"aId": mine["id"], "bId": anchor_id, "role": "overall"}
        ),
    ):
        assert response.status_code == 404
        assert snippet not in response.text
    assert store.get_resume(anchor_id).redacted_text == anchor.redacted_text
    assert store.get_resume(anchor_id).label == anchor_label
    assert len(judge.calls) == calls_before

    store._conn.execute(
        "UPDATE resumes SET user_id = ? WHERE id = ?",
        (store.get_resume(mine["id"]).user_id, anchor_id),
    )
    store._conn.commit()
    owner_id = store.get_resume(mine["id"]).user_id
    assert store.publish(owner_id, anchor_id) is None
    assert store.delete_resume(owner_id, anchor_id) is False
    assert store.rename_resume(owner_id, anchor_id, "Stolen") is None
    assert store.rename_resume(owner_id, anchor_id, " ") is None
    assert (
        client.patch(f"/versions/{anchor_id}", json={"label": "Stolen"}).status_code
        == 404
    )
    assert store.get_resume(anchor_id).redacted_text == anchor.redacted_text
    assert store.get_resume(anchor_id).label == anchor_label


def test_uploads_keep_no_file_and_names_stay_one_segment(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client)
    uploaded = _upload(client, "../../outside.txt", RESUME, draft="true")
    assert uploaded["fileName"] == "outside.txt"
    assert ".." not in uploaded["fileName"]
    assert not (tmp_path / "outside.txt").exists()

    windows = _upload(client, "..\\..\\secret.txt", SECOND, draft="true")
    assert windows["fileName"] == "secret.txt"
    assert "\\" not in windows["fileName"]

    # Only the redacted text is stored. The upload itself is gone once it is read.
    assert [
        path
        for path in tmp_path.rglob("*")
        if path.is_file() and path.parent != tmp_path
    ] == []

    try:
        write_contained(store.blob_dir, "../escape.txt", b"nope")
    except ValueError:
        pass
    else:
        raise AssertionError("write_contained left the blob directory")
    assert not (tmp_path / "escape.txt").exists()


def test_opening_an_older_database_deletes_kept_uploads_and_nothing_else(
    tmp_path: Path,
):
    blobs = tmp_path / "blobs"
    store = Store(tmp_path / "ladder.db", blobs)
    user = store.create_user(
        email="ada@example.test",
        password="correct-horse",
        name_on_resume="Ada Lovelace",
        level="intern",
        industry="software",
        company=None,
    )
    resume, _ = store.add_resume(
        user=user,
        file_name="cv.pdf",
        source_type="pdf",
        redacted_text=RESUME,
        note="",
        published=False,
    )
    kept = blobs / f"{resume.id}.pdf"
    stray = blobs / f"{'b' * 32}.docx"
    crashed = blobs / "incoming" / f"{'c' * 32}.txt"
    outside = tmp_path / "outside.pdf"
    unrelated = blobs / "README"
    for path in (kept, stray, crashed, outside, unrelated):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"original")
    store._conn.execute(
        "UPDATE resumes SET file_path = ? WHERE id = ?", (str(kept), resume.id)
    )
    store._conn.execute(
        "INSERT INTO resumes (id, user_id, content_sha256, file_path, created_at) VALUES ('x', ?, 'x', ?, 'now')",
        (user.id, str(outside)),
    )
    store._conn.commit()
    store.close()

    reopened = Store(tmp_path / "ladder.db", blobs)
    assert not kept.exists() and not stray.exists() and not crashed.exists()
    assert outside.exists() and unrelated.exists()
    remaining = reopened._conn.execute(
        "SELECT COUNT(*) AS n FROM resumes WHERE file_path IS NOT NULL"
    ).fetchone()
    assert remaining["n"] == 0
    restored = reopened.get_resume(resume.id)
    assert restored is not None and restored.redacted_text == RESUME


def test_upload_rejects_a_file_over_the_size_cap(tmp_path: Path):
    client, judge, store = _client(tmp_path)
    _signup(client)
    response = client.post(
        "/versions",
        files={"file": ("big.txt", b"a" * 20_000_001, "text/plain")},
    )
    assert response.status_code == 400
    assert "under 20 MB" in response.text
    assert judge.calls == []
    assert list(store.blob_dir.glob("*")) == [] or all(
        path.name == "incoming" for path in store.blob_dir.iterdir()
    )
    incoming = store.blob_dir / "incoming"
    if incoming.exists():
        assert list(incoming.iterdir()) == []


def test_a_file_just_under_the_size_cap_reaches_the_parser(tmp_path: Path):
    client, judge, _store = _client(tmp_path)
    _signup(client)
    response = client.post(
        "/versions",
        files={"file": ("big.txt", b"a" * 19_999_000, "text/plain")},
        data={"note": "n" * 2_000, "label": "l" * 2_000},
    )
    # Past the request and file caps, then refused by the text-length bound.
    assert response.status_code == 400
    assert response.json()["detail"] == "That résumé is too long to score."
    assert judge.calls == []


def test_a_pdf_over_five_pages_gets_a_page_message(tmp_path: Path):
    writer = PdfWriter()
    for _ in range(6):
        writer.add_blank_page(width=612, height=792)
    buffer = io.BytesIO()
    writer.write(buffer)
    client, judge, _store = _client(tmp_path)
    _signup(client)
    response = client.post(
        "/versions",
        files={"file": ("resume.pdf", buffer.getvalue(), "application/pdf")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "PDF résumés can be at most 5 pages."
    assert judge.calls == []


def test_labels_and_notes_drop_control_characters(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client)
    uploaded = _upload(
        client,
        "resume.txt",
        RESUME,
        label="Summer\r\nintern\x00",
        note="Hello\nthere\x00",
        draft="true",
    )
    assert uploaded["label"] == "Summerintern"
    assert uploaded["note"] == "Hellothere"
    assert "\n" not in uploaded["label"]
    assert "\r" not in uploaded["note"]
    stored = store.get_resume(uploaded["id"])
    assert stored is not None
    assert stored.label == "Summerintern"
    assert stored.note == "Hellothere"

    removed = client.delete(f"/versions/{uploaded['id']}")
    assert removed.status_code == 200
    gone = store.get_resume(uploaded["id"])
    assert gone is not None
    assert gone.label in (None, "")
    assert gone.note == ""
    assert gone.redacted_text is None


class _LeakyJudge:
    def compare(self, left, right, role_description, *, categories: bool = False):
        raise RuntimeError(f"upstream quoted {left.text[:120]}")


def test_judge_failures_do_not_return_resume_text(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    client = TestClient(create_app(store, _LeakyJudge(), sync=True))
    _signup(client)
    placed = client.post(
        "/versions",
        files={"file": ("resume.txt", RESUME.encode(), "text/plain")},
        data={"draft": "false"},
    )
    assert placed.status_code == 200, placed.text
    body = placed.json()
    assert body["standing"]["status"] == "error"
    assert body["standing"]["message"] == "The judge could not score this résumé."
    assert "ada.lovelace@example.test" not in placed.text
    assert "Northwind Labs" not in placed.text
    assert "upstream quoted" not in placed.text

    first = _upload(client, "one.txt", RESUME, draft="true")
    second = _upload(client, "two.txt", SECOND, draft="true")
    compared = client.post(
        "/compare",
        json={"aId": first["id"], "bId": second["id"], "role": "overall"},
    )
    assert compared.status_code == 502
    assert compared.json()["detail"] == "The judge could not compare those résumés."
    assert "Northwind Labs" not in compared.text
    assert "Harbor" not in compared.text


def test_resume_text_log_is_not_written_to_the_process_output(tmp_path: Path, capsys):
    path = configure_text_log(tmp_path)
    log_resume_text(
        stage="extracted", filename="resume.txt", text="secret ada@example.test"
    )
    captured = capsys.readouterr()
    assert "ada@example.test" not in captured.out
    assert "ada@example.test" not in captured.err
    logged = path.read_text(encoding="utf-8")
    assert "ada@example.test" in logged
    assert (path.stat().st_mode & 0o777) == 0o600


def test_resume_text_log_follows_the_latest_directory(tmp_path: Path):
    first = configure_text_log(tmp_path / "one")
    second = configure_text_log(tmp_path / "two")
    secret = "secret ada@example.test"
    log_resume_text(stage="extracted", filename="resume.txt", text=secret)
    assert secret in second.read_text(encoding="utf-8")
    assert secret not in first.read_text(encoding="utf-8")
    assert (first.stat().st_mode & 0o777) == 0o600
    assert (second.stat().st_mode & 0o777) == 0o600


def test_resume_text_log_rotates_and_stays_private(tmp_path: Path, capsys):
    path = configure_text_log(tmp_path, max_bytes=500, backup_count=2)
    secret = "secret ada@example.test"
    for index in range(30):
        log_resume_text(
            stage="extracted",
            filename=f"{index}.txt",
            text=f"{secret} {'x' * 80}",
        )
    captured = capsys.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err
    files = sorted(path.parent.glob("resume-text.log*"))
    assert [item.name for item in files] == [
        "resume-text.log",
        "resume-text.log.1",
        "resume-text.log.2",
    ]
    assert any(secret in item.read_text(encoding="utf-8") for item in files)
    for item in files:
        assert (item.stat().st_mode & 0o777) == 0o600
    assert path.stat().st_size < 500 + 800


def test_docs_and_schema_are_not_served(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_oversized_request_bodies_are_refused_before_parsing(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    declared = client.post(
        "/auth/login",
        content=b"x" * (_MAX_REQUEST_BYTES + 1),
        headers={"content-type": "application/json"},
    )
    assert declared.status_code == 413

    def chunks():
        for _ in range(_MAX_REQUEST_BYTES // (1024 * 1024) + 1):
            yield b"x" * (1024 * 1024)

    _signup(client)
    streamed = client.post(
        "/versions",
        content=chunks(),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert streamed.status_code == 413


def _limited_client(tmp_path: Path, now: list[float]) -> tuple[TestClient, Store]:
    from resume_ab.limits import RateLimiter

    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    app = create_app(
        store,
        ScriptedJudge(),
        sync=True,
        rate_limiter=RateLimiter(clock=lambda: now[0]),
    )
    return TestClient(app), store


def test_repeated_wrong_passwords_lock_that_email_for_a_while(tmp_path: Path):
    now = [1000.0]
    client, _store = _limited_client(tmp_path, now)
    _signup(client)
    client.post("/auth/logout")
    for _ in range(10):
        wrong = client.post(
            "/auth/login",
            json={"email": "ada@example.test", "password": "wrong-password"},
        )
        assert wrong.status_code == 401
    locked = client.post(
        "/auth/login", json={"email": "ADA@example.test ", "password": "correct-horse"}
    )
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) > 0
    other = client.post(
        "/auth/login",
        json={"email": "grace@example.test", "password": "wrong-password"},
    )
    assert other.status_code == 401

    now[0] += 15 * 60 + 1
    unlocked = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": "correct-horse"}
    )
    assert unlocked.status_code == 200


def test_signups_and_judge_calls_are_capped(tmp_path: Path):
    now = [1000.0]
    client, _store = _limited_client(tmp_path, now)
    for index in range(10):
        response = client.post(
            "/auth/signup",
            json={
                "email": f"user{index}@example.test",
                "password": "correct-horse",
                "nameOnResume": "Ada Lovelace",
                "discipline": "software",
            },
        )
        assert response.status_code == 200, response.text
    blocked = client.post(
        "/auth/signup",
        json={
            "email": "one-more@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "discipline": "software",
        },
    )
    assert blocked.status_code == 429

    first = _upload(client, "one.txt", RESUME, draft="true")
    second = _upload(client, "two.txt", SECOND, draft="true")
    body = {"aId": first["id"], "bId": second["id"], "role": "overall"}
    for _ in range(60):
        assert client.post("/compare", json=body).status_code == 200
    assert client.post("/compare", json=body).status_code == 429


def test_the_proxy_address_header_is_trusted_only_from_this_machine():
    from starlette.requests import Request

    from resume_ab.api import client_address

    def request(peer: str, header: str | None) -> Request:
        headers = (
            [(b"x-ladder-client-ip", header.encode())] if header is not None else []
        )
        return Request({"type": "http", "client": (peer, 1234), "headers": headers})

    assert client_address(request("127.0.0.1", "203.0.113.9")) == "203.0.113.9"
    assert client_address(request("::1", "2001:db8::1")) == "2001:db8::1"
    assert client_address(request("198.51.100.4", "203.0.113.9")) == "198.51.100.4"
    assert client_address(request("127.0.0.1", "not-an-address")) == "127.0.0.1"
    assert client_address(request("127.0.0.1", None)) == "127.0.0.1"


def test_production_warns_once_when_the_proxy_hides_visitor_addresses(
    tmp_path: Path, caplog
):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    app = create_app(store, ScriptedJudge(), sync=True, secure_cookie=True)
    client = TestClient(app, client=("127.0.0.1", 5000))
    login = {"email": "ada@example.test", "password": "correct-horse"}

    with caplog.at_level(logging.WARNING, logger="resume_ab"):
        client.post(
            "/auth/login", json=login, headers={"x-ladder-client-ip": "203.0.113.9"}
        )
        assert "X-Forwarded-For" not in caplog.text
        client.post(
            "/auth/login", json=login, headers={"x-ladder-client-ip": "127.0.0.1"}
        )
        client.post("/auth/login", json=login, headers={"x-ladder-client-ip": "::1"})
    assert caplog.text.count("not setting X-Forwarded-For") == 1


def test_signing_in_again_ends_the_previous_session(tmp_path: Path):
    client, _judge, store = _client(tmp_path)
    _signup(client)
    first = client.cookies.get("ladder_session")
    assert first and store.user_for_token(first) is not None
    again = client.post(
        "/auth/login", json={"email": "ada@example.test", "password": "correct-horse"}
    )
    assert again.status_code == 200
    second = client.cookies.get("ladder_session")
    assert second and second != first
    assert store.user_for_token(first) is None
    assert store.user_for_token(second) is not None


def test_sessions_expire_out_of_the_table_and_stay_capped_per_user(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    user = store.create_user(
        email="ada@example.test",
        password="correct-horse",
        name_on_resume="Ada Lovelace",
        level="intern",
        industry="software",
        company=None,
    )
    store._conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES ('old', ?, '2020-01-01T00:00:00+00:00')",
        (user.id,),
    )
    store._conn.commit()
    tokens = [store.create_session(user.id) for _ in range(25)]
    hashes = {row[0] for row in store._conn.execute("SELECT token_hash FROM sessions")}
    assert "old" not in hashes
    assert len(hashes) == 20
    assert store.user_for_token(tokens[-1]) is not None


def test_duplicate_signup_is_a_409(tmp_path: Path):
    client, _judge, _store = _client(tmp_path)
    _signup(client)
    again = client.post(
        "/auth/signup",
        json={
            "email": "Ada@Example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "discipline": "software",
        },
    )
    assert again.status_code == 409


def test_deleting_a_version_or_the_account_removes_its_logged_text(tmp_path: Path):
    path = configure_text_log(tmp_path / "data")
    client, _judge, store = _client(tmp_path)
    _signup(client)
    first = _upload(client, "one.txt", RESUME, draft="true")
    second = _upload(client, "two.txt", SECOND, draft="true")
    logged = path.read_text(encoding="utf-8")
    assert "Northwind Labs" in logged and "Harbor & Finch" in logged
    assert f"id={first['id']}" in logged

    assert client.delete(f"/versions/{first['id']}").status_code == 200
    logged = path.read_text(encoding="utf-8")
    assert "Northwind Labs" not in logged
    assert "ada.lovelace@example.test" not in logged
    assert "Harbor & Finch" in logged
    assert (path.stat().st_mode & 0o777) == 0o600

    assert client.delete("/me").status_code == 200
    assert "Harbor & Finch" not in path.read_text(encoding="utf-8")
    assert store.get_resume(second["id"]).redacted_text is None

    # The log keeps writing after a purge replaced the file under it.
    other = TestClient(client.app)
    _signup(other, "grace@example.test")
    _upload(other, "three.txt", SECOND, draft="true")
    assert "Harbor & Finch" in path.read_text(encoding="utf-8")


def test_resume_text_cannot_forge_log_records(tmp_path: Path):
    from resume_ab.textlog import purge_resume_text

    path = configure_text_log(tmp_path)
    log_resume_text(
        stage="extracted", filename="victim.txt", text="victim text", user_id="victim"
    )
    forged = (
        "attacker text\n----- end extracted -----\n\n"
        "----- 2026-01-01 00:00:00 UTC extracted user=victim file=x chars=3 -----\nabc\n----- end extracted -----\n"
    )
    log_resume_text(
        stage="extracted", filename="a chars=1 -----", text=forged, user_id="attacker"
    )
    log_resume_text(
        stage="redacted", filename="victim.txt", text="victim again", user_id="victim"
    )

    assert purge_resume_text(user_id="victim") == 2
    logged = path.read_text(encoding="utf-8")
    assert "victim text" not in logged and "victim again" not in logged
    assert "attacker text" in logged

    assert purge_resume_text(user_id="attacker") == 1
    assert path.read_text(encoding="utf-8") == ""


def test_the_default_app_keeps_no_text_log_and_flags_old_ones(
    tmp_path: Path, monkeypatch, caplog
):
    from resume_ab.api import build_default_app
    from resume_ab.textlog import log as text_log

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LADDER_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("LADDER_TEXT_LOG", raising=False)
    build_default_app()
    assert not any(
        isinstance(handler, logging.FileHandler) for handler in text_log.handlers
    )
    assert not (tmp_path / "data" / "logs").exists()

    old = tmp_path / "data" / "logs" / "resume-text.log.1"
    old.parent.mkdir(parents=True)
    old.write_text("unredacted text from an earlier run", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="resume_ab"):
        build_default_app()
    assert "1 older résumé text log file(s) remain" in caplog.text

    monkeypatch.setenv("LADDER_TEXT_LOG", "1")
    build_default_app()
    assert any(
        isinstance(handler, logging.FileHandler) for handler in text_log.handlers
    )
    configure_text_log(tmp_path, enabled=False)


def test_purging_reaches_rotated_files_and_the_log_can_be_off(tmp_path: Path):
    from resume_ab.textlog import purge_resume_text

    path = configure_text_log(tmp_path, max_bytes=400, backup_count=2)
    for index in range(6):
        log_resume_text(
            stage="extracted",
            filename=f"{index}.txt",
            text=f"secret {index} {'x' * 100}",
            user_id="ada",
        )
    files = sorted(path.parent.glob("resume-text.log*"))
    assert len(files) == 3
    assert purge_resume_text(user_id="ada") >= 3
    assert all("secret" not in item.read_text(encoding="utf-8") for item in files)

    log_resume_text(
        stage="extracted", filename="kept.txt", text="left from before", user_id="ada"
    )
    configure_text_log(tmp_path, enabled=False)
    log_resume_text(
        stage="extracted", filename="new.txt", text="never written", user_id="ada"
    )
    assert "never written" not in path.read_text(encoding="utf-8")
    assert purge_resume_text(user_id="ada") == 1
    assert "left from before" not in path.read_text(encoding="utf-8")
    configure_text_log(tmp_path)
