"""Internal log of résumé text after extraction and after redaction.

This stays on the API process and in ``data/logs/resume-text.log``. It is not
returned to the browser. The file rotates at 8 MiB and keeps three older
files, all mode 600, so the copy of someone's résumé cannot grow without a cap.
Each record names its user and version, so deleting either one also removes
its text from these files. The API writes it only with ``LADDER_TEXT_LOG=1``.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

log = logging.getLogger("resume_ab.text")
log.setLevel(logging.INFO)
log.propagate = False

_MAX_BYTES = 8 * 1024 * 1024
_BACKUPS = 3
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_ID = re.compile(r"[0-9A-Za-z-]{1,64}")
# One record header. ``chars`` is the length of the text that follows, so
# résumé text that imitates a header or an end line cannot shift the parse.
_HEADER = re.compile(
    r"----- \d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC (?P<stage>[a-z]+)"
    r"(?P<ids>(?: [a-z]+=[0-9A-Za-z-]+)*) file=.* chars=(?P<chars>\d+) -----"
)
# (log path, backup count) from the last configure, kept even when writing is off.
_target: tuple[Path, int] | None = None


class _PrivateRotatingHandler(RotatingFileHandler):
    """Rotate résumé text and keep every file on that path mode 600."""

    def _open(self):
        # umask is process-wide. 077 makes the create itself mode 600, so the
        # résumé text is never briefly world-readable before the chmod.
        previous = os.umask(0o077)
        try:
            stream = super()._open()
        finally:
            os.umask(previous)
        self._restrict(self.baseFilename)
        return stream

    def doRollover(self) -> None:
        super().doRollover()
        self._restrict(self.baseFilename)
        for index in range(1, self.backupCount + 1):
            self._restrict(f"{self.baseFilename}.{index}")

    def handleError(self, record: logging.LogRecord) -> None:
        # The default prints the record, which is the résumé text, to stderr.
        sys.stderr.write(
            f"Could not write the résumé text log ({sys.exc_info()[0].__name__}).\n"
        )

    @staticmethod
    def _restrict(filename: str) -> None:
        if os.path.exists(filename):
            os.chmod(filename, 0o600)


def _file_handler() -> _PrivateRotatingHandler | None:
    for handler in log.handlers:
        if isinstance(handler, _PrivateRotatingHandler):
            return handler
    return None


def log_resume_text(
    *,
    stage: str,
    filename: str,
    text: str,
    user_id: str | None = None,
    resume_id: str | None = None,
) -> None:
    """Record the full text for one stage: ``extracted`` or ``redacted``."""
    if _file_handler() is None:
        return
    identity = "".join(
        f" {key}={value}"
        for key, value in (("user", user_id), ("id", resume_id))
        if value and _ID.fullmatch(value)
    )
    # Unpaired surrogates from a PDF would fail the UTF-8 write, and ``chars``
    # must count exactly what lands in the file.
    text = text.encode("utf-8", "replace").decode("utf-8")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    log.info(
        "----- %s %s%s file=%s chars=%d -----\n%s\n----- end %s -----",
        stamp,
        stage,
        identity,
        _CONTROL.sub("", filename),
        len(text),
        text,
        stage,
    )


def configure_text_log(
    data_dir: Path,
    *,
    max_bytes: int = _MAX_BYTES,
    backup_count: int = _BACKUPS,
    enabled: bool = True,
) -> Path:
    """Append résumé text to ``data_dir/logs/resume-text.log`` only.

    The active file and its rotations are mode 600. Records do not propagate
    to the process output, so a shared log stream cannot hand the unredacted
    text to a client. ``max_bytes`` and ``backup_count`` bound how much of
    that text stays on disk. With ``enabled`` false nothing new is written,
    and deletions still purge whatever an earlier run left behind.
    """
    global _target
    if max_bytes < 1:
        max_bytes = _MAX_BYTES
    if backup_count < 1:
        backup_count = _BACKUPS
    path = data_dir / "logs" / "resume-text.log"
    log.propagate = False
    # One file receives this text. A second configure must not keep writing
    # the previous directory, and a stream handler must not copy it to stderr.
    kept: list[logging.Handler] = []
    for handler in list(log.handlers):
        if isinstance(handler, logging.FileHandler):
            handler.close()
            continue
        if type(handler) is logging.StreamHandler:
            continue
        kept.append(handler)
    log.handlers = kept
    _target = (path, backup_count)
    if not enabled:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = _PrivateRotatingHandler(
        path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter("%(message)s\n"))
    log.addHandler(file_handler)
    path.chmod(0o600)
    return path


def text_log_files() -> list[Path]:
    """The log and rotations from the last configure that exist on disk, written or not."""
    if _target is None:
        return []
    path, backups = _target
    files = [
        path,
        *(path.with_name(f"{path.name}.{index}") for index in range(1, backups + 1)),
    ]
    return [file for file in files if file.is_file()]


def purge_resume_text(
    *, user_id: str | None = None, resume_id: str | None = None
) -> int:
    """Drop every record for ``user_id`` or ``resume_id`` from the log and its rotations.

    Returns how many records were removed. Records written before ids were
    added cannot be attributed and stay until rotation drops them.
    """
    wanted = {
        (key, value) for key, value in (("user", user_id), ("id", resume_id)) if value
    }
    if not wanted or _target is None:
        return 0
    path, backups = _target
    files = [
        path,
        *(path.with_name(f"{path.name}.{index}") for index in range(1, backups + 1)),
    ]
    handler = _file_handler()
    if handler is not None:
        handler.acquire()
    try:
        if handler is not None and handler.stream is not None:
            # The handler reopens the replaced file on its next write.
            handler.stream.close()
            handler.stream = None
        return sum(_purge_file(file, wanted) for file in files if file.is_file())
    finally:
        if handler is not None:
            handler.release()


def _purge_file(file: Path, wanted: set[tuple[str, str]]) -> int:
    with open(file, encoding="utf-8", errors="surrogateescape", newline="") as stream:
        content = stream.read()
    kept, removed = _without_records(content, wanted)
    if removed == 0:
        return 0
    descriptor, temporary = tempfile.mkstemp(dir=file.parent, prefix=f".{file.name}.")
    try:
        with os.fdopen(
            descriptor, "w", encoding="utf-8", errors="surrogateescape", newline=""
        ) as stream:
            stream.write(kept)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, file)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return removed


def _without_records(content: str, wanted: set[tuple[str, str]]) -> tuple[str, int]:
    kept: list[str] = []
    removed = 0
    position = 0
    while position < len(content):
        line_end = content.find("\n", position)
        header = (
            _HEADER.fullmatch(content, position, line_end) if line_end != -1 else None
        )
        if header is None:
            # Not a record this module wrote. Keep the rest rather than guess.
            kept.append(content[position:])
            break
        body_end = line_end + 1 + int(header["chars"])
        trailer = f"\n----- end {header['stage']} -----\n\n"
        if not content.startswith(trailer, body_end):
            kept.append(content[position:])
            break
        record_end = body_end + len(trailer)
        ids = {tuple(pair.split("=", 1)) for pair in header["ids"].split()}
        if ids & wanted:
            removed += 1
        else:
            kept.append(content[position:record_end])
        position = record_end
    return "".join(kept), removed
