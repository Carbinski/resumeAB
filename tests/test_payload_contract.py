"""API payloads the site type-checks.

`web/lib/payloads.ts` is what `GET /me`, `POST /versions`, and `POST /compare`
return for the fake judge, with ids and timestamps made stable. `satisfies`
on those objects fails the site build when `web/lib/types.ts` disagrees.
This test fails when the API response changes and the file was not updated.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from resume_ab.api import create_app
from resume_ab.store import Store
from tests.fakes import ScriptedJudge

FIXTURE = Path(__file__).resolve().parents[1] / "web" / "lib" / "payloads.ts"
_HEX_ID = re.compile(r"^[0-9a-f]{32}$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?\+00:00$")
_FIXED_TIME = "2026-01-01T00:00:00+00:00"

RESUME = """Ada Lovelace
ada.lovelace@example.test
Software engineer intern
- Intern at Northwind Labs. Cut p95 latency from 900ms to 240ms.
"""

SECOND = """Grace Hopper
grace.hopper@example.test
Software engineer intern
- Intern at Harbor & Finch. Shipped a seller checklist used by 1200 signups.
"""


def _normalize(value, ids: dict[str, str]):
    if isinstance(value, dict):
        return {key: _normalize(item, ids) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item, ids) for item in value]
    if isinstance(value, str) and _HEX_ID.fullmatch(value):
        if value not in ids:
            ids[value] = f"version-{chr(ord('a') + len(ids))}"
        return ids[value]
    if isinstance(value, str) and _TIMESTAMP.fullmatch(value):
        return _FIXED_TIME
    return value


def _const(name: str, type_name: str, payload) -> str:
    body = json.dumps(_normalize(payload, {}), indent=2, ensure_ascii=False)
    return f"export const {name} = {body} satisfies {type_name};\n"


def _payloads(tmp_path: Path) -> str:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    client = TestClient(create_app(store, ScriptedJudge(), sync=True))
    signup = client.post(
        "/auth/signup",
        json={
            "email": "ada@example.test",
            "password": "correct-horse",
            "nameOnResume": "Ada Lovelace",
            "company": "Northwind",
            "discipline": "software",
        },
    )
    assert signup.status_code == 200, signup.text
    account = client.get("/me")
    assert account.status_code == 200, account.text
    first = client.post(
        "/versions",
        files={"file": ("one.txt", RESUME.encode(), "text/plain")},
        data={"note": "First version", "draft": "false"},
    )
    assert first.status_code == 200, first.text
    second = client.post(
        "/versions",
        files={"file": ("two.txt", SECOND.encode(), "text/plain")},
        data={"note": "Added a metric", "draft": "false"},
    )
    assert second.status_code == 200, second.text
    compared = client.post(
        "/compare",
        json={
            "aId": first.json()["id"],
            "bId": second.json()["id"],
            "role": "software",
        },
    )
    assert compared.status_code == 200, compared.text
    return (
        "// Payloads from GET /me, POST /versions, and POST /compare.\n"
        "// tests/test_payload_contract.py fails when the API no longer returns these.\n"
        "// `satisfies` fails the site build when web/lib/types.ts disagrees.\n"
        "\n"
        'import type { Account, CompareResult, ResumeVersion } from "./types";\n'
        "\n"
        f"{_const('accountPayload', 'Account', account.json())}\n"
        f"{_const('versionPayload', 'ResumeVersion', second.json())}\n"
        f"{_const('comparePayload', 'CompareResult', compared.json())}"
    )


def test_site_payload_fixture_matches_the_api(tmp_path: Path):
    assert FIXTURE.read_text(encoding="utf-8") == _payloads(tmp_path)
