"""Copy a live Ladder database or a saved snapshot to a new, private SQLite file."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def backup(source: Path, destination: Path) -> None:
    sidecars = ("-wal", "-shm", "-journal")
    if destination.name.endswith(sidecars) or any(
        os.path.lexists(f"{destination}{suffix}") for suffix in ("", *sidecars)
    ):
        raise FileExistsError("Choose a new database path without SQLite sidecars.")

    uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    with TemporaryDirectory(dir=destination.parent) as staging:
        snapshot = Path(staging) / "snapshot.db"
        snapshot.touch(mode=0o600)
        with closing(sqlite3.connect(snapshot)) as copy:
            with closing(sqlite3.connect(uri, uri=True)) as live:
                live.backup(copy, pages=256)
            # Keep the snapshot self-contained even if the source uses WAL.
            if copy.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise sqlite3.DatabaseError("Could not create a standalone snapshot.")
            if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise sqlite3.DatabaseError("Snapshot failed integrity check.")
            # Empty files also pass integrity_check.
            rows = copy.execute("SELECT name FROM sqlite_schema WHERE type='table'")
            tables = {row[0] for row in rows}
            if not {"users", "resumes", "memberships", "matches"} <= tables:
                raise sqlite3.DatabaseError("Not a Ladder database.")

        # Publish atomically without replacing a file created during the copy.
        os.link(snapshot, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        backup(args.source, args.destination)
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Backup failed: {error}\n")
