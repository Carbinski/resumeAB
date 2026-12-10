"""The production checkout fast-forwards itself. No GitHub deploy, no webhook."""

import fcntl
import os
import signal
import socket
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MARKERS = {
    "data/ladder.db": "db-bytes\n",
    ".venv/pyvenv.cfg": "home = stay\n",
    "web/node_modules/keep.txt": "modules\n",
    "web/.next/keep.txt": "next\n",
}


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Ladder Test",
            "GIT_AUTHOR_EMAIL": "ladder@example.test",
            "GIT_COMMITTER_NAME": "Ladder Test",
            "GIT_COMMITTER_EMAIL": "ladder@example.test",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
        }
    )
    return env


def _run(args: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env or _git_env(),
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"{args} -> {result.returncode}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Box:
    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.log = tmp / "tools.log"
        self.pids = tmp / "pids"
        self.restarts = tmp / "restarts"
        self.uv_fails = tmp / "uv-fails"
        self.bin = tmp / "bin"
        self.seed = tmp / "seed"
        self.checkout = tmp / "checkout"
        self.origin = tmp / "origin.git"
        self._write_fakes()
        self._init_repos()

    def close(self) -> None:
        if not self.pids.exists():
            return
        for line in self.pids.read_text().split():
            try:
                os.kill(int(line), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass

    def _write_fakes(self) -> None:
        self.bin.mkdir()
        (self.bin / "listen.py").write_text(
            "\n".join(
                [
                    "import os",
                    "import socket",
                    "import threading",
                    "from http.server import BaseHTTPRequestHandler",
                    "from http.server import ThreadingHTTPServer",
                    "",
                    "api = int(os.environ['LADDER_PORT'])",
                    "site = int(os.environ['PORT'])",
                    "",
                    "class Handler(BaseHTTPRequestHandler):",
                    "    def do_GET(self):",
                    "        body = b'{\"ok\": true}'",
                    "        self.send_response(200)",
                    "        self.send_header('Content-Type', 'application/json')",
                    "        self.send_header('Content-Length', str(len(body)))",
                    "        self.end_headers()",
                    "        self.wfile.write(body)",
                    "",
                    "    def log_message(self, fmt, *args):",
                    "        return",
                    "",
                    "def gate():",
                    "    sock = socket.socket()",
                    "    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)",
                    "    sock.bind(('127.0.0.1', site))",
                    "    sock.listen()",
                    "    while True:",
                    "        conn, _ = sock.accept()",
                    "        conn.close()",
                    "",
                    "threading.Thread(target=gate, daemon=True).start()",
                    "ThreadingHTTPServer(('127.0.0.1', api), Handler).serve_forever()",
                    "",
                ]
            )
        )
        self._exe(
            "uv",
            """#!/bin/bash
set -euo pipefail
echo "uv $* pwd=$(pwd)" >> "${LADDER_TEST_LOG:?}"
fails="${LADDER_TEST_UV_FAILS:-}"
if [[ -n "$fails" && -f "$fails" ]]; then
  left="$(cat "$fails")"
  if [[ "$left" -gt 0 ]]; then
    echo $((left - 1)) > "$fails"
    exit 1
  fi
fi
exit 0
""",
        )
        self._exe(
            "npm",
            """#!/bin/bash
set -euo pipefail
echo "npm $* pwd=$(pwd)" >> "${LADDER_TEST_LOG:?}"
exit 0
""",
        )
        self._exe(
            "sudo",
            """#!/bin/bash
set -euo pipefail
echo "sudo $*" >> "${LADDER_TEST_LOG:?}"
if [[ "${1:-}" != "-n" ]]; then
  echo "sudo was not non-interactive" >> "${LADDER_TEST_LOG}"
  exit 1
fi
shift
exec "$@"
""",
        )
        self._exe(
            "systemctl",
            """#!/bin/bash
set -euo pipefail
log="${LADDER_TEST_LOG:?}"
echo "systemctl $* ports=${LADDER_PORT-}:${PORT-}" >> "$log"
if [[ "${1:-}" != "restart" ]]; then
  exit 0
fi
restarts="${LADDER_TEST_RESTARTS:?}"
n=0
if [[ -f "$restarts" ]]; then
  n="$(cat "$restarts")"
fi
n=$((n + 1))
printf '%s\n' "$n" > "$restarts"
from="${LADDER_TEST_LISTEN_FROM:-1}"
if [[ "$n" -lt "$from" ]]; then
  exit 0
fi
python3 "${LADDER_TEST_BIN}/listen.py" >> "$log" 2>&1 &
echo $! >> "${LADDER_TEST_PIDS:?}"
exit 0
""",
        )

    def _exe(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(body)
        path.chmod(0o755)

    def _git(self, cwd: Path, *args: str) -> str:
        return _run(["git", *args], cwd)

    def _init_repos(self) -> None:
        script = (REPO / "scripts" / "update.sh").read_bytes()
        _run(["git", "init", "--bare", "-b", "main", str(self.origin)], self.tmp)
        self.seed.mkdir()
        self._git(self.seed, "init", "-b", "main")
        self._git(self.seed, "config", "user.email", "ladder@example.test")
        self._git(self.seed, "config", "user.name", "Ladder Test")
        (self.seed / ".gitignore").write_text(
            "data/\n.env\n.venv/\nnode_modules/\n.next/\n"
        )
        (self.seed / "web").mkdir()
        (self.seed / "web" / "package.json").write_text("{}\n")
        (self.seed / "VERSION").write_text("1\n")
        script_path = self.seed / "scripts" / "update.sh"
        script_path.parent.mkdir()
        script_path.write_bytes(script)
        script_path.chmod(0o755)
        self._git(self.seed, "add", ".")
        self._git(self.seed, "commit", "-m", "seed")
        self._git(self.seed, "remote", "add", "origin", str(self.origin))
        self._git(self.seed, "push", "origin", "main")
        _run(["git", "clone", str(self.origin), str(self.checkout)], self.tmp)
        self._git(self.checkout, "config", "user.email", "ladder@example.test")
        self._git(self.checkout, "config", "user.name", "Ladder Test")

    def advance(self, relative: str, content: str, message: str) -> None:
        path = self.seed / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        if relative.endswith(".sh"):
            path.chmod(0o755)
        self._git(self.seed, "add", relative)
        self._git(self.seed, "commit", "-m", message)
        self._git(self.seed, "push", "origin", "main")

    def plant(self) -> None:
        for relative, content in MARKERS.items():
            path = self.checkout / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def assert_planted(self) -> None:
        for relative, content in MARKERS.items():
            assert (self.checkout / relative).read_text() == content

    def head(self, cwd: Path | None = None) -> str:
        return self._git(cwd or self.checkout, "rev-parse", "HEAD").strip()

    def tool_log(self) -> str:
        if not self.log.exists():
            return ""
        return self.log.read_text()

    def run(
        self,
        *,
        extra: dict[str, str] | None = None,
        cwd: Path | None = None,
        listen_from: int = 1,
        ready_seconds: int = 5,
        uv_fails: int = 0,
    ) -> subprocess.CompletedProcess[str]:
        if uv_fails:
            self.uv_fails.write_text(f"{uv_fails}\n")
        env = _git_env()
        for key in list(env):
            if key.startswith("LADDER_") or key in {"PORT", "TYPESAFE_API_KEY"}:
                env.pop(key)
        env["PATH"] = f"{self.bin}:{env['PATH']}"
        env["LADDER_TEST_LOG"] = str(self.log)
        env["LADDER_TEST_PIDS"] = str(self.pids)
        env["LADDER_TEST_RESTARTS"] = str(self.restarts)
        env["LADDER_TEST_BIN"] = str(self.bin)
        env["LADDER_TEST_LISTEN_FROM"] = str(listen_from)
        env["LADDER_UPDATE_READY_SECONDS"] = str(ready_seconds)
        if uv_fails:
            env["LADDER_TEST_UV_FAILS"] = str(self.uv_fails)
        if extra:
            env.update(extra)
        return subprocess.run(
            [str(self.checkout / "scripts" / "update.sh")],
            cwd=cwd or self.checkout,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )


@pytest.fixture
def box(tmp_path: Path):
    made = Box(tmp_path)
    try:
        yield made
    finally:
        made.close()


def _assert_code(result: subprocess.CompletedProcess[str], code: int) -> None:
    assert result.returncode == code, (
        f"exit {result.returncode}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )


def _restart_count(log: str) -> int:
    return sum(1 for line in log.splitlines() if line.startswith("systemctl "))


def _assert_clean(checkout: Path) -> None:
    status = _run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        checkout,
    )
    assert status == ""


def test_update_script_and_units_are_local_templates() -> None:
    script = (REPO / "scripts" / "update.sh").read_text()
    app = (REPO / "deploy" / "ladder.service").read_text()
    update = (REPO / "deploy" / "ladder-update.service").read_text()
    timer = (REPO / "deploy" / "ladder-update.timer").read_text()
    readme = (REPO / "README.md").read_text()
    assert "set -euo pipefail" in script
    assert 'root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"' in script
    assert "flock -n 9" in script
    assert "git fetch origin main" in script
    assert "pull --ff-only origin main" in script
    assert "uv sync --frozen --no-dev" in script
    assert "npm ci" in script
    assert "npm run build" in script
    assert "git checkout --force -B main" in script
    assert "git clean" not in script
    assert "api.github.com" not in script
    assert "docker" not in script.lower()
    assert "webhook" not in script.lower()
    assert "ExecStart=/path/to/checkout/scripts/start.sh" in app
    assert "User=ladder" in app
    assert "WorkingDirectory=/path/to/checkout" in app
    assert "Restart=on-failure" in app
    assert "Type=oneshot" in update
    assert "ExecStart=/path/to/checkout/scripts/update.sh" in update
    assert "User=ladder" in update
    assert "WorkingDirectory=/path/to/checkout" in update
    assert "TimeoutStartSec=infinity" in update
    assert "Unit=ladder-update.service" in timer
    assert "OnUnitInactiveSec=5min" in timer
    for text in (app, update, timer, script):
        assert "/home/" not in text
        assert "/opt/" not in text
        assert "/srv/" not in text
        assert "TYPESAFE_API_KEY=" not in text
    assert "scripts/update.sh" in readme
    assert "separate production checkout" in readme
    assert "read-only deploy key" in readme
    assert "systemctl enable --now" in readme
    assert "GitHub checks API" in readme
    assert "origin/main" in readme
    assert "ladder.db" in readme
    assert "WorkingDirectory" in readme
    for workflow in (REPO / ".github" / "workflows").glob("*.yml"):
        text = workflow.read_text().lower()
        assert "scripts/update.sh" not in text
        assert "ssh" not in text
        assert "webhook" not in text


def test_already_current_does_not_restart_even_if_the_worktree_is_dirty(
    box: Box,
) -> None:
    box.plant()
    (box.checkout / "notes.txt").write_text("local edit\n")
    result = box.run()
    _assert_code(result, 0)
    assert "systemctl" not in box.tool_log()
    assert "uv " not in box.tool_log()
    assert (box.checkout / "notes.txt").read_text() == "local edit\n"
    box.assert_planted()


def test_second_run_exits_while_the_lock_is_held(box: Box) -> None:
    box.advance("VERSION", "2\n", "second")
    before = box.head()
    lock_path = box.checkout / ".git" / "ladder-update.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = box.run()
    finally:
        os.close(fd)
    _assert_code(result, 0)
    assert result.stdout == ""
    assert result.stderr == ""
    assert box.head() == before
    assert box.tool_log() == ""


def test_dirty_worktree_is_refused_and_ignored_files_stay(box: Box) -> None:
    box.plant()
    (box.checkout / "notes.txt").write_text("local edit\n")
    box.advance("VERSION", "2\n", "second")
    before = box.head()
    result = box.run()
    assert result.returncode != 0, result.stderr
    assert "Refusing to fast-forward" in result.stderr
    assert box.head() == before
    assert "systemctl" not in box.tool_log()
    assert (box.checkout / "notes.txt").read_text() == "local edit\n"
    box.assert_planted()


def test_diverged_history_is_not_fast_forwarded(box: Box) -> None:
    (box.checkout / "local.txt").write_text("local\n")
    box._git(box.checkout, "add", "local.txt")
    box._git(box.checkout, "commit", "-m", "local")
    local = box.head()
    box.advance("VERSION", "2\n", "remote")
    result = box.run()
    assert result.returncode != 0, result.stderr
    assert "not an ancestor" in result.stderr
    assert box.head() == local
    assert "uv " not in box.tool_log()


def test_a_branch_other_than_main_is_refused(box: Box) -> None:
    box._git(box.checkout, "checkout", "-b", "dev")
    before = box.head()
    box.advance("VERSION", "2\n", "second")
    result = box.run()
    assert result.returncode != 0, result.stderr
    assert "not main" in result.stderr
    assert box.head() == before
    assert box._git(box.checkout, "branch", "--show-current").strip() == "dev"
    assert "uv " not in box.tool_log()


def test_fast_forward_restarts_when_health_answers(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    env_file = (
        f"# comment\nLADDER_PORT=\"{api}\"\nPORT='{site}'\nTYPESAFE_API_KEY=secret\n"
    )
    (box.checkout / ".env").write_text(env_file)
    box.plant()
    _assert_clean(box.checkout)
    box.advance("VERSION", "2\n", "second")
    target = box.head(box.seed)
    result = box.run(cwd=Path("/tmp"))
    _assert_code(result, 0)
    assert box.head() == target
    assert box._git(box.origin, "rev-parse", "main").strip() == target
    assert "Ready at" in result.stdout
    assert "secret" not in result.stdout
    assert "secret" not in result.stderr
    log = box.tool_log()
    assert f"uv sync --frozen --no-dev pwd={box.checkout}" in log
    assert f"npm ci pwd={box.checkout / 'web'}" in log
    assert f"npm run build pwd={box.checkout / 'web'}" in log
    assert log.index("uv sync") < log.index("npm ci") < log.index("npm run build")
    assert log.index("npm run build") < log.index("systemctl restart ladder.service")
    assert "sudo -n systemctl restart ladder.service" in log
    assert f"ports={api}:{site}" in log
    assert _restart_count(log) == 1
    box.assert_planted()
    assert (box.checkout / ".env").read_text() == env_file
    assert (box.checkout / "VERSION").read_text() == "2\n"
    _assert_clean(box.checkout)
    again = box.run(cwd=Path("/tmp"))
    _assert_code(again, 0)
    assert _restart_count(box.tool_log()) == 1
    box.assert_planted()


def test_running_update_survives_the_pull_replacing_the_script(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    marker = box.checkout / "replaced-ran"
    replacement = f"#!/bin/bash\necho ran > {marker}\nexit 42\n"
    box.advance("scripts/update.sh", replacement, "replace the updater")
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert not marker.exists()
    assert (box.checkout / "scripts" / "update.sh").read_text() == replacement
    assert "systemctl restart ladder.service" in box.tool_log()
    assert box.head() == box.head(box.seed)


def test_shell_port_wins_over_the_env_file(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    env_file = "LADDER_PORT=1\nPORT=2\n"
    (box.checkout / ".env").write_text(env_file)
    box.advance("VERSION", "2\n", "second")
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert f"ports={api}:{site}" in box.tool_log()
    assert "ports=1:2" not in box.tool_log()
    assert (box.checkout / ".env").read_text() == env_file


def test_health_failure_checks_out_the_previous_commit(box: Box) -> None:
    box.plant()
    previous = box.head()
    box.advance("VERSION", "2\n", "second")
    api = _free_port()
    site = _free_port()
    result = box.run(
        extra={"LADDER_PORT": str(api), "PORT": str(site)},
        listen_from=2,
        ready_seconds=2,
    )
    _assert_code(result, 1)
    assert "did not become ready" in result.stderr
    assert box.head() == previous
    assert box.head(box.seed) != previous
    assert box._git(box.checkout, "branch", "--show-current").strip() == "main"
    assert (box.checkout / "VERSION").read_text() == "1\n"
    log = box.tool_log()
    assert log.count("uv sync --frozen --no-dev") == 2
    assert log.count("npm ci") == 2
    assert _restart_count(log) == 2
    box.assert_planted()
    _assert_clean(box.checkout)


def test_build_failure_checks_out_the_previous_commit(box: Box) -> None:
    box.plant()
    previous = box.head()
    box.advance("VERSION", "2\n", "second")
    api = _free_port()
    site = _free_port()
    result = box.run(
        extra={"LADDER_PORT": str(api), "PORT": str(site)},
        uv_fails=1,
    )
    _assert_code(result, 1)
    assert "Install or build failed" in result.stderr
    assert box.head() == previous
    assert (box.checkout / "VERSION").read_text() == "1\n"
    log = box.tool_log()
    assert log.count("uv sync --frozen --no-dev") == 2
    assert log.count("npm ci") == 1
    assert _restart_count(log) == 1
    assert log.index("uv sync") < log.index("npm ci")
    box.assert_planted()


def test_default_ports_are_8000_and_3000(box: Box) -> None:
    before = box.head()
    box.advance("VERSION", "2\n", "second")
    # Fail the probe without binding 8000 or 3000. A fake python3 is enough,
    # and the restart log still records the ports the script chose.
    python = box.bin / "python3"
    python.write_text("#!/bin/bash\nexit 1\n")
    python.chmod(0o755)
    result = box.run(listen_from=99, ready_seconds=1)
    _assert_code(result, 1)
    assert "ports=8000:3000" in box.tool_log()
    assert box.head() == before
    assert _restart_count(box.tool_log()) == 2
