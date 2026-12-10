"""Parsed-text archive: opt-in, byte capped, and removed on delete."""

import logging
import threading
from pathlib import Path

from fastapi.testclient import TestClient

from resume_ab.api import build_default_app, create_app
from resume_ab.archive import DEFAULT_ARCHIVE_BYTES, ParsedArchive, archive_budget
from resume_ab.load import load_resume
from resume_ab.store import Store
from resume_ab.textlog import configure_text_log
from tests.fakes import ScriptedJudge
from tests.test_security import RESUME, SECOND, _signup, _upload

USER = "a" * 32
OTHER = "b" * 32
FIRST = "c" * 32
SECOND_ID = "d" * 32
SECRET = "ada@example.test"
UPLOAD_EMAIL = "ada.lovelace@example.test"


def _text(body: str = "Northwind intern. Shipped a queue used by two teams.") -> str:
    return f"Ada Lovelace\n{SECRET}\n\n{body}\n"


def _archive(
    tmp_path: Path, *, enabled: bool = True, max_bytes: int = 1000
) -> ParsedArchive:
    return ParsedArchive(tmp_path, enabled=enabled, max_bytes=max_bytes)


def _copy(archive: ParsedArchive, user_id: str, resume_id: str) -> Path:
    return archive.root / user_id / f"{resume_id}.txt"


def test_archive_budget_keeps_the_default(monkeypatch) -> None:
    monkeypatch.delenv("LADDER_KEEP_PARSED_BYTES", raising=False)
    assert archive_budget() == DEFAULT_ARCHIVE_BYTES
    for raw in ("", "nope", "0", "-5"):
        monkeypatch.setenv("LADDER_KEEP_PARSED_BYTES", raw)
        assert archive_budget() == DEFAULT_ARCHIVE_BYTES
    monkeypatch.setenv("LADDER_KEEP_PARSED_BYTES", "100")
    assert archive_budget() == 100
    assert archive_budget(50) == 50
    assert archive_budget(0) == DEFAULT_ARCHIVE_BYTES


def test_a_parsed_copy_is_private_and_stops_at_the_cap(tmp_path: Path, caplog) -> None:
    text = _text()
    archive = _archive(tmp_path, max_bytes=len(text.encode()))
    assert archive.keep(user_id=USER, resume_id=FIRST, text=text) is True
    saved = _copy(archive, USER, FIRST)
    assert saved.read_text(encoding="utf-8") == text
    assert SECRET in saved.read_text(encoding="utf-8")
    assert (saved.stat().st_mode & 0o777) == 0o600
    assert (archive.root.stat().st_mode & 0o777) == 0o700
    assert (saved.parent.stat().st_mode & 0o777) == 0o700
    assert archive.used == len(text.encode())

    with caplog.at_level(logging.WARNING, logger="resume_ab.archive"):
        assert (
            archive.keep(user_id=USER, resume_id=SECOND_ID, text=_text("more")) is False
        )
    assert SECRET not in caplog.text
    assert f"discarded upload {SECOND_ID}" in caplog.text
    assert archive.files() == [saved]
    assert not _copy(archive, USER, SECOND_ID).exists()
    assert archive.used == len(text.encode())


def test_a_resume_larger_than_the_cap_leaves_no_directory(
    tmp_path: Path,
) -> None:
    archive = _archive(tmp_path, max_bytes=4)
    assert archive.keep(user_id=USER, resume_id=FIRST, text="hello") is False
    assert not archive.root.exists()
    assert archive.used == 0


def test_deleting_a_copy_frees_room_for_the_next_one(tmp_path: Path) -> None:
    archive = _archive(tmp_path, max_bytes=10)
    assert archive.keep(user_id=USER, resume_id=FIRST, text="a" * 10) is True
    assert archive.keep(user_id=USER, resume_id=SECOND_ID, text="b") is False
    assert archive.purge(user_id=USER, resume_id=FIRST) == 1
    assert not _copy(archive, USER, FIRST).exists()
    assert not (archive.root / USER).exists()
    assert archive.used == 0
    assert archive.keep(user_id=USER, resume_id=SECOND_ID, text="b" * 10) is True
    assert archive.used == 10


def test_rewriting_one_version_does_not_count_it_twice(tmp_path: Path) -> None:
    archive = _archive(tmp_path, max_bytes=10)
    assert archive.keep(user_id=USER, resume_id=FIRST, text="a" * 10) is True
    assert archive.keep(user_id=USER, resume_id=FIRST, text="b" * 10) is True
    assert archive.used == 10
    assert _copy(archive, USER, FIRST).read_text(encoding="utf-8") == "b" * 10
    assert archive.keep(user_id=USER, resume_id=FIRST, text="c" * 11) is False
    assert _copy(archive, USER, FIRST).read_text(encoding="utf-8") == "b" * 10
    assert len(archive.files()) == 1


def test_an_off_archive_writes_nothing_and_still_purges(tmp_path: Path) -> None:
    planted = _copy(ParsedArchive(tmp_path, enabled=False, max_bytes=100), USER, FIRST)
    planted.parent.mkdir(parents=True)
    planted.write_text(SECRET, encoding="utf-8")
    archive = _archive(tmp_path, enabled=False, max_bytes=100)
    assert archive.used == len(SECRET.encode())
    assert archive.keep(user_id=USER, resume_id=SECOND_ID, text=_text()) is False
    assert archive.files() == [planted]
    assert archive.purge(user_id=USER) == 1
    assert not planted.exists()
    assert archive.used == 0
    assert archive.keep(user_id=OTHER, resume_id=FIRST, text="nope") is False
    assert archive.files() == []


def test_purging_one_account_leaves_the_other(tmp_path: Path) -> None:
    archive = _archive(tmp_path, max_bytes=100)
    assert archive.keep(user_id=USER, resume_id=FIRST, text="aaaa") is True
    assert archive.keep(user_id=OTHER, resume_id=FIRST, text="bbbb") is True
    assert archive.purge(user_id=USER) == 1
    assert not (archive.root / USER).exists()
    assert _copy(archive, OTHER, FIRST).read_text(encoding="utf-8") == "bbbb"
    assert archive.used == 4
    assert archive.purge(resume_id=FIRST) == 1
    assert archive.files() == []
    assert archive.used == 0


def test_ids_and_symlinks_cannot_leave_the_archive(tmp_path: Path) -> None:
    archive = _archive(tmp_path, max_bytes=1000)
    outside = tmp_path / "outside"
    outside.mkdir()
    assert archive.keep(user_id="../" + USER, resume_id=FIRST, text=_text()) is False
    assert archive.keep(user_id=USER, resume_id="..", text=_text()) is False
    assert archive.keep(user_id=USER, resume_id=FIRST, text="") is False
    assert list(outside.iterdir()) == []
    assert not archive.root.exists()

    archive.root.mkdir(parents=True)
    linked = archive.root / USER
    linked.symlink_to(outside, target_is_directory=True)
    assert archive.keep(user_id=USER, resume_id=FIRST, text=_text()) is False
    assert list(outside.iterdir()) == []

    linked.unlink()
    user_dir = archive.root / USER
    user_dir.mkdir()
    target = outside / "secret.txt"
    target.write_text("leave me", encoding="utf-8")
    planted = user_dir / f"{FIRST}.txt"
    planted.symlink_to(target)
    assert archive.keep(user_id=USER, resume_id=FIRST, text="kept") is True
    assert target.read_text(encoding="utf-8") == "leave me"
    assert not planted.is_symlink()
    assert planted.read_text(encoding="utf-8") == "kept"


def test_reopening_counts_the_files_already_there(tmp_path: Path) -> None:
    first = _archive(tmp_path, max_bytes=10)
    assert first.keep(user_id=USER, resume_id=FIRST, text="a" * 10) is True
    second = _archive(tmp_path, max_bytes=10)
    assert second.used == 10
    assert second.keep(user_id=USER, resume_id=SECOND_ID, text="b") is False
    assert second.files() == first.files()


def test_two_saves_cannot_both_pass_a_one_byte_cap(tmp_path: Path) -> None:
    archive = _archive(tmp_path, max_bytes=1)
    barrier = threading.Barrier(2)
    results: list[bool] = []

    def save(resume_id: str) -> None:
        barrier.wait()
        results.append(archive.keep(user_id=USER, resume_id=resume_id, text="x"))

    threads = [
        threading.Thread(target=save, args=(resume_id,))
        for resume_id in (FIRST, SECOND_ID)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 1
    assert archive.used == 1
    assert len(archive.files()) == 1


def _clients(tmp_path: Path, archive: ParsedArchive) -> tuple[TestClient, Store]:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    app = create_app(store, ScriptedJudge(), sync=True, archive=archive)
    return TestClient(app), store


def test_upload_stores_the_parsed_text_and_not_the_file(tmp_path: Path) -> None:
    archive = _archive(tmp_path / "data", max_bytes=1_000_000)
    client, store = _clients(tmp_path, archive)
    _signup(client)
    uploaded = _upload(client, "resume.txt", RESUME, draft="true")
    stored = store.get_resume(uploaded["id"])
    assert stored is not None and stored.user_id is not None
    saved = _copy(archive, stored.user_id, stored.id)
    assert saved.read_text(encoding="utf-8") == RESUME
    assert UPLOAD_EMAIL in saved.read_text(encoding="utf-8")
    assert stored.redacted_text is not None
    assert UPLOAD_EMAIL not in stored.redacted_text
    assert UPLOAD_EMAIL not in str(uploaded)
    assert "archive" not in uploaded
    assert (saved.stat().st_mode & 0o777) == 0o600
    assert [path for path in store.blob_dir.rglob("*") if path.is_file()] == []

    again = _upload(client, "resume.txt", RESUME, draft="true")
    assert again["id"] == uploaded["id"]
    assert archive.files() == [saved]

    removed = client.delete(f"/versions/{uploaded['id']}")
    assert removed.status_code == 200
    assert not saved.exists()
    assert archive.used == 0
    restored = _upload(client, "resume.txt", RESUME, draft="true")
    assert _copy(archive, stored.user_id, restored["id"]).is_file()


def test_a_latex_upload_keeps_the_parsed_text(tmp_path: Path) -> None:
    source = r"""\documentclass{article}
\begin{document}
Ada Lovelace
ada.lovelace@example.test

Software engineer intern

Experience
- Intern at Northwind Labs. Cut p95 latency from 900ms to 240ms on the list endpoint.
\end{document}
"""
    archive = _archive(tmp_path / "data", max_bytes=1_000_000)
    client, store = _clients(tmp_path, archive)
    _signup(client)
    uploaded = _upload(client, "resume.tex", source, draft="true")
    stored = store.get_resume(uploaded["id"])
    assert stored is not None and stored.user_id is not None
    saved = _copy(archive, stored.user_id, stored.id)
    original = tmp_path / "resume.tex"
    original.write_text(source, encoding="utf-8")
    assert saved.read_text(encoding="utf-8") == load_resume(original).text
    assert r"\documentclass" not in saved.read_text(encoding="utf-8")
    assert "Northwind Labs" in saved.read_text(encoding="utf-8")
    assert UPLOAD_EMAIL in saved.read_text(encoding="utf-8")
    assert saved.read_bytes() != source.encode()


def test_a_full_archive_still_rates_the_upload(tmp_path: Path, caplog) -> None:
    archive = _archive(tmp_path / "data", max_bytes=1)
    client, store = _clients(tmp_path, archive)
    _signup(client)
    with caplog.at_level(logging.WARNING, logger="resume_ab.archive"):
        uploaded = _upload(client, "resume.txt", RESUME, draft="false")
    assert uploaded["standing"]["status"] == "rated"
    stored = store.get_resume(uploaded["id"])
    assert stored is not None and stored.redacted_text is not None
    assert "Northwind Labs" in stored.redacted_text
    assert archive.files() == []
    assert not archive.root.exists()
    assert UPLOAD_EMAIL not in caplog.text
    assert "Birch Street" not in caplog.text
    assert f"discarded upload {uploaded['id']}" in caplog.text


def test_delete_removes_a_copy_while_saving_is_off(tmp_path: Path) -> None:
    archive = _archive(tmp_path / "data", enabled=False, max_bytes=1000)
    client, store = _clients(tmp_path, archive)
    _signup(client)
    uploaded = _upload(client, "resume.txt", RESUME, draft="true")
    assert archive.files() == []
    stored = store.get_resume(uploaded["id"])
    assert stored is not None and stored.user_id is not None
    planted = _copy(archive, stored.user_id, stored.id)
    planted.parent.mkdir(parents=True)
    planted.write_text(RESUME, encoding="utf-8")
    assert client.delete(f"/versions/{uploaded['id']}").status_code == 200
    assert not planted.exists()


def test_deleting_an_account_removes_only_that_accounts_copies(
    tmp_path: Path,
) -> None:
    archive = _archive(tmp_path / "data", max_bytes=1_000_000)
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    app = create_app(store, ScriptedJudge(), sync=True, archive=archive)
    ada = TestClient(app)
    grace = TestClient(app)
    _signup(ada, "ada@example.test")
    _signup(grace, "grace@example.test")
    adas = _upload(ada, "resume.txt", RESUME, draft="true")
    graces = _upload(grace, "resume.txt", SECOND, draft="true")
    ada_row = store.get_resume(adas["id"])
    grace_row = store.get_resume(graces["id"])
    assert ada_row is not None and ada_row.user_id is not None
    assert grace_row is not None and grace_row.user_id is not None
    ada_copy = _copy(archive, ada_row.user_id, ada_row.id)
    grace_copy = _copy(archive, grace_row.user_id, grace_row.id)
    assert UPLOAD_EMAIL in ada_copy.read_text(encoding="utf-8")
    assert "grace.hopper@example.test" in grace_copy.read_text(encoding="utf-8")

    assert ada.delete("/me").status_code == 200
    assert not ada_copy.exists()
    assert not (archive.root / ada_row.user_id).exists()
    assert grace_copy.read_text(encoding="utf-8") == SECOND
    assert grace.get("/versions").status_code == 200


def test_an_unsupported_upload_is_not_archived(tmp_path: Path) -> None:
    archive = _archive(tmp_path / "data", max_bytes=1_000_000)
    client, _store = _clients(tmp_path, archive)
    _signup(client)
    response = client.post(
        "/versions",
        files={"file": ("resume.doc", b"not a resume", "application/msword")},
    )
    assert response.status_code == 400
    assert archive.files() == []
    assert not archive.root.exists()


def test_the_default_app_leaves_the_archive_off(tmp_path: Path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LADDER_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("LADDER_KEEP_PARSED", raising=False)
    monkeypatch.delenv("LADDER_KEEP_PARSED_BYTES", raising=False)
    monkeypatch.delenv("LADDER_TEXT_LOG", raising=False)
    try:
        with caplog.at_level(logging.WARNING, logger="resume_ab"):
            build_default_app()
        assert "Parsed résumé archive is off" in caplog.text
        assert not (tmp_path / "data" / "archive").exists()

        secret = "ada@example.test from before"
        user = "a" * 32
        resume = "b" * 32
        leftover = tmp_path / "data" / "archive" / user / f"{resume}.txt"
        leftover.parent.mkdir(parents=True)
        leftover.write_text(secret, encoding="utf-8")
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="resume_ab"):
            build_default_app()
        assert "1 parsed résumé file(s) remain" in caplog.text
        assert secret not in caplog.text

        monkeypatch.setenv("LADDER_KEEP_PARSED", "1")
        monkeypatch.setenv("LADDER_KEEP_PARSED_BYTES", "100")
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="resume_ab"):
            build_default_app()
        size = len(secret.encode())
        assert f"Parsed résumé archive is on: {size}/100 bytes" in caplog.text
        assert secret not in caplog.text

        monkeypatch.setenv("LADDER_KEEP_PARSED_BYTES", "nope")
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="resume_ab"):
            build_default_app()
        assert f"/{DEFAULT_ARCHIVE_BYTES} bytes" in caplog.text
        assert secret not in caplog.text
    finally:
        configure_text_log(tmp_path, enabled=False)
