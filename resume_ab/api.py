"""HTTP API for accounts, uploads, and ratings.

Run with ``python -m resume_ab.api``. The site proxies ``/api/ladder`` here.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import secrets
import sqlite3
import threading
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from resume_ab.budget import DAY_SECONDS, BudgetedJudge, JudgeBudgetSpent, daily_comparisons
from resume_ab.categories import FIELD_DESCRIPTIONS
from resume_ab.cohort import FIELD_IDS, OVERALL_POOL, field_pool
from resume_ab.judge import JevJudge, Judge
from resume_ab.limits import (
    COMPARES_PER_USER,
    LOGIN_FAILURES_PER_EMAIL,
    LOGIN_PER_ADDRESS,
    DISCIPLINE_RATINGS_PER_USER,
    SIGNUP_PER_ADDRESS,
    UPLOADS_PER_USER,
    RateLimiter,
    Rule,
)
from resume_ab.load import (
    MAX_PDF_PAGES,
    SUPPORTED_SUFFIXES,
    DocumentTooLarge,
    EmptyDocument,
    LoadError,
    TooManyPages,
    UnsupportedInputType,
    content_sha256,
    load_resume,
)
from resume_ab.place import place_resume, run_compare
from resume_ab.present import (
    comparison_payload,
    person_card,
    user_payload,
    version_payload,
    versions_payload,
)
from resume_ab.redact import redact
from resume_ab.store import Store, User, clean_file_name, strip_controls, write_contained
from resume_ab.textlog import configure_text_log, log_resume_text, purge_resume_text, text_log_files

status_log = logging.getLogger("resume_ab")

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_UPLOAD_MB = 20
_MAX_BYTES = MAX_UPLOAD_MB * 1_000_000
# The upload cap plus multipart framing and the form fields. Nothing else comes close.
_MAX_REQUEST_BYTES = _MAX_BYTES + 1024 * 1024
_MAX_TEXT = 400_000
_MAX_FIELD = 2_000
_COOKIE = "ladder_session"
# Set by the site's proxy. Trusted only on connections from this machine.
_CLIENT_ADDRESS_HEADER = "x-ladder-client-ip"
_DEFAULT_PLACEMENT_LIMIT = 2
_MAX_PLACEMENT_LIMIT = 32


def placement_limit(explicit: int | None = None) -> int:
    """How many placement threads may call the judge at once.

    ``LADDER_MAX_PLACEMENTS`` overrides the default of 2. A blank value, a
    non-integer, or a number below 1 keeps that default. A number above 32
    stays at 32, so a bad env file cannot stall every rating or open one
    thread per résumé.
    """
    if explicit is None:
        raw = os.environ.get("LADDER_MAX_PLACEMENTS", "").strip()
        if not raw:
            return _DEFAULT_PLACEMENT_LIMIT
        try:
            explicit = int(raw)
        except ValueError:
            return _DEFAULT_PLACEMENT_LIMIT
    if explicit < 1:
        return _DEFAULT_PLACEMENT_LIMIT
    if explicit > _MAX_PLACEMENT_LIMIT:
        return _MAX_PLACEMENT_LIMIT
    return explicit


class _BodyTooLarge(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=413, detail="That request is too large.")


class BodyLimit:
    """Refuse request bodies over ``limit`` bytes before they are parsed or spooled to disk."""

    def __init__(self, app: ASGIApp, limit: int = _MAX_REQUEST_BYTES):
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > self.limit):
            response = JSONResponse(status_code=413, content={"detail": "That request is too large."})
            await response(scope, receive, send)
            return
        received = 0

        async def limited() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.limit:
                    # Raised inside body parsing, so the exception handlers turn it into a 413.
                    raise _BodyTooLarge()
            return message

        await self.app(scope, limited, send)


class SignupBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=200)
    nameOnResume: str = Field(min_length=2, max_length=120)
    company: str | None = Field(default=None, max_length=200)
    discipline: str = Field(max_length=32)


class LoginBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class ProfileBody(BaseModel):
    nameOnResume: str = Field(min_length=2, max_length=120)
    company: str | None = Field(default=None, max_length=200)
    discipline: str = Field(max_length=32)


class ScoresBody(BaseModel):
    public: bool


class RenameBody(BaseModel):
    label: str = Field(max_length=_MAX_FIELD)


class CompareBody(BaseModel):
    aId: str = Field(max_length=80)
    bId: str = Field(max_length=80)
    role: str = Field(default="overall", max_length=40)
    jd: str | None = Field(default=None, max_length=20_000)


def create_app(
    store: Store,
    judge: Judge | None = None,
    *,
    sync: bool = False,
    resume_jobs: bool = False,
    secure_cookie: bool = False,
    max_placements: int | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    judge = judge or JevJudge()
    # The site proxies every path segment, so interactive docs and the schema would be public.
    app = FastAPI(title="Ladder", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)
    app.state.store = store
    app.state.judge = judge
    limiter = rate_limiter or RateLimiter()
    app.state.rate_limiter = limiter
    limit = placement_limit(max_placements)
    inflight: set[tuple[str, str]] = set()
    pending: deque[tuple[str, str]] = deque()
    pending_keys: set[tuple[str, str]] = set()
    inflight_lock = threading.Lock()

    def start(resume_id: str, pool_id: str) -> None:
        def job() -> None:
            try:
                place_resume(store, judge, resume_id, pool_id)
            finally:
                release(resume_id, pool_id)

        if sync:
            job()
        else:
            threading.Thread(target=job, name=f"place-{resume_id[:8]}", daemon=True).start()

    def release(resume_id: str, pool_id: str) -> None:
        nxt: tuple[str, str] | None = None
        with inflight_lock:
            inflight.discard((resume_id, pool_id))
            if pending and len(inflight) < limit:
                nxt = pending.popleft()
                pending_keys.discard(nxt)
                inflight.add(nxt)
        if nxt is not None:
            start(*nxt)

    def spawn(resume_id: str, pool_id: str) -> None:
        # A duplicate pair is skipped. Extra pairs wait, so a burst cannot
        # open one judge thread per résumé.
        key = (resume_id, pool_id)
        with inflight_lock:
            if key in inflight or key in pending_keys:
                return
            if len(inflight) >= limit:
                pending.append(key)
                pending_keys.add(key)
                return
            inflight.add(key)
        start(resume_id, pool_id)

    if resume_jobs:
        for resume_id, pool_id in store.incomplete_jobs():
            spawn(resume_id, pool_id)

    def current_user(request: Request) -> User:
        raw = request.cookies.get(_COOKIE)
        if not raw:
            raise HTTPException(status_code=401, detail="Sign in required.")
        user = store.user_for_token(raw)
        if user is None:
            raise HTTPException(status_code=401, detail="Sign in required.")
        return user

    def optional_user(request: Request) -> User | None:
        raw = request.cookies.get(_COOKIE)
        if not raw:
            return None
        return store.user_for_token(raw)

    def cookie_flags() -> dict:
        return {"httponly": True, "samesite": "lax", "secure": secure_cookie, "path": "/"}

    def set_session(request: Request, response: Response, user: User) -> None:
        # Signing in replaces whatever session this browser held.
        previous = request.cookies.get(_COOKIE)
        if previous:
            store.delete_session(previous)
        token = store.create_session(user.id)
        response.set_cookie(_COOKIE, token, max_age=30 * 24 * 3600, **cookie_flags())

    def enforce(rule: Rule, key: str) -> None:
        wait = limiter.hit(rule, key)
        if wait is not None:
            raise _too_many(wait)

    proxy_warned = False

    def visitor_address(request: Request) -> str:
        nonlocal proxy_warned
        address = client_address(request)
        if secure_cookie and not proxy_warned and _is_loopback(address):
            proxy_warned = True
            status_log.warning(
                "A sign-in arrived from %s. The HTTPS proxy in front of the site is not setting "
                "X-Forwarded-For, so every visitor shares one set of per-address limits. "
                "See deploy/ for working Caddy and nginx configs.",
                address,
            )
        return address

    def clear_session(response: Response) -> None:
        response.delete_cookie(_COOKIE, **cookie_flags())

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        # Validation errors echo the submitted value, including passwords.
        return JSONResponse(status_code=422, content={"detail": "Check the fields and try again."})

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/auth/signup")
    def signup(body: SignupBody, request: Request, response: Response) -> dict:
        email = body.email.strip().lower()
        if strip_controls(email) != email or not _EMAIL.match(email):
            raise HTTPException(status_code=400, detail="Enter a valid email.")
        company = _company(body.company)
        name = _resume_name(body.nameOnResume)
        discipline = _clean_discipline(body.discipline)
        enforce(SIGNUP_PER_ADDRESS, visitor_address(request))
        try:
            user = store.create_user(
                email=email,
                password=body.password,
                name_on_resume=name,
                level="",
                industry="",
                company=company,
                focus="",
                discipline=discipline,
            )
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail="An account with that email already exists.") from error
        set_session(request, response, user)
        return user_payload(user)

    @app.post("/auth/login")
    def login(body: LoginBody, request: Request, response: Response) -> dict:
        email = body.email.strip().lower()
        enforce(LOGIN_PER_ADDRESS, visitor_address(request))
        wait = limiter.retry_after(LOGIN_FAILURES_PER_EMAIL, email)
        if wait is not None:
            raise _too_many(wait)
        user = store.authenticate(email, body.password)
        if user is None:
            limiter.record(LOGIN_FAILURES_PER_EMAIL, email)
            raise HTTPException(status_code=401, detail="Email or password is wrong.")
        set_session(request, response, user)
        return user_payload(user)

    @app.post("/auth/logout")
    def logout(request: Request, response: Response) -> dict:
        raw = request.cookies.get(_COOKIE)
        if raw:
            store.delete_session(raw)
        clear_session(response)
        return {"ok": True}

    @app.get("/me")
    def me(user: User = Depends(current_user)) -> dict:
        return user_payload(user)

    @app.patch("/me")
    def update_me(body: ProfileBody, user: User = Depends(current_user)) -> dict:
        updated = store.update_user(
            user.id,
            name_on_resume=_resume_name(body.nameOnResume),
            company=_company(body.company),
            discipline=_clean_discipline(body.discipline),
        )
        return user_payload(updated)

    @app.patch("/me/scores")
    def update_scores(body: ScoresBody, user: User = Depends(current_user)) -> dict:
        updated = store.set_scores_public(user.id, body.public)
        return user_payload(updated)

    @app.delete("/me")
    def delete_me(response: Response, user: User = Depends(current_user)) -> dict:
        # This also ends every session the account had.
        store.delete_account(user.id)
        purge_resume_text(user_id=user.id)
        clear_session(response)
        return {"ok": True}

    @app.get("/versions")
    def versions(user: User | None = Depends(optional_user)) -> list:
        if user is None:
            return []
        return versions_payload(store, store.list_published(user.id))

    # A plain ``def`` runs in the thread pool. Parsing a PDF or waiting on the
    # store lock must not stall every other request on the event loop.
    @app.post("/versions")
    def upload(
        file: UploadFile = File(...),
        note: str = Form(""),
        draft: str = Form("false"),
        label: str = Form(""),
        user: User = Depends(current_user),
    ) -> dict:
        if len(note) > _MAX_FIELD or len(label) > _MAX_FIELD:
            raise HTTPException(status_code=400, detail="That name or note is too long.")
        filename = clean_file_name(file.filename)
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            raise HTTPException(status_code=400, detail=_UNSUPPORTED)
        enforce(UPLOADS_PER_USER, user.id)
        data = _read_limited(file, _MAX_BYTES)
        if not data:
            raise HTTPException(status_code=400, detail="That file is empty.")
        try:
            temporary = write_contained(store.blob_dir / "incoming", f"{secrets.token_hex(16)}{suffix}", data)
        except ValueError:
            raise HTTPException(status_code=400, detail="Could not read that résumé.") from None
        try:
            document = load_resume(temporary)
        except LoadError as error:
            raise HTTPException(status_code=400, detail=_public_load_error(error)) from error
        finally:
            temporary.unlink(missing_ok=True)
        if len(document.text) > _MAX_TEXT:
            raise HTTPException(status_code=400, detail=_TOO_LONG)
        redacted = redact(document.text, name=user.name_on_resume)
        if len(redacted) < 40:
            _log_text(user, filename, document.text, redacted)
            raise HTTPException(
                status_code=400,
                detail="No résumé text left after removing contact details.",
            )
        is_draft = draft.strip().lower() in {"1", "true", "yes"}
        try:
            resume, _stored = store.add_resume(
                user=user,
                file_name=filename,
                source_type=document.source_type,
                redacted_text=redacted,
                note=note,
                published=not is_draft,
                label=label,
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="Could not store that résumé.") from None
        _log_text(user, filename, document.text, redacted, resume.id)
        if resume.published:
            _start_ladders(store, spawn, resume)
        return version_payload(store, store.get_resume(resume.id) or resume)

    @app.patch("/versions/{resume_id}")
    def rename_version(resume_id: str, body: RenameBody, user: User = Depends(current_user)) -> dict:
        try:
            resume = store.rename_resume(user.id, resume_id, body.label)
        except ValueError:
            raise HTTPException(status_code=400, detail="Name this résumé.") from None
        if resume is None:
            raise HTTPException(status_code=404, detail="Résumé not found.")
        return version_payload(store, resume)

    @app.delete("/versions/{resume_id}")
    def delete_version(resume_id: str, user: User = Depends(current_user)) -> dict:
        if not store.delete_resume(user.id, resume_id):
            raise HTTPException(status_code=404, detail="Résumé not found.")
        purge_resume_text(resume_id=resume_id)
        return {"ok": True}

    @app.post("/versions/{resume_id}/publish")
    def publish(resume_id: str, user: User = Depends(current_user)) -> dict:
        resume = store.publish(user.id, resume_id)
        if resume is None:
            raise HTTPException(status_code=404, detail="Résumé not found.")
        _start_ladders(store, spawn, resume)
        fresh = store.get_resume(resume.id) or resume
        return version_payload(store, fresh)

    @app.post("/versions/{resume_id}/fields/{field}")
    def rate_field(resume_id: str, field: str, user: User = Depends(current_user)) -> dict:
        if field == OVERALL_POOL:
            pool_id = OVERALL_POOL
        elif field in FIELD_IDS:
            pool_id = field_pool(field)
        else:
            raise HTTPException(status_code=404, detail="Unknown discipline.")
        resume = _owned(store, user, resume_id)
        if not resume.published:
            raise HTTPException(status_code=400, detail="Publish this résumé before rating it.")
        if resume.redacted_text is None:
            raise HTTPException(status_code=400, detail="That version's text has been removed.")
        membership = store.memberships_for(resume.id).get(pool_id)
        if membership is None or membership.status == "error":
            enforce(DISCIPLINE_RATINGS_PER_USER, user.id)
            store.ensure_pool_anchors(pool_id)
            if membership is not None:
                store.set_status(resume.id, pool_id, "placing", None)
            else:
                store.ensure_membership(resume.id, pool_id)
            spawn(resume.id, pool_id)
        fresh = store.get_resume(resume.id) or resume
        return version_payload(store, fresh)

    @app.get("/people")
    def search_people(q: str = "", user: User = Depends(current_user)) -> list:
        people = store.search_people(user.id, q)
        return [person_card(store, user, person) for person in people]

    @app.get("/people/connections")
    def connections(user: User = Depends(current_user)) -> dict:
        grouped = store.list_connection_users(user.id)
        return {
            key: [person_card(store, user, person) for person in people]
            for key, people in grouped.items()
        }

    @app.get("/people/{user_id}")
    def person(user_id: str, user: User = Depends(current_user)) -> dict:
        other = store.get_user(user_id)
        if other is None:
            raise HTTPException(status_code=404, detail="No one by that name.")
        return person_card(store, user, other)

    @app.post("/people/{user_id}/request")
    def request_connection(user_id: str, user: User = Depends(current_user)) -> dict:
        other = store.get_user(user_id)
        if other is None:
            raise HTTPException(status_code=404, detail="No one by that name.")
        try:
            store.request_connection(user.id, other.id)
        except ValueError:
            raise HTTPException(status_code=400, detail="You cannot connect to yourself.") from None
        return person_card(store, user, other)

    @app.post("/people/{user_id}/accept")
    def accept_connection(user_id: str, user: User = Depends(current_user)) -> dict:
        other = store.get_user(user_id)
        if other is None or not store.accept_connection(user.id, other.id):
            raise HTTPException(status_code=404, detail="No request from that person.")
        return person_card(store, user, other)

    @app.post("/people/{user_id}/decline")
    def decline_connection(user_id: str, user: User = Depends(current_user)) -> dict:
        other = store.get_user(user_id)
        if other is None or not store.decline_connection(user.id, other.id):
            raise HTTPException(status_code=404, detail="No request from that person.")
        return person_card(store, user, other)

    @app.delete("/people/{user_id}")
    def remove_connection(user_id: str, user: User = Depends(current_user)) -> dict:
        other = store.get_user(user_id)
        if other is None or not store.remove_connection(user.id, other.id):
            raise HTTPException(status_code=404, detail="No connection with that person.")
        return person_card(store, user, other)

    @app.post("/compare")
    def compare(body: CompareBody, user: User = Depends(current_user)) -> dict:
        if body.aId == body.bId:
            raise HTTPException(status_code=400, detail="Pick two different versions.")
        left = _owned(store, user, body.aId)
        right = _owned(store, user, body.bId)
        if left.redacted_text is None or right.redacted_text is None:
            raise HTTPException(status_code=400, detail="That version's text has been removed.")
        enforce(COMPARES_PER_USER, user.id)
        role = body.role or "overall"
        description: str | None
        if body.jd and body.jd.strip():
            description = body.jd.strip()[:8000]
            pool_key = f"jd:{content_sha256(description)}"
            response_role = role if role in {"overall", *FIELD_IDS} else "overall"
        elif role in FIELD_IDS:
            description = FIELD_DESCRIPTIONS[role]
            pool_key = role
            response_role = role
        elif role == "overall":
            description = None
            pool_key = "overall"
            response_role = "overall"
        else:
            raise HTTPException(status_code=400, detail="Unknown discipline.")
        try:
            result = run_compare(
                store,
                judge,
                left,
                right,
                role_description=description,
                pool_key=pool_key,
                categories=True,
            )
        except JudgeBudgetSpent as error:
            raise HTTPException(
                status_code=503, detail=str(error), headers={"Retry-After": str(error.retry_after)}
            ) from error
        except Exception as error:
            raise HTTPException(status_code=502, detail=_public_judge_error(error)) from error
        return comparison_payload(store, left, right, result, role=response_role)

    return app


def client_address(request: Request) -> str:
    """Who to rate limit. The proxy's header counts only when the proxy is on this machine."""
    peer = request.client.host if request.client else ""
    forwarded = request.headers.get(_CLIENT_ADDRESS_HEADER, "").strip()
    if forwarded and _is_loopback(peer):
        try:
            return str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass
    return peer or "unknown"


def _is_loopback(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _too_many(wait: int) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail="Too many attempts. Wait a few minutes and try again.",
        headers={"Retry-After": str(wait)},
    )


def _log_text(user: User, filename: str, extracted: str, redacted: str, resume_id: str | None = None) -> None:
    for stage, text in (("extracted", extracted), ("redacted", redacted)):
        log_resume_text(stage=stage, filename=filename, text=text, user_id=user.id, resume_id=resume_id)


def _clean_discipline(value: str) -> str:
    cleaned = strip_controls(value)
    if cleaned not in FIELD_IDS:
        raise HTTPException(status_code=400, detail="Pick a discipline from the list.")
    return cleaned


def _company(company: str | None) -> str | None:
    cleaned = strip_controls(company or "")
    if len(cleaned) > 80:
        raise HTTPException(status_code=400, detail="Company names need to be under 80 characters.")
    return cleaned or None


def _resume_name(value: str) -> str:
    cleaned = strip_controls(value)
    if len(cleaned) < 2:
        raise HTTPException(status_code=400, detail="Enter the name as it appears on your resume.")
    return cleaned[:120]


def _owned(store: Store, user: User, resume_id: str):
    resume = store.get_resume(resume_id)
    if (
        resume is None
        or resume.is_synthetic
        or resume.user_id != user.id
        or resume.tombstoned
    ):
        raise HTTPException(status_code=404, detail="Résumé not found.")
    return resume


def _start_pool(store: Store, spawn, resume, pool_id: str) -> None:
    membership = store.memberships_for(resume.id).get(pool_id)
    if membership is None:
        store.ensure_membership(resume.id, pool_id)
        spawn(resume.id, pool_id)
        return
    if membership.status == "error":
        store.set_status(resume.id, pool_id, "placing", None)
        spawn(resume.id, pool_id)
    elif membership.status == "placing" and membership.match_count == 0:
        spawn(resume.id, pool_id)


def _start_ladders(store: Store, spawn, resume) -> None:
    """Rate the shared ladder, then the major copied onto this résumé."""
    _start_pool(store, spawn, resume, OVERALL_POOL)
    if resume.discipline in FIELD_IDS:
        _start_pool(store, spawn, resume, field_pool(resume.discipline))


_UNSUPPORTED = "Use a .pdf, .docx, .tex, or .txt résumé."
_TOO_LONG = "That résumé is too long to score."
_TOO_BIG = f"Résumé files need to be under {MAX_UPLOAD_MB} MB."
_TOO_MANY_PAGES = f"PDF résumés can be at most {MAX_PDF_PAGES} pages."


def _public_load_error(error: LoadError) -> str:
    """Loader messages name server paths, so the client gets a fixed sentence per kind."""
    if isinstance(error, UnsupportedInputType):
        return _UNSUPPORTED
    if isinstance(error, EmptyDocument):
        return "No text found in that file. Image-only PDFs need to be exported as text first."
    if isinstance(error, TooManyPages):
        return _TOO_MANY_PAGES
    if isinstance(error, DocumentTooLarge):
        return _TOO_LONG
    return "Could not read that résumé."


def _public_judge_error(_error: Exception) -> str:
    return "The judge could not compare those résumés."


def _read_limited(file: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = file.file.read(min(65_536, limit - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(status_code=400, detail=_TOO_BIG)
        chunks.append(chunk)
    return b"".join(chunks)


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Pick up ``TYPESAFE_API_KEY`` from a local ``.env`` without overriding the shell."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def _env_flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def build_default_app() -> FastAPI:
    _load_dotenv()
    data = Path(os.environ.get("LADDER_DATA", "data"))
    # The log holds résumé text before redaction, so it is opt-in.
    text_log = _env_flag("LADDER_TEXT_LOG", False)
    log_path = configure_text_log(data, enabled=text_log)
    log_note = f"Résumé text logs: {log_path}" if text_log else "Résumé text log is off (LADDER_TEXT_LOG=1 turns it on)."
    leftovers = [] if text_log else text_log_files()
    if leftovers:
        status_log.warning(
            "%s older résumé text log file(s) remain in %s. They hold unredacted résumé text; "
            "delete them unless you still need them: rm %s*",
            len(leftovers),
            log_path.parent,
            log_path,
        )
    if os.environ.get("TYPESAFE_API_KEY", "").strip():
        status_log.warning("TYPESAFE_API_KEY is set. %s", log_note)
    else:
        status_log.warning("TYPESAFE_API_KEY is not set. Matchups will fail. %s", log_note)
    store = Store(data / "ladder.db", data / "blobs")
    store.seed_anchors()
    secure_cookie = _env_flag("LADDER_SECURE_COOKIES", False)
    limit = placement_limit()
    status_log.warning("At most %s placements call the judge at once.", limit)
    judge: Judge = JevJudge()
    per_day = daily_comparisons()
    if per_day:
        since = datetime.now(timezone.utc) - timedelta(seconds=DAY_SECONDS)
        judge = BudgetedJudge(judge, per_day, already=store.comparison_times(since))
        status_log.warning(
            "At most %s judge comparisons per 24 hours; %s used so far.", per_day, judge.used()
        )
    else:
        status_log.warning("LADDER_DAILY_COMPARISONS=0: judge comparisons have no daily ceiling.")
    return create_app(
        store,
        judge,
        sync=False,
        resume_jobs=True,
        secure_cookie=secure_cookie,
        max_placements=limit,
    )


_default_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    # ``uvicorn resume_ab.api:app`` still works, and importing this module (as
    # the tests do) no longer opens data/ladder.db or starts the text log there.
    global _default_app
    if name != "app":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _default_app is None:
        _default_app = build_default_app()
    return _default_app


def main() -> None:
    import uvicorn

    uvicorn.run(
        build_default_app(),
        host=os.environ.get("LADDER_HOST", "127.0.0.1"),
        port=int(os.environ.get("LADDER_PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()
