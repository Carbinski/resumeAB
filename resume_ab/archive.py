"""On-disk copies of parsed résumé text.

The API writes these only with ``LADDER_KEEP_PARSED=1``. Each file is the
plain text from the parser, before redaction, at
``data/archive/<user id>/<resume id>.txt``. New files stop once writing one
would pass ``LADDER_KEEP_PARSED_BYTES`` (default 64 MiB). Copies already
written stay. Deleting a version or an account removes its files even when
the switch is off. Nothing here is returned to the browser.
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import threading
from pathlib import Path

log = logging.getLogger("resume_ab.archive")

DEFAULT_ARCHIVE_BYTES = 64 * 1024 * 1024
# Account and résumé ids are ``uuid4().hex``. Anything else is refused so a
# name cannot leave this directory.
_ID = re.compile(r"[0-9a-f]{32}")


def archive_budget(explicit: int | None = None) -> int:
    """``LADDER_KEEP_PARSED_BYTES``, default 64 MiB.

    A blank value, a non-integer, or a number below 1 keeps that default.
    """
    if explicit is None:
        raw = os.environ.get("LADDER_KEEP_PARSED_BYTES", "").strip()
        if not raw:
            return DEFAULT_ARCHIVE_BYTES
        try:
            explicit = int(raw)
        except ValueError:
            return DEFAULT_ARCHIVE_BYTES
    return explicit if explicit >= 1 else DEFAULT_ARCHIVE_BYTES


class ParsedArchive:
    """A byte-capped directory of one parsed résumé per stored version."""

    def __init__(self, data_dir: Path, *, enabled: bool, max_bytes: int) -> None:
        self.root = Path(data_dir) / "archive"
        self.enabled = enabled
        self.max_bytes = max_bytes if max_bytes >= 1 else DEFAULT_ARCHIVE_BYTES
        self._lock = threading.Lock()
        self._used = self._measure()

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    def files(self) -> list[Path]:
        """Parsed copies currently on disk. Symlinks and other names are skipped."""
        with self._lock:
            return self._files()

    def keep(self, *, user_id: str, resume_id: str, text: str) -> bool:
        """Write ``text`` if the switch is on and it still fits.

        Returns whether a file was written. A full archive logs one line and
        leaves the copies it already has. Failures to write are logged and
        swallowed so the upload that was already stored can still succeed.
        """
        if not self.enabled:
            return False
        if _ID.fullmatch(user_id) is None or _ID.fullmatch(resume_id) is None:
            return False
        encoded = text.encode("utf-8", "replace")
        if not encoded:
            return False
        with self._lock:
            # Decide before creating directories, so a discarded upload leaves
            # nothing new on disk.
            existing = self._existing_copy(user_id, resume_id)
            old = _counted_size(existing) if existing is not None else 0
            accounted = max(self._used - old, 0)
            if accounted + len(encoded) > self.max_bytes:
                log.warning(
                    "Parsed archive is full (%s/%s bytes); discarded upload %s.",
                    self._used,
                    self.max_bytes,
                    resume_id,
                )
                return False
            try:
                user_dir = self._ensure_user_dir(user_id)
                path = _write_private(user_dir, resume_id, encoded)
                size = path.stat().st_size
            except OSError as error:
                self._warn_save(resume_id, error)
                self._used = self._measure()
                return False
            self._used = accounted + size
            return True

    def _existing_copy(self, user_id: str, resume_id: str) -> Path | None:
        if not self.root.is_dir() or self.root.is_symlink():
            return None
        user_dir = self.root / user_id
        if not _real_user_dir(user_dir, self.root.resolve()):
            return None
        return user_dir / f"{resume_id}.txt"

    def purge(self, *, user_id: str | None = None, resume_id: str | None = None) -> int:
        """Remove copies for an account, or for one version. Returns how many files went.

        Runs when the switch is off, so turning saving off does not leave a
        copy behind after the person deletes the version or the account.
        """
        if user_id is not None and _ID.fullmatch(user_id) is None:
            return 0
        if resume_id is not None and _ID.fullmatch(resume_id) is None:
            return 0
        if user_id is None and resume_id is None:
            return 0
        with self._lock:
            if user_id is not None and resume_id is None:
                removed = self._purge_user(user_id)
            elif resume_id is not None:
                removed = self._purge_resume(user_id, resume_id)
            else:
                return 0
            self._used = self._measure()
            return removed

    def _measure(self) -> int:
        return sum(path.stat().st_size for path in self._files())

    def _files(self) -> list[Path]:
        if not self.root.is_dir() or self.root.is_symlink():
            return []
        found: list[Path] = []
        root = self.root.resolve()
        for user_dir in self.root.iterdir():
            if not _real_user_dir(user_dir, root):
                continue
            for path in user_dir.iterdir():
                if _real_archive_file(path):
                    found.append(path)
        return found

    def _ensure_user_dir(self, user_id: str) -> Path:
        if self.root.is_symlink():
            raise OSError("symlink")
        previous = os.umask(0o077)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            user_dir = self.root / user_id
            # mkdir follows a symlink to a directory. Refuse the link first so
            # a planted name cannot redirect the write.
            if user_dir.is_symlink():
                raise OSError("symlink")
            user_dir.mkdir(exist_ok=True)
        finally:
            os.umask(previous)
        if user_dir.is_symlink() or self.root.is_symlink():
            raise OSError("symlink")
        os.chmod(self.root, 0o700)
        os.chmod(user_dir, 0o700)
        if user_dir.resolve().parent != self.root.resolve():
            raise OSError("path")
        return user_dir

    def _purge_user(self, user_id: str) -> int:
        user_dir = self.root / user_id
        if user_dir.is_symlink():
            user_dir.unlink(missing_ok=True)
            return 1
        if not user_dir.is_dir():
            return 0
        removed = 0
        for path in list(user_dir.iterdir()):
            if _real_archive_file(path) or _archive_symlink(path):
                path.unlink(missing_ok=True)
                removed += 1
        _rmdir_if_empty(user_dir)
        return removed

    def _purge_resume(self, user_id: str | None, resume_id: str) -> int:
        if user_id is not None:
            parents = [self.root / user_id]
        elif self.root.is_dir() and not self.root.is_symlink():
            root = self.root.resolve()
            parents = [
                path for path in self.root.iterdir() if _real_user_dir(path, root)
            ]
        else:
            return 0
        removed = 0
        root = self.root.resolve()
        for parent in parents:
            if parent.is_symlink() or not _real_user_dir(parent, root):
                continue
            path = parent / f"{resume_id}.txt"
            if not _real_archive_file(path) and not _archive_symlink(path):
                continue
            path.unlink(missing_ok=True)
            removed += 1
            _rmdir_if_empty(parent)
        return removed

    @staticmethod
    def _warn_save(resume_id: str, error: OSError) -> None:
        log.warning(
            "Could not save parsed résumé %s (%s).",
            resume_id,
            type(error).__name__,
        )


def _counted_size(path: Path) -> int:
    """Bytes already charged for this path. Symlinks are not part of the budget."""
    if path.is_symlink() or not path.is_file():
        return 0
    return path.stat().st_size


def _real_user_dir(path: Path, root: Path) -> bool:
    if not path.is_dir() or path.is_symlink() or _ID.fullmatch(path.name) is None:
        return False
    try:
        return path.resolve().parent == root
    except OSError:
        return False


def _real_archive_file(path: Path) -> bool:
    return (
        path.is_file()
        and not path.is_symlink()
        and path.suffix == ".txt"
        and _ID.fullmatch(path.stem) is not None
    )


def _archive_symlink(path: Path) -> bool:
    return (
        path.is_symlink()
        and path.suffix == ".txt"
        and _ID.fullmatch(path.stem) is not None
    )


def _rmdir_if_empty(path: Path) -> None:
    if path.is_symlink() or not path.is_dir():
        return
    if any(path.iterdir()):
        return
    path.rmdir()


def _write_private(user_dir: Path, resume_id: str, encoded: bytes) -> Path:
    """Write ``encoded`` as ``<resume id>.txt`` inside ``user_dir``, mode 600."""
    destination = user_dir / f"{resume_id}.txt"
    previous = os.umask(0o077)
    try:
        descriptor, temporary = tempfile.mkstemp(dir=user_dir, prefix=f".{resume_id}.")
    finally:
        os.umask(previous)
    try:
        view = memoryview(encoded)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise OSError("short write")
            view = view[written:]
        os.fchmod(descriptor, 0o600)
        os.fsync(descriptor)
    except BaseException:
        os.close(descriptor)
        Path(temporary).unlink(missing_ok=True)
        raise
    os.close(descriptor)
    try:
        os.chmod(temporary, 0o600)
        os.replace(temporary, destination)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    os.chmod(destination, 0o600)
    return destination
