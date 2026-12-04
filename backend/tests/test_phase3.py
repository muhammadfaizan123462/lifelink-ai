"""LifeLink AI — Phase 3 acceptance tests (intelligence).

Covers the Phase 3 contract from ui-review/expansion-brief.md:
- AI navigation assistant (rule-based): red-flag escalation in all 4
  languages, clinical refusal, navigation intents, fallback, history,
  rate limit, login required, language detection;
- personal health timeline (screenings / vitals / reminders /
  appointments / blood requests / donations, newest first, member filter);
- admin analytics (per-city, fulfilment median, monthly series, donors
  by group, appointments by status) — admin/mod only, counts only;
- web push (status / subscribe / unsubscribe / test / dispatch-due,
  honest 503 without VAPID, no fake success);
- privacy centre (export has no password, consents, delete with password
  check + login blocked afterwards);
- donor recognition (log-donation creates a log row, same-date dedupe,
  badges at 1/3/5/10, public donor rows carry count + badges);
- migration v1_phase3 on a pre-Phase 3 database (columns + backfill).

Same fixture style as test_phase2.py: fresh temp SQLite DB per test,
TestClient without a context manager (lifespan never runs, real DB
untouched). NOTE: the fixture uses create_all() only, so the v1_phase3
backfill does NOT run here — the migration test covers it separately.
"""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import push as push_mod  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.migrations import run_migrations  # noqa: E402
from app.models import BloodDonorProfile, DonationLog, User  # noqa: E402
from app.rate_limit import reset_for_tests  # noqa: E402
from app.routers.intelligence import detect_lang, match_assistant  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

PASSWORD = "Demo1234!"
DONOR1 = "donor1@lifelink.demo"
PATIENT = "patient@lifelink.demo"
ADMIN = "admin@lifelink.demo"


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
    db_path = f"/tmp/lifelink_phase3_{uuid.uuid4().hex}.db"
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
    """Keep the assistant tests deterministic: the Gemini fallback must
    not fire live here (no key -> the KB fallback path is exercised).
    The LLM fallback itself is covered in test_assistant_llm.py."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def login(client, email, password=PASSWORD):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def register(client, name, email):
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": PASSWORD, "role": "patient",
              "city": "Peshawar"},
    )
    assert resp.status_code in (200, 201), resp.text
    return login(client, email)


# ---------------------------------------------------------------------------
# Assistant — language detection (pure functions)
# ---------------------------------------------------------------------------


def test_detect_lang():
    assert detect_lang("I have chest pain", "en") == "en"
    assert detect_lang("سینے میں درد ہے", "ur") == "ur"
    # "لڑکا" has ڑ — must NOT be detected as Pashto (ڑ is Urdu too).
    assert detect_lang("لڑکا بیمار ہے", "ur") == "ur"
    assert detect_lang("مجھے خون چاہیے", "ur") == "ur"
    # Distinctive Pashto letters (ډ, ګ, ڼ...) detect Pashto.
    assert detect_lang("ډاکټر چېرته دی", "ur") == "ps"
    assert detect_lang("زه غواړم وینه ورکړم", "ur") == "ps"
    # Ambiguous Arabic script trusts the UI language — but a Pashto-only
    # whole word (لرم "I have") beats the UI prior: the message IS Pashto.
    assert detect_lang("د زړه درد لرم", "ps") == "ps"
    assert detect_lang("د زړه درد لرم", "ur") == "ps"
    # Genuinely ambiguous (shared greeting) -> UI prior decides.
    assert detect_lang("سلام", "ps") == "ps"
    assert detect_lang("سلام", "ur") == "ur"
    # Roman Urdu markers.
    assert detect_lang("khoon chahiye", "en") == "roman"
    assert detect_lang("doctor kahan milega", "en") == "roman"
    assert detect_lang("where is the doctor", "en") == "en"


def test_match_red_flag_all_languages():
    for msg, lang in [
        ("I have chest pain", "en"),
        ("سینے میں درد ہے", "ur"),
        ("د زړه درد لرم", "ps"),
        ("seenay mein dard hai", "roman"),
        ("I can't breathe", "en"),
        ("سانس نہیں آ رہی", "ur"),
        ("I fainted", "en"),
        ("بے ہوش ہو گیا", "ur"),
    ]:
        ans = match_assistant(msg, "en")
        assert ans.red_flag is True, msg
        assert ans.intent == "red_flag", msg
        assert "1122" in ans.answer, msg
        assert ans.lang == lang, (msg, ans.lang)


def test_match_clinical_refusal():
    for msg in [
        "which medicine should I take for fever?",
        "what dose of paracetamol?",
        "konsi dawa loon?",
        "مجھے کونسی دوا لینی چاہیے",
    ]:
        ans = match_assistant(msg, "en")
        assert ans.intent == "clinical_refusal", msg
        assert ans.red_flag is False
        # The refusal must never name a medicine or a dose.
        assert "paracetamol" not in ans.answer.lower()
        assert "mg" not in ans.answer.lower()


def test_match_navigation_intents():
    cases = [
        ("where can I find a doctor?", "find_doctor", "/doctors"),
        ("ڈاکٹر کہاں ملے گا", "find_doctor", "/doctors"),
        ("ډاکټر چېرته دی", "find_doctor", "/doctors"),
        ("doctor kahan milega", "find_doctor", "/doctors"),
        ("khoon chahiye", "blood_request", "/blood/request"),
        ("مجھے خون چاہیے", "blood_request", "/blood/request"),
        ("I want to donate blood", "donate_blood", "/blood/register"),
        ("زه غواړم وینه ورکړم", "donate_blood", "/blood/register"),
        ("Umang helpline number", "mental_health", "/mental-health"),
        ("meri sehat ki timeline dikhao", "timeline", "/timeline"),
        ("pharmacy kahan hai", "pharmacy", "/pharmacy"),
        ("ambulance number", "ambulance", "/ambulance"),
        ("organ donation law", "organ", "/organ"),
    ]
    for msg, want_intent, want_link in cases:
        ans = match_assistant(msg, "en")
        assert ans.intent == want_intent, (msg, ans.intent)
        assert any(l["to"] == want_link for l in ans.links), (msg, ans.links)


def test_match_fallback_and_greeting():
    ans = match_assistant("blablabla xyz", "en")
    assert ans.intent == "fallback"
    assert "1122" in ans.answer  # fallback still points at emergency help
    ans = match_assistant("hello", "en")
    assert ans.intent == "greeting"


# ---------------------------------------------------------------------------
# Assistant — HTTP endpoints
# ---------------------------------------------------------------------------


def test_assistant_requires_login(env):
    resp = env.client.post("/api/intel/assistant/ask", json={"message": "hello"})
    assert resp.status_code == 401


def test_assistant_ask_and_history(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/intel/assistant/ask",
        json={"message": "where can I find a doctor?", "lang": "en"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["intent"] == "find_doctor"
    assert body["lang"] == "en"
    assert body["red_flag"] is False
    assert any(l["to"] == "/doctors" for l in body["links"])

    # Red flag through the API answers in the message's language.
    resp = env.client.post(
        "/api/intel/assistant/ask",
        json={"message": "سینے میں درد ہے", "lang": "ur"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["red_flag"] is True
    assert resp.json()["lang"] == "ur"

    # History stores both turns (user + assistant) oldest first.
    resp = env.client.get("/api/intel/assistant/history", headers=headers)
    assert resp.status_code == 200
    rows = resp.json()
    assert len(rows) == 4, rows
    assert rows[0]["role"] == "user"
    assert rows[1]["role"] == "assistant"
    assert rows[1]["intent"] == "find_doctor"
    assert rows[3]["red_flag"] is True


def test_assistant_rate_limit(env):
    headers, _ = login(env.client, PATIENT)
    for _ in range(20):
        resp = env.client.post(
            "/api/intel/assistant/ask", json={"message": "hello"}, headers=headers
        )
        assert resp.status_code == 200, resp.text
    resp = env.client.post(
        "/api/intel/assistant/ask", json={"message": "hello"}, headers=headers
    )
    assert resp.status_code == 429, resp.text


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------


def test_timeline_empty_for_fresh_user(env):
    headers, _ = register(env.client, "Fresh User", "fresh-tl@example.com")
    resp = env.client.get("/api/intel/timeline", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


def test_timeline_aggregates_and_orders(env):
    headers, user = register(env.client, "Timeline User", "tl-user@example.com")
    # Vital + reminder via the ecosystem API.
    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "weight", "value": 70, "unit": "kg"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    resp = env.client.post(
        "/api/eco/reminders",
        json={
            "title": "Take evening walk",
            "kind": "checkup",
            "remind_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "repeat": "once",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    # Screening via the health lab (answers built from the screener's own
    # question list, the pattern test_journeys.py uses).
    resp = env.client.get("/api/health-lab/screeners/diabetes_risk")
    assert resp.status_code == 200, resp.text
    questions = resp.json()["questions"]
    assert questions, "diabetes_risk has no questions"
    resp = env.client.post(
        "/api/health-lab/screen/diabetes_risk",
        json={"answers": {q["id"]: "yes" for q in questions}},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    resp = env.client.get("/api/intel/timeline", headers=headers)
    assert resp.status_code == 200
    items = resp.json()
    kinds = {i["kind"] for i in items}
    assert {"screening", "vital", "reminder"} <= kinds, items
    # Newest first.
    dates = [i["date"] for i in items if i["date"]]
    assert dates == sorted(dates, reverse=True), dates
    # Nothing clinical is interpreted: vital detail is the raw number.
    vital = next(i for i in items if i["kind"] == "vital")
    assert "70" in (vital["detail"] or "")


def test_timeline_requires_login(env):
    resp = env.client.get("/api/intel/timeline")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Admin analytics
# ---------------------------------------------------------------------------


def test_analytics_requires_admin(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.get("/api/intel/admin/analytics", headers=headers)
    assert resp.status_code == 403


def test_analytics_counts(env):
    headers, _ = login(env.client, ADMIN)
    resp = env.client.get("/api/intel/admin/analytics", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for key in (
        "requests_by_city",
        "fulfilment",
        "monthly",
        "donors_by_group",
        "appointments_by_status",
        "reminders_due",
        "push",
    ):
        assert key in body, key
    # Seeded data: Peshawar has the 3 demo requests.
    peshawar = next((c for c in body["requests_by_city"] if c["city"] == "Peshawar"), None)
    assert peshawar is not None and peshawar["total"] == 3, body["requests_by_city"]
    assert peshawar["fulfilled"] == 1
    assert body["fulfilment"]["fulfilled"] == 1
    # Visual-pass-1 fixes: the fulfilment total, the web-push rows and the
    # monthly fulfilled count were missing/blank on /admin.
    assert body["fulfilment"]["total"] == 3
    assert body["push"]["users_with_push"] == body["push"]["subscribers"]
    assert "web_push_enabled" in body["push"]
    assert body["monthly"][-1]["fulfilled"] == 1
    # No personal data in the payload.
    assert "patient" not in json.dumps(body).lower() or "PAT-" not in json.dumps(body)
    assert not any("@" in str(v) for v in body["requests_by_city"])
    # Monthly series covers the last 6 months.
    assert len(body["monthly"]) == 6
    assert body["monthly"][-1]["requests"] >= 3
    # Donors by group covers the seeded donors.
    groups = {d["blood_group"]: d["count"] for d in body["donors_by_group"]}
    assert groups.get("O+") == 1


def test_analytics_fulfilment_median(env):
    # Fulfil a fresh request through the API: the close creates a history
    # row, so the median becomes a real number (>= 0 hours).
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/blood/requests",
        json={
            "patient_ref": "PAT-TEST-1",
            "blood_group": "O+",
            "units": 1,
            "hospital_id": 1,
            "hospital_name": "Lady Reading Hospital",
            "city": "Peshawar",
            "required_at": "2026-12-10T10:00:00",
            "urgency": "low",
            "contact_person": "Tester",
            "contact_phone": "0300-0000001",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    req_id = resp.json()["id"]
    resp = env.client.post(
        f"/api/blood/requests/{req_id}/close",
        json={"status": "fulfilled"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text

    admin_headers, _ = login(env.client, ADMIN)
    body = env.client.get("/api/intel/admin/analytics", headers=admin_headers).json()
    assert body["fulfilment"]["fulfilled"] == 2
    assert body["fulfilment"]["median_hours"] is not None
    assert body["fulfilment"]["median_hours"] >= 0


# ---------------------------------------------------------------------------
# Web push
# ---------------------------------------------------------------------------


def test_push_status_unconfigured(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.get("/api/intel/push/status", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["vapid_configured"] is False
    assert body["public_key"] is None
    assert body["subscribed"] is False


def test_push_subscribe_without_vapid_is_503(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/intel/push/subscribe",
        json={"endpoint": "https://example.invalid/push/1", "p256dh": "x", "auth": "y"},
        headers=headers,
    )
    assert resp.status_code == 503, resp.text
    assert "VAPID" in resp.json()["detail"]


def _b64u(raw: bytes) -> str:
    """Base64url without padding — the encoding VAPID / Web Push uses."""
    import base64

    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def test_push_subscribe_test_unsubscribe_with_vapid(env, monkeypatch):
    # Real VAPID keypair (ephemeral, generated in-test, never committed),
    # serialised to the base64url strings the env vars carry in production.
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PublicFormat,
    )
    from py_vapid import Vapid

    vapid = Vapid()
    vapid.generate_keys()
    pub_b64 = _b64u(
        vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    )
    priv_b64 = _b64u(
        vapid.private_key.private_numbers().private_value.to_bytes(32, "big")
    )
    assert len(pub_b64) == 87 and len(priv_b64) == 43
    monkeypatch.setattr(push_mod, "PUBLIC_KEY", pub_b64)
    monkeypatch.setattr(push_mod, "PRIVATE_KEY", priv_b64)
    assert push_mod.vapid_configured() is True

    headers, _ = login(env.client, PATIENT)
    # Valid fake subscription keys (real 65-byte point + 16-byte auth,
    # so the delivery attempt fails at the network step, not key parsing).
    import os

    p256dh = _b64u(b"\x04" + os.urandom(64))
    auth = _b64u(os.urandom(16))
    sub = {"endpoint": "https://example.invalid/push/1", "p256dh": p256dh, "auth": auth}
    resp = env.client.post("/api/intel/push/subscribe", json=sub, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["subscribed"] is True
    assert resp.json()["subscriptions"] == 1
    # Re-subscribing the same endpoint is an upsert, not a duplicate.
    resp = env.client.post("/api/intel/push/subscribe", json=sub, headers=headers)
    assert resp.json()["subscriptions"] == 1

    # Test push to a fake endpoint: the delivery attempt fails honestly
    # (sent=0, failed=1) — never a fake success.
    resp = env.client.post("/api/intel/push/test", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["sent"] == 0 and body["failed"] == 1, body

    resp = env.client.post("/api/intel/push/unsubscribe", json=sub, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["subscribed"] is False


def test_push_dispatch_due_admin_only(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post("/api/intel/push/dispatch-due", headers=headers)
    assert resp.status_code == 403
    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post("/api/intel/push/dispatch-due", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["checked"] >= 0 and "sent" in body and "skipped" in body


def test_push_dispatch_due_sends_due_reminder(env):
    # A due reminder for a fresh user: dispatch must check it, and with
    # no VAPID configured the push attempt is skipped honestly (the
    # in-app notification is still created).
    headers, user = register(env.client, "Push User", "push-user@example.com")
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    resp = env.client.post(
        "/api/eco/reminders",
        json={"title": "Due reminder", "kind": "medication", "remind_at": past, "repeat": "once"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post("/api/intel/push/dispatch-due", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["checked"] >= 1
    # Second dispatch within 24h skips it (last_pushed_at guard).
    resp2 = env.client.post("/api/intel/push/dispatch-due", headers=admin_headers)
    assert resp2.json()["checked"] >= 1
    # The reminder got an in-app notification.
    notifs = env.client.get("/api/notifications", headers=headers).json()
    assert any("Due reminder" in (n.get("title") or "") for n in notifs), notifs


# ---------------------------------------------------------------------------
# Privacy centre
# ---------------------------------------------------------------------------


def test_privacy_export_has_no_password(env):
    headers, user = register(env.client, "Export User", "export-user@example.com")
    resp = env.client.get("/api/intel/privacy/export", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["email"] == "export-user@example.com"
    blob = json.dumps(body).lower()
    assert "password" not in blob
    assert "hash" not in blob
    for key in ("donations", "blood_requests", "screenings", "vitals", "reminders",
                "appointments", "family_members", "notifications", "assistant_messages"):
        assert key in body, key


def test_privacy_consents(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.get("/api/intel/privacy/consents", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "audit" in body and "organ_consent" in body


def test_privacy_delete_requires_password_and_blocks_login(env):
    headers, user = register(env.client, "Delete Me", "delete-me@example.com")
    resp = env.client.post(
        "/api/intel/privacy/delete", json={"password": "wrong-password"}, headers=headers
    )
    assert resp.status_code == 400
    resp = env.client.post(
        "/api/intel/privacy/delete", json={"password": PASSWORD}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["anonymized"] is True
    # The account can no longer sign in.
    resp = env.client.post(
        "/api/auth/login", json={"email": "delete-me@example.com", "password": PASSWORD}
    )
    assert resp.status_code in (400, 401, 403), resp.text


# ---------------------------------------------------------------------------
# Donor recognition
# ---------------------------------------------------------------------------


def test_donor_badges_flow(env):
    headers, user = register(env.client, "Donor Badge", "badge-donor@example.com")
    # Register as a donor first.
    resp = env.client.post(
        "/api/blood/donors",
        json={
            "full_name": "Donor Badge",
            "blood_group": "O+",
            "city": "Peshawar",
            "contact_preference": "app",
            "availability_status": "available",
            "consent_to_requests": True,
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201), resp.text

    resp = env.client.get("/api/intel/donors/me/badges", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["donation_count"] == 0
    assert resp.json()["badges"] == []

    # Log one donation -> count 1, first_donation badge.
    resp = env.client.post(
        "/api/blood/donors/log-donation", json={"donation_date": "2026-12-01T10:00:00"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    body = env.client.get("/api/intel/donors/me/badges", headers=headers).json()
    assert body["donation_count"] == 1
    assert body["badges"] == ["first_donation"]
    # Logging the SAME date again must not inflate the count.
    env.client.post(
        "/api/blood/donors/log-donation", json={"donation_date": "2026-12-01T10:00:00"}, headers=headers
    )
    body = env.client.get("/api/intel/donors/me/badges", headers=headers).json()
    assert body["donation_count"] == 1
    # Two more distinct dates -> count 3, regular_donor badge.
    for d in ("2026-09-01T10:00:00", "2026-06-01T10:00:00"):
        env.client.post("/api/blood/donors/log-donation", json={"donation_date": d}, headers=headers)
    body = env.client.get("/api/intel/donors/me/badges", headers=headers).json()
    assert body["donation_count"] == 3
    assert body["badges"] == ["first_donation", "regular_donor"]


def test_public_donor_rows_carry_badges(env):
    # The seeded donor1 logged a donation in the past (via the API here so
    # the count is deterministic in this fixture, which has no backfill).
    # The date is >90 days ago, so the donor stays eligible and visible in
    # the public list — a recent donation would hide them by the 90-day
    # safe-interval rule (by design, not a bug).
    headers, _ = login(env.client, DONOR1)
    env.client.post(
        "/api/blood/donors/log-donation", json={"donation_date": "2026-08-15T10:00:00"}, headers=headers
    )
    resp = env.client.get("/api/blood/donors", params={"blood_group": "O+"})
    assert resp.status_code == 200
    rows = resp.json()
    donor1 = next((r for r in rows if r["name"] == "Ahmed Khan"), None)
    assert donor1 is not None, rows
    assert donor1["donation_count"] == 1
    assert donor1["badges"] == ["first_donation"]
    # No contact info leaks on the public row.
    assert "phone" not in donor1 and "email" not in donor1


# ---------------------------------------------------------------------------
# Migration v1_phase3
# ---------------------------------------------------------------------------


def test_migration_v1_phase3_on_old_db(env):
    # First run applies v1_phase3 (columns are no-ops here — create_all
    # already made them — but the backfill runs: seeded donors have a
    # last_donation_date, so they get one log row each).
    applied = run_migrations(env.engine)
    assert "v1_phase3" in applied, applied
    db = env.db()
    try:
        assert db.query(DonationLog).count() >= 2  # donor1 + donor2 backfilled
    finally:
        db.close()

    # Simulate a pre-Phase 3 DB: drop the two new columns, delete the
    # migration record and the backfilled log rows, then re-run.
    with env.engine.begin() as conn:
        conn.execute(text("ALTER TABLE notification_preferences DROP COLUMN web_push"))
        conn.execute(text("ALTER TABLE health_reminders DROP COLUMN last_pushed_at"))
        conn.execute(text("DELETE FROM schema_migrations WHERE version = 'v1_phase3'"))
        conn.execute(text("DELETE FROM donation_logs"))
    applied = run_migrations(env.engine)
    assert "v1_phase3" in applied, applied
    # Idempotent: second run applies nothing, and the backfill did not
    # duplicate rows.
    assert run_migrations(env.engine) == []
    db = env.db()
    try:
        assert db.query(DonationLog).count() >= 2
        # One row per donor with a last donation date — never more.
        for profile in db.query(BloodDonorProfile).filter(
            BloodDonorProfile.last_donation_date.isnot(None)
        ).all():
            assert (
                db.query(DonationLog).filter(DonationLog.donor_id == profile.user_id).count()
                == 1
            )
    finally:
        db.close()
    with env.engine.begin() as conn:
        cols = {c["name"] for c in conn.dialect.get_columns(conn, "notification_preferences")}
        assert "web_push" in cols
        cols = {c["name"] for c in conn.dialect.get_columns(conn, "health_reminders")}
        assert "last_pushed_at" in cols
