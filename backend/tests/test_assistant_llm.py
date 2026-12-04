"""LifeLink AI — Gemini LLM fallback for the navigation assistant.

Covers the routing KB -> Gemini -> KB fallback (see app/llm.py and
app/routers/intelligence.py::match_assistant):

- a KB intent match answers from the KB and never calls Gemini;
- an unknown question with a working Gemini call answers from Gemini
  (intent "llm", source "gemini");
- an unknown question with Gemini failing (timeout / exception) returns
  the KB fallback text (source "fallback", still HTTP 200);
- an unknown question with no GEMINI_API_KEY returns the KB fallback
  without any HTTP call;
- red-flag and clinical messages never call Gemini;
- a Gemini reply that states a dose is discarded for the KB fallback.

Gemini is never called live here: tests patch the exact call site
(app.routers.intelligence.ask_gemini) or the httpx client inside
app.llm. Same fixture style as test_phase3.py: fresh temp SQLite DB
per test, TestClient without a context manager.
"""
import os
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.assistant_kb import FALLBACK_ANSWERS  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.llm import contains_dose  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import reset_for_tests  # noqa: E402
from app.routers import intelligence as intel_mod  # noqa: E402
from app.routers.intelligence import match_assistant  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

PASSWORD = "Demo1234!"
PATIENT = "patient@lifelink.demo"

# A question no KB intent matches (no doctor/hospital/blood/lab/... word).
UNKNOWN = "what is the weather like in peshawar tomorrow"
GEMINI_REPLY = (
    "I can only help with LifeLink AI itself — for example finding a "
    "doctor or a blood donor. For the weather, please check a weather app."
)


class Env:
    def __init__(self, client, session_factory, engine, db_path):
        self.client = client
        self._session_factory = session_factory
        self.engine = engine
        self.db_path = db_path

    def db(self):
        return self._session_factory()


@pytest.fixture()
def env():
    db_path = f"/tmp/lifelink_assistant_llm_{uuid.uuid4().hex}.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_session = session_factory()
    try:
        seed_demo_data(seed_session)
    finally:
        seed_session.close()

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    reset_for_tests()
    client = TestClient(app)
    yield Env(client, session_factory, engine, db_path)
    app.dependency_overrides.clear()
    engine.dispose()
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


@pytest.fixture(autouse=True)
def no_gemini_key(monkeypatch):
    """Deterministic by default: no key unless a test sets one."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def login(client, email, password=PASSWORD):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _never_called(*args, **kwargs):
    raise AssertionError("Gemini must not be called for this message")


# ---------------------------------------------------------------------------
# (a) KB intent match -> source "kb", Gemini never called
# ---------------------------------------------------------------------------


def test_kb_intent_never_calls_gemini(monkeypatch):
    monkeypatch.setattr(intel_mod, "ask_gemini", _never_called)
    ans = match_assistant("where can I find a doctor?", "en")
    assert ans.intent == "find_doctor"
    assert ans.source == "kb"
    assert any(link["to"] == "/doctors" for link in ans.links)


# ---------------------------------------------------------------------------
# (b) Unknown question + mocked Gemini success -> source "gemini"
# ---------------------------------------------------------------------------


def test_unknown_question_uses_gemini(monkeypatch):
    calls = []

    def fake_gemini(message, lang):
        calls.append((message, lang))
        return GEMINI_REPLY

    monkeypatch.setattr(intel_mod, "ask_gemini", fake_gemini)
    ans = match_assistant(UNKNOWN, "en")
    assert ans.intent == "llm"
    assert ans.source == "gemini"
    assert ans.answer == GEMINI_REPLY
    assert ans.lang == "en"
    assert calls == [(UNKNOWN, "en")]


def test_unknown_question_uses_gemini_via_endpoint(env, monkeypatch):
    monkeypatch.setattr(intel_mod, "ask_gemini", lambda m, l: GEMINI_REPLY)
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/intel/assistant/ask",
        json={"message": UNKNOWN, "lang": "en"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["intent"] == "llm"
    assert body["source"] == "gemini"
    assert body["answer"] == GEMINI_REPLY


# ---------------------------------------------------------------------------
# (c) Unknown question + mocked Gemini failure -> KB fallback, HTTP 200
# ---------------------------------------------------------------------------


def test_gemini_timeout_falls_back(monkeypatch):
    def failing_gemini(message, lang):
        raise httpx.TimeoutException("timed out", request=None)

    monkeypatch.setattr(intel_mod, "ask_gemini", failing_gemini)
    ans = match_assistant(UNKNOWN, "en")
    assert ans.intent == "fallback"
    assert ans.source == "fallback"
    assert ans.answer == FALLBACK_ANSWERS["en"]


def test_gemini_failure_via_endpoint(env, monkeypatch):
    def failing_gemini(message, lang):
        raise httpx.ConnectError("no network", request=None)

    monkeypatch.setattr(intel_mod, "ask_gemini", failing_gemini)
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/intel/assistant/ask",
        json={"message": UNKNOWN, "lang": "en"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["intent"] == "fallback"
    assert body["source"] == "fallback"
    assert body["answer"] == FALLBACK_ANSWERS["en"]


# ---------------------------------------------------------------------------
# (d) No env key -> KB fallback without any HTTP call
# ---------------------------------------------------------------------------


def test_no_key_no_http_call(monkeypatch):
    # ask_gemini must return None before touching httpx: if it built a
    # client at all, this fake raises.
    class _ExplodingClient:
        def __init__(self, *args, **kwargs):
            raise AssertionError("httpx.Client must not be built without a key")

    monkeypatch.setattr("app.llm.httpx.Client", _ExplodingClient)
    ans = match_assistant(UNKNOWN, "en")
    assert ans.intent == "fallback"
    assert ans.source == "fallback"
    assert ans.answer == FALLBACK_ANSWERS["en"]


# ---------------------------------------------------------------------------
# (e) Red-flag message -> source "kb", Gemini never called
# ---------------------------------------------------------------------------


def test_red_flag_never_calls_gemini(monkeypatch):
    monkeypatch.setattr(intel_mod, "ask_gemini", _never_called)
    for msg in ["I have chest pain", "سینے میں درد ہے", "seenay mein dard hai"]:
        ans = match_assistant(msg, "en")
        assert ans.intent == "red_flag", msg
        assert ans.source == "kb", msg
        assert ans.red_flag is True
        assert "1122" in ans.answer


# ---------------------------------------------------------------------------
# (f) Clinical message -> refusal, Gemini never called
# ---------------------------------------------------------------------------


def test_clinical_never_calls_gemini(monkeypatch):
    monkeypatch.setattr(intel_mod, "ask_gemini", _never_called)
    for msg in [
        "dawa batao",
        "which medicine should I take for fever?",
        "مجھے کونسی دوا لینی چاہیے",
    ]:
        ans = match_assistant(msg, "en")
        assert ans.intent == "clinical_refusal", msg
        assert ans.source == "kb", msg
        assert ans.red_flag is False
        assert "mg" not in ans.answer.lower()


# ---------------------------------------------------------------------------
# Dose post-filter: a Gemini reply stating a dose is discarded
# ---------------------------------------------------------------------------


def test_dose_reply_discarded(monkeypatch):
    monkeypatch.setattr(
        intel_mod, "ask_gemini", lambda m, l: "Take 500 mg twice daily."
    )
    ans = match_assistant(UNKNOWN, "en")
    assert ans.intent == "fallback"
    assert ans.source == "fallback"
    assert ans.answer == FALLBACK_ANSWERS["en"]


def test_contains_dose():
    assert contains_dose("Take 500 mg twice daily.")
    assert contains_dose("500mg paracetamol")
    assert contains_dose("2.5 ملی گرام لیں")
    assert not contains_dose("I can help you find a doctor.")
    # "mg" alone, with no number in front, is not a dose.
    assert not contains_dose("mg is a unit of mass")
    assert not contains_dose("")


def test_gemini_empty_reply_falls_back(monkeypatch):
    monkeypatch.setattr(intel_mod, "ask_gemini", lambda m, l: None)
    ans = match_assistant(UNKNOWN, "en")
    assert ans.intent == "fallback"
    assert ans.source == "fallback"
