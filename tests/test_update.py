"""The production machine builds a sibling release and restarts once."""

import fcntl
import json
import os
import signal
import socket
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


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


class CiServer:
    def __init__(self) -> None:
        self.conclusion = "success"
        self.status = "completed"
        self.hits = 0
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                owner.hits += 1
                body = json.dumps(
                    {
                        "workflow_runs": [
                            {
                                "id": 1,
                                "head_sha": self.path.split("head_sha=")[-1].split("&")[
                                    0
                                ],
                                "status": owner.status,
                                "conclusion": owner.conclusion,
                                "event": "push",
                                "head_branch": "main",
                                "run_started_at": "2026-12-15T00:00:00Z",
                            }
                        ]
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt: str, *args: object) -> None:
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = int(self.httpd.server_address[1])
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class Box:
    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.log = tmp / "tools.log"
        self.pids = tmp / "pids"
        self.restarts = tmp / "restarts"
        self.uv_fails = tmp / "uv-fails"
        self.bin = tmp / "bin"
        self.seed = tmp / "seed"
        self.origin = tmp / "origin.git"
        self.root = tmp / "ladder"
        self.shared = self.root / "shared"
        self.releases = self.root / "releases"
        self.ci = CiServer()
        self._write_fakes()
        self._init_repos()

    def close(self) -> None:
        self.ci.close()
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
            """import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

api = int(os.environ["LADDER_PORT"])
site = int(os.environ["PORT"])
marker = Path(os.environ["LADDER_ROOT"]) / "current" / "FAILURE"
failure = marker.read_text().strip() if marker.exists() else ""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.server.server_port == api and self.path == "/health":
            status = 503 if failure == "database" else 200
            body = b'{"ok": false}' if failure == "database" else b'{"ok": true}'
            content_type = "application/json"
        elif self.server.server_port == site and self.path == "/":
            status = 500 if failure == "homepage" else 200
            body = b'<html><main data-ladder-offline="false">Ladder</main></html>'
            if failure == "offline":
                body = b'<html><main data-ladder-offline="true">Retrying</main></html>'
            content_type = "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        print(f"GET {self.path} {status} {failure}", flush=True)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return

gate = ThreadingHTTPServer(("127.0.0.1", site), Handler)
threading.Thread(target=gate.serve_forever, daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", api), Handler).serve_forever()
"""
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
pids="${LADDER_TEST_PIDS:?}"
if [[ -f "$pids" ]]; then
  while read -r pid; do
    kill "$pid" 2>/dev/null || true
  done < "$pids"
  : > "$pids"
  sleep 0.2
fi
from="${LADDER_TEST_LISTEN_FROM:-1}"
if [[ "$n" -lt "$from" ]]; then
  exit 0
fi
python3 "${LADDER_TEST_BIN}/listen.py" >> "$log" 2>&1 &
echo $! >> "$pids"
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
        self.shared.mkdir(parents=True)
        (self.shared / "data").mkdir()
        (self.shared / "data" / "ladder.db").write_text("db-bytes\n")
        (self.shared / ".env").write_text("TYPESAFE_API_KEY=secret\n")

    def advance(self, relative: str, content: str, message: str) -> str:
        path = self.seed / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        if relative.endswith(".sh"):
            path.chmod(0o755)
        self._git(self.seed, "add", relative)
        self._git(self.seed, "commit", "-m", message)
        self._git(self.seed, "push", "origin", "main")
        return self.head(self.seed)

    def head(self, cwd: Path | None = None) -> str:
        return self._git(cwd or self.seed, "rev-parse", "HEAD").strip()

    def current_sha(self) -> str:
        link = self.root / "current"
        if not link.exists():
            return ""
        return Path(os.path.realpath(link)).name

    def release(self, sha: str) -> Path:
        return self.releases / sha

    def tool_log(self) -> str:
        if not self.log.exists():
            return ""
        return self.log.read_text()

    def run(
        self,
        *,
        extra: dict[str, str] | None = None,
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
        env["LADDER_ROOT"] = str(self.root)
        env["LADDER_ORIGIN"] = str(self.origin)
        env["LADDER_GITHUB_API"] = self.ci.url
        env["LADDER_GITHUB_REPO"] = "carbinski/resumeab"
        if uv_fails:
            env["LADDER_TEST_UV_FAILS"] = str(self.uv_fails)
        if extra:
            env.update(extra)
        return subprocess.run(
            [str(REPO / "scripts" / "update.sh")],
            cwd=self.tmp,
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


def test_update_script_and_units_describe_the_release_layout() -> None:
    script = (REPO / "scripts" / "update.sh").read_text()
    app = (REPO / "deploy" / "ladder.service").read_text()
    update = (REPO / "deploy" / "ladder-update.service").read_text()
    timer = (REPO / "deploy" / "ladder-update.timer").read_text()
    sudoers = (REPO / "deploy" / "ladder-update.sudoers").read_text()
    readme = (REPO / "README.md").read_text()
    assert "set -euo pipefail" in script
    assert "flock -n 9" in script
    assert "fetch origin" in script
    assert "uv sync --frozen --no-dev" in script
    assert "npm ci" in script
    assert "npm run build" in script
    assert "actions/workflows/ci.yml/runs" in script
    assert "git clean" not in script
    assert "webhook" not in script.lower()
    assert "WorkingDirectory=/opt/ladder/current" in app
    assert "ExecStart=/opt/ladder/current/scripts/start.sh" in app
    assert "Environment=LADDER_DATA=/opt/ladder/shared/data" in app
    assert "User=ladder" in app
    assert "Restart=on-failure" in app
    assert "Type=oneshot" in update
    assert "ExecStart=/opt/ladder/current/scripts/update.sh" in update
    assert "WorkingDirectory=/opt/ladder" in update
    assert "User=ladder" in update
    assert "TimeoutStartSec=infinity" in update
    assert "Unit=ladder-update.service" in timer
    assert "OnUnitInactiveSec=2min" in timer
    assert (
        "ladder ALL=(root) NOPASSWD: /usr/bin/systemctl restart ladder.service"
        in sudoers
    )
    assert "Defaults:ladder !requiretty" in sudoers
    for text in (app, update, timer, script, sudoers):
        assert "/home/" not in text
        assert "TYPESAFE_API_KEY=" not in text
    assert "/opt/ladder/releases/<sha>/" in readme
    assert "/opt/ladder/current" in readme
    assert "/opt/ladder/shared/.env" in readme
    assert "/opt/ladder/shared/data" in readme
    assert "scripts/update.sh" in readme
    assert "read-only deploy key" in readme
    assert "systemctl enable --now" in readme
    assert "CI workflow" in readme
    assert "ladder.db" in readme
    assert "WorkingDirectory" in readme
    for workflow in (REPO / ".github" / "workflows").glob("*.yml"):
        text = workflow.read_text().lower()
        assert "scripts/update.sh" not in text
        assert "ssh" not in text
        assert "webhook" not in text


def test_first_green_commit_becomes_the_current_release(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    (box.shared / ".env").write_text(
        f"LADDER_PORT=\"{api}\"\nPORT='{site}'\nTYPESAFE_API_KEY=secret\n"
    )
    target = box.head()
    result = box.run()
    _assert_code(result, 0)
    assert box.current_sha() == target
    assert (box.release(target) / "VERSION").read_text() == "1\n"
    assert (box.release(target) / ".env").is_symlink()
    assert (box.release(target) / ".env").resolve() == (box.shared / ".env").resolve()
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"
    assert "secret" not in result.stdout
    assert "secret" not in result.stderr
    log = box.tool_log()
    assert f"uv sync --frozen --no-dev pwd={box.release(target)}" in log
    assert f"npm ci pwd={box.release(target) / 'web'}" in log
    assert f"npm run build pwd={box.release(target) / 'web'}" in log
    assert log.index("npm run build") < log.index("systemctl restart ladder.service")
    assert "sudo -n systemctl restart ladder.service" in log
    assert f"ports={api}:{site}" in log
    assert "GET /health 200" in log
    assert "GET / 200" in log
    assert _restart_count(log) == 1
    again = box.run()
    _assert_code(again, 0)
    assert _restart_count(box.tool_log()) == 1
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"


def test_second_run_exits_while_the_lock_is_held(box: Box) -> None:
    box.root.mkdir(exist_ok=True)
    lock_path = box.root / "update.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = box.run()
    finally:
        os.close(fd)
    _assert_code(result, 0)
    assert result.stdout == ""
    assert result.stderr == ""
    assert box.current_sha() == ""
    assert box.tool_log() == ""


def test_unfinished_ci_stays_on_the_current_release(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    previous = box.current_sha()
    box.advance("VERSION", "2\n", "second")
    box.ci.status = "in_progress"
    box.ci.conclusion = ""
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert "not successful yet" in result.stdout
    assert box.current_sha() == previous
    assert _restart_count(box.tool_log()) == 1


def test_failed_ci_stays_on_the_current_release(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    previous = box.current_sha()
    box.advance("VERSION", "2\n", "second")
    box.ci.status = "completed"
    box.ci.conclusion = "failure"
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert box.current_sha() == previous
    assert (box.release(previous) / "VERSION").read_text() == "1\n"
    assert _restart_count(box.tool_log()) == 1


def test_green_commit_builds_beside_the_live_release(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    previous = box.current_sha()
    target = box.advance("VERSION", "2\n", "second")
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert box.current_sha() == target
    assert (box.release(target) / "VERSION").read_text() == "2\n"
    assert (box.release(previous) / "VERSION").read_text() == "1\n"
    assert "Ready at" in result.stdout
    log = box.tool_log()
    assert f"pwd={box.release(target)}" in log
    assert _restart_count(log) == 2
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"


def test_shell_port_wins_over_the_env_file(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    (box.shared / ".env").write_text("LADDER_PORT=1\nPORT=2\n")
    result = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(result, 0)
    assert f"ports={api}:{site}" in box.tool_log()
    assert "ports=1:2" not in box.tool_log()


def test_health_failure_points_current_back(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    previous = box.current_sha()
    target = box.advance("VERSION", "2\n", "second")
    result = box.run(
        extra={"LADDER_PORT": str(api), "PORT": str(site)},
        listen_from=3,
        ready_seconds=2,
    )
    _assert_code(result, 1)
    assert "did not become ready" in result.stderr
    assert box.current_sha() == previous
    assert (box.release(previous) / "VERSION").read_text() == "1\n"
    assert not box.release(target).exists()
    log = box.tool_log()
    assert _restart_count(log) == 3
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"


@pytest.mark.parametrize(
    ("failure", "probe"),
    [
        ("homepage", "GET / 500"),
        ("offline", "GET / 200"),
        ("database", "GET /health 503"),
    ],
)
def test_unhealthy_release_rolls_back(box: Box, failure: str, probe: str) -> None:
    ports = {"LADDER_PORT": str(_free_port()), "PORT": str(_free_port())}
    _assert_code(box.run(extra=ports), 0)
    previous = box.current_sha()
    target = box.advance("FAILURE", failure, "broken release")

    result = box.run(extra=ports, ready_seconds=2)
    _assert_code(result, 1)
    assert "did not become ready" in result.stderr
    assert "Rollback did not" not in result.stderr
    assert box.current_sha() == previous
    assert not box.release(target).exists()
    log = box.tool_log()
    assert f"{probe} {failure}" in log
    assert _restart_count(log) == 3
    restored = log.rsplit("systemctl restart", 1)[1]
    assert "GET /health 200" in restored
    assert "GET / 200" in restored
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"


def test_build_failure_leaves_the_live_release(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    previous = box.current_sha()
    target = box.advance("VERSION", "2\n", "second")
    result = box.run(
        extra={"LADDER_PORT": str(api), "PORT": str(site)},
        uv_fails=1,
    )
    _assert_code(result, 1)
    assert "Install or build failed" in result.stderr
    assert box.current_sha() == previous
    assert not box.release(target).exists()
    assert _restart_count(box.tool_log()) == 1
    assert (box.shared / "data" / "ladder.db").read_text() == "db-bytes\n"


def test_prune_keeps_the_current_release_and_the_one_before_it(box: Box) -> None:
    api = _free_port()
    site = _free_port()
    first = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(first, 0)
    oldest = box.current_sha()
    middle = box.advance("VERSION", "2\n", "second")
    second = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(second, 0)
    newest = box.advance("VERSION", "3\n", "third")
    third = box.run(extra={"LADDER_PORT": str(api), "PORT": str(site)})
    _assert_code(third, 0)
    assert box.current_sha() == newest
    assert box.release(newest).is_dir()
    assert box.release(middle).is_dir()
    assert not box.release(oldest).exists()


def test_default_ports_are_8000_and_3000(box: Box) -> None:
    python = box.bin / "python3"
    # The CI check also uses python3. Keep that working, and fail the health probe.
    real = subprocess.check_output(
        ["bash", "-lc", "command -v python3"], text=True
    ).strip()
    python.write_text(
        "#!/bin/bash\n"
        'if [[ "${1:-}" == "-" && "${2:-}" =~ ^[0-9]+$ ]]; then\n'
        "  exit 1\n"
        "fi\n"
        f'exec {real} "$@"\n'
    )
    python.chmod(0o755)
    result = box.run(listen_from=99, ready_seconds=1)
    _assert_code(result, 1)
    assert "ports=8000:3000" in box.tool_log()
