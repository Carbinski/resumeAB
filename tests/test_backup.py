import sqlite3
import stat
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from resume_ab.cohort import OVERALL_POOL, field_pool
from resume_ab.place import place_resume
from resume_ab.store import Store
from scripts.backup import backup
from tests.fakes import ScriptedJudge

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "backup.py"


def test_restore_version_history_and_ratings(tmp_path: Path):
    live = tmp_path / "live" / "ladder.db"
    snapshot = tmp_path / "snapshot.db"
    restored = tmp_path / "drill" / "ladder.db"
    restored.parent.mkdir()
    live.parent.mkdir()
    # Keep the writer open so a plain copy would miss committed WAL pages.
    with closing(sqlite3.connect(live)) as db:
        db.execute("PRAGMA journal_mode=WAL")
    judge = ScriptedJudge()
    with closing(Store(live, live.parent / "blobs")) as store:
        store.seed_anchors()
        user = store.create_user(
            email="drill@example.test",
            password="test-only",
            name_on_resume="Drill",
            level="intern",
            industry="software",
            company=None,
            discipline="software",
        )
        for metric in (20, 45):
            version, _ = store.add_resume(
                user=user,
                file_name="resume.txt",
                source_type="txt",
                redacted_text=f"Reduced page load time by {metric} percent.",
                note=f"Updated metric to {metric}%",
                published=True,
            )
            place_resume(store, judge, version.id, OVERALL_POOL)
            place_resume(store, judge, version.id, field_pool("software"))

        history = store.list_published(user.id)
        assert [v.label for v in history] == ["v1", "v2"]
        ratings = {v.id: store.memberships_for(v.id) for v in history}
        categories = {v.id: store.category_scores(v.id) for v in history}
        for v in history:
            assert ratings[v.id][OVERALL_POOL].status == "rated"
            assert ratings[v.id][OVERALL_POOL].match_count > 0
            assert categories[v.id]
        subprocess.run([sys.executable, SCRIPT, live, snapshot], check=True)
        assert stat.S_IMODE(snapshot.stat().st_mode) == 0o600

    subprocess.run([sys.executable, SCRIPT, snapshot, restored], check=True)
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    with closing(Store(restored, restored.parent / "blobs")) as drill:
        assert drill.get_user(user.id) == user
        assert drill.list_published(user.id) == history
        for v in history:
            assert drill.memberships_for(v.id) == ratings[v.id]
            assert drill.category_scores(v.id) == categories[v.id]
            assert len(drill.match_outcomes(OVERALL_POOL, v.id)) == (
                ratings[v.id][OVERALL_POOL].match_count
            )


def test_backup_never_creates_source_or_publishes_invalid_snapshot(tmp_path: Path):
    source = tmp_path / "ladder.db"
    destination = tmp_path / "snapshot.db"
    with pytest.raises(FileNotFoundError):
        backup(source, destination)
    assert not source.exists()
    source.touch()
    with pytest.raises(sqlite3.DatabaseError, match="Not a Ladder database"):
        backup(source, destination)
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_backup_refuses_existing_database_or_sidecar(tmp_path: Path, suffix: str):
    destination = tmp_path / "snapshot.db"
    existing = tmp_path / f"snapshot.db{suffix}"
    existing.write_bytes(b"preserve")
    with pytest.raises(FileExistsError):
        backup(tmp_path / "ladder.db", destination)
    assert existing.read_bytes() == b"preserve"
    assert list(tmp_path.iterdir()) == [existing]
