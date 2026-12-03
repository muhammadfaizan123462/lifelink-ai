"""LifeLink AI — end-to-end acceptance tests (Journeys A-F + extra checks).

API-level tests using pytest + fastapi.testclient.TestClient, per CONTRACT.md
"Tests" section. Private local demo only — nothing here deploys or publishes.

Setup notes (read before changing this file):
- Every test gets a FRESH temporary SQLite file DB (function-scoped fixture).
  The real ``backend/lifelink.db`` is NEVER touched: ``get_db`` is overridden
  with a session bound to the temp engine, and the TestClient is created
  WITHOUT a context manager so the app lifespan (which seeds the real DB
  via the real SessionLocal) never runs.
- GET /api/notifications now exists (added by the coordinator after the first
  test run); Journey A still checks the Notification rows directly in the
  temp DB, which is also valid. Likewise InventoryUpdateLog / OrganConsent
  separation are checked directly in the DB.
- Deviations from the contract, found by reading the routers first:
  * POST /api/community/posts accepts no ``is_verified_campaign`` field —
    created posts are always ``is_verified_campaign=False``.
  * POST /api/admin/reports/{id}/resolve with action="action" records a
    ModerationAction "remove_post" AND flips the post's status to "removed"
    (fixed by the coordinator after the first test run; Journey D asserts it).
  * Marketplace complete sets handover_status="completed"; the seeded demo
    row was normalised to "completed" as well.
  * All 5 seeded marketplace items are status "available" (fix round 2):
    the public listing filters status=available, so a "donated" seeded
    item was invisible there while admin stats counted all 5. Journey C
    still creates a fresh wheelchair item for its request flow instead of
    reusing the seeded one, so the seeded item stays untouched by tests.
"""
import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Make `app.*` importable regardless of how pytest is invoked.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    BloodDonorResponse,
    BloodInventory,
    CommunityComment,
    CommunityPost,
    CommunityReport,
    InventoryUpdateLog,
    Notification,
    OrganConsent,
    User,
)
from app.seed import seed_demo_data  # noqa: E402

DEMO_PASSWORD = "Demo1234!"
DISCLAIMER = "Preliminary result only — not a diagnosis"

DONOR1 = "donor1@lifelink.demo"
DONOR2 = "donor2@lifelink.demo"
PATIENT = "patient@lifelink.demo"
STAFF = "staff@lrh.demo"
MOD = "mod@lifelink.demo"
ORG = "org@lifelink.demo"


# ---------------------------------------------------------------------------
# Fixture: fresh temp DB + TestClient per test
# ---------------------------------------------------------------------------


class Env:
    """Handles handed to each test: client + a way to open temp-DB sessions."""

    def __init__(self, client, session_factory, engine, db_path):
        self.client = client
        self._session_factory = session_factory
        self.engine = engine
        self.db_path = db_path

    def db(self):
        """Open a NEW session on the temp DB (caller must close it)."""
        return self._session_factory()


@pytest.fixture()
def env():
    db_path = f"/tmp/lifelink_test_{uuid.uuid4().hex}.db"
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
    # NOTE: deliberately NOT `with TestClient(...)` — entering the context
    # manager would run the app lifespan, which seeds the REAL lifelink.db.
    client = TestClient(app)
    yield Env(client, session_factory, engine, db_path)
    app.dependency_overrides.clear()
    engine.dispose()
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def login(client, email, password=DEMO_PASSWORD):
    """Log in; return (headers, user-dict). Asserts the login itself works."""
    resp = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    assert body["access_token"], "login returned no access token"
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def lady_reading_id(client):
    resp = client.get("/api/hospitals", params={"city": "Peshawar"})
    assert resp.status_code == 200, resp.text
    hospitals = resp.json()
    lrh = next(
        (h for h in hospitals if h["name"] == "Lady Reading Hospital"), None
    )
    assert lrh is not None, f"Lady Reading Hospital not in seeded list: {hospitals}"
    return lrh["id"]


def parse_iso(value):
    """Parse an ISO datetime string (naive values are treated as UTC)."""
    assert value, "expected a datetime string, got none"
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# ---------------------------------------------------------------------------
# Journey A — blood request: create -> notify donor -> accept -> fulfil
# ---------------------------------------------------------------------------


def test_journey_a_blood_request(env):
    client = env.client
    donor_headers, donor = login(client, DONOR1)
    patient_headers, patient = login(client, PATIENT)
    assert donor["email"] == DONOR1
    lrh_id = lady_reading_id(client)

    # Patient creates a critical O+ request at Lady Reading, 2 units.
    payload = {
        "patient_ref": "DEMO-JOURNEY-A-001",
        "blood_group": "O+",
        "units": 2,
        "hospital_id": lrh_id,
        "hospital_name": "Lady Reading Hospital",
        "department": "Emergency",
        "city": "Peshawar",
        "lat": 34.0080,
        "lng": 71.5780,
        "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
        "urgency": "critical",
        "contact_person": "Bilal Ahmed (DEMO)",
        "contact_phone": "0300-0000006",
    }
    resp = client.post("/api/blood/requests", json=payload, headers=patient_headers)
    assert resp.status_code == 201, resp.text
    req = resp.json()
    assert req["blood_group"] == "O+"
    assert req["units"] == 2
    assert req["hospital_id"] == lrh_id
    assert req["hospital_name"] == "Lady Reading Hospital"
    assert req["city"] == "Peshawar"
    assert req["urgency"] == "critical"
    # Phase 1 lifecycle: pending on create, then matching once donors are
    # notified (donor1 is O+ / Peshawar / available, so matching runs).
    assert req["status"] == "matching"
    request_id = req["id"]

    # Donor1 (O+, available, Peshawar) must have been notified.
    # No GET /api/notifications endpoint exists, so check the DB directly.
    db = env.db()
    try:
        notes = (
            db.query(Notification)
            .filter(
                Notification.user_id == donor["id"],
                Notification.type == "blood_request",
            )
            .all()
        )
        assert any(
            f"/blood/requests/{request_id}" in (n.link or "")
            for n in notes
        ), f"no blood_request notification for donor1 re request {request_id}: {[(n.type, n.link) for n in notes]}"
        assert any("O+" in (n.title or "") for n in notes)
        notified_row = (
            db.query(BloodDonorResponse)
            .filter(
                BloodDonorResponse.request_id == request_id,
                BloodDonorResponse.donor_id == donor["id"],
            )
            .first()
        )
        assert notified_row is not None, "no BloodDonorResponse row for donor1"
        assert notified_row.status == "notified"
    finally:
        db.close()

    # Donor1 accepts.
    resp = client.post(
        f"/api/blood/requests/{request_id}/respond",
        json={"status": "accepted", "notes": "Can donate this evening (DEMO)."},
        headers=donor_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"

    # Request is now contacted (a donor accepted).
    resp = client.get(
        f"/api/blood/requests/{request_id}", headers=patient_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "contacted"

    # Patient closes it as fulfilled.
    resp = client.post(
        f"/api/blood/requests/{request_id}/close",
        json={"status": "fulfilled"},
        headers=patient_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "fulfilled"

    # History shows pending -> matching -> contacted -> fulfilled, in order.
    resp = client.get(
        f"/api/blood/requests/{request_id}/history", headers=patient_headers
    )
    assert resp.status_code == 200, resp.text
    transitions = [row["new_status"] for row in resp.json()]
    assert transitions == ["pending", "matching", "contacted", "fulfilled"], transitions


# ---------------------------------------------------------------------------
# Journey B — hospital staff updates blood inventory
# ---------------------------------------------------------------------------


def test_journey_b_inventory_update(env):
    client = env.client
    staff_headers, staff = login(client, STAFF)
    lrh_id = lady_reading_id(client)

    resp = client.put(
        f"/api/hospitals/{lrh_id}/inventory",
        json={"blood": [{"blood_group": "O+", "units_available": 99, "status": "available"}]},
        headers=staff_headers,
    )
    assert resp.status_code == 200, resp.text
    updated = {row["blood_group"]: row for row in resp.json()["blood"]}
    assert updated["O+"]["units_available"] == 99
    assert updated["O+"]["status"] == "available"

    # GET shows the new units AND a recent verified_at (within 5 minutes).
    resp = client.get(f"/api/hospitals/{lrh_id}/inventory")
    assert resp.status_code == 200, resp.text
    blood = {row["blood_group"]: row for row in resp.json()["blood"]}
    assert blood["O+"]["units_available"] == 99
    verified_at = parse_iso(blood["O+"]["verified_at"])
    age_seconds = (datetime.now(timezone.utc) - verified_at).total_seconds()
    assert -60 <= age_seconds <= 300, f"verified_at not recent: {verified_at} ({age_seconds}s ago)"

    # An InventoryUpdateLog row exists for this change.
    db = env.db()
    try:
        logs = (
            db.query(InventoryUpdateLog)
            .filter(
                InventoryUpdateLog.hospital_id == lrh_id,
                InventoryUpdateLog.entity_type == "blood",
            )
            .all()
        )
        assert logs, "no InventoryUpdateLog rows for this hospital"
        assert any(
            (log.new_value or {}).get("units_available") == 99 for log in logs
        ), f"no log row with 99 units: {[log.new_value for log in logs]}"
        assert any(log.updated_by == staff["id"] for log in logs)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Journey C — wheelchair via the marketplace, request -> accept -> handover
# ---------------------------------------------------------------------------


def test_journey_c_wheelchair_marketplace(env):
    client = env.client
    donor_headers, donor = login(client, DONOR1)
    patient_headers, _patient = login(client, PATIENT)

    # The seeded wheelchair item is "available" (fix round 2: all 5 seeded
    # items must show in the public listing), so the donor still lists a
    # fresh wheelchair item for this journey (the contract allows creating
    # one if none open) to keep the seeded item untouched.
    seeded = client.get(
        "/api/marketplace/items",
        params={"category": "wheelchair", "status": "available"},
    )
    assert seeded.status_code == 200, seeded.text
    assert len(seeded.json()) == 1, (
        "expected exactly the seeded available wheelchair item, "
        f"got {seeded.json()}"
    )
    assert seeded.json()[0]["title"].startswith("Manual Wheelchair"), seeded.json()

    resp = client.post(
        "/api/marketplace/items",
        json={
            "title": "Manual Wheelchair — Journey C (DEMO)",
            "category": "wheelchair",
            "description": "Gently used manual wheelchair, good condition. Free donation (DEMO).",
            "condition": "good",
            "city": "Peshawar",
            "lat": 34.0085,
            "lng": 71.5790,
        },
        headers=donor_headers,
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["category"] == "wheelchair"
    assert item["status"] == "available"
    item_id = item["id"]

    # Patient requests it.
    resp = client.post(
        f"/api/marketplace/items/{item_id}/request",
        json={"message": "My father needs a wheelchair after surgery (DEMO)."},
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    req = resp.json()
    assert req["status"] == "pending"
    assert req["item_id"] == item_id
    request_id = req["id"]

    # Donor accepts -> item becomes reserved.
    resp = client.post(
        f"/api/marketplace/requests/{request_id}/accept", headers=donor_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"
    resp = client.get(f"/api/marketplace/items/{item_id}")
    assert resp.json()["status"] == "reserved"

    # Donor completes the handover.
    resp = client.post(
        f"/api/marketplace/requests/{request_id}/complete", headers=donor_headers
    )
    assert resp.status_code == 200, resp.text
    done = resp.json()
    assert done["status"] == "completed"
    assert done["handover_status"] == "completed"
    assert done["handover_at"] is not None, "handover_at must be set on completion"

    resp = client.get(f"/api/marketplace/items/{item_id}")
    assert resp.json()["status"] == "donated"


# ---------------------------------------------------------------------------
# Journey D — community post: comment + share + report -> moderator resolves
# ---------------------------------------------------------------------------


def test_journey_d_community_moderation(env):
    client = env.client
    patient_headers, _ = login(client, PATIENT)
    donor1_headers, _ = login(client, DONOR1)
    donor2_headers, _ = login(client, DONOR2)
    org_headers, _ = login(client, ORG)
    mod_headers, _ = login(client, MOD)

    # Patient creates a verified-charity-style campaign post. The API has no
    # is_verified_campaign input, so a created post is always False here.
    # Body/title avoid the medical-claim keywords (doctor/cure/guarantee/
    # treatment/100%) so the post is published, not auto-flagged under_review.
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "Winter blankets collection for families in Peshawar (DEMO)",
            "body": (
                "We are collecting warm blankets and winter clothes for families "
                "in Nowshera. Drop-off at the Peshawar office on weekdays. "
                "Every blanket helps a family stay warm this winter. (DEMO)"
            ),
            "category": "general_donations",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    post = resp.json()
    assert post["status"] == "published", post
    assert post["category"] == "general_donations"
    assert post["is_verified_campaign"] is False  # API offers no way to set True
    post_id = post["id"]

    # Another user comments.
    resp = client.post(
        f"/api/community/posts/{post_id}/comment",
        json={"body": "I will drop off blankets tomorrow. (DEMO)"},
        headers=donor1_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["body"].startswith("I will drop off blankets")

    # A second user shares it.
    resp = client.post(
        f"/api/community/posts/{post_id}/share", headers=donor2_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["shares_count"] >= 1

    # A third user reports it as suspicious.
    resp = client.post(
        f"/api/community/posts/{post_id}/report",
        json={
            "reason": "Suspicious — looks like a scam",
            "details": "Testing the moderation flow (DEMO).",
        },
        headers=org_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["reported"] is True

    # Moderator finds the report in the admin list and resolves it.
    resp = client.get(
        "/api/admin/reports", params={"status": "open"}, headers=mod_headers
    )
    assert resp.status_code == 200, resp.text
    report = next(
        (r for r in resp.json() if r["post_id"] == post_id), None
    )
    assert report is not None, f"no open report for post {post_id}: {resp.json()}"
    assert report["status"] == "open"
    report_id = report["id"]

    resp = client.post(
        f"/api/admin/reports/{report_id}/resolve",
        json={"action": "action", "notes": "Reviewed — actioned by moderator (DEMO)."},
        headers=mod_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "actioned"

    # Report is actioned in the admin list.
    resp = client.get(
        "/api/admin/reports", params={"status": "actioned"}, headers=mod_headers
    )
    assert resp.status_code == 200, resp.text
    assert any(r["id"] == report_id for r in resp.json())

    # Post state after fix: resolve(action) records a ModerationAction
    # "remove_post" AND flips the post's status to removed. The public
    # endpoint then hides removed posts (404) — correct moderation behaviour.
    resp = client.get(f"/api/community/posts/{post_id}")
    assert resp.status_code == 404, resp.text
    db = env.db()
    try:
        row = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
        assert row is not None and row.status == "removed"
        assert (
            db.query(CommunityComment)
            .filter(CommunityComment.post_id == post_id)
            .count()
            >= 1
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Journey E — organ consent is separate from User; referral only, no matching
# ---------------------------------------------------------------------------


def test_journey_e_organ_consent(env):
    client = env.client
    patient_headers, patient = login(client, PATIENT)

    # Register interest (upserts the seeded "interested" row for this user).
    resp = client.post(
        "/api/organ/register-interest",
        json={
            "consent_status": "registered",
            "institution": "SIUT Karachi (demo referral)",
            "notes": "Journey E test (DEMO).",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    consent = resp.json()
    assert consent["consent_status"] == "registered"
    assert consent["referred_institution"] == "SIUT Karachi (demo referral)"
    assert consent["user_id"] == patient["id"]

    # OrganConsent row exists SEPARATELY: its own table, and the User table
    # has no organ-consent column at all.
    db = env.db()
    try:
        row = (
            db.query(OrganConsent)
            .filter(OrganConsent.user_id == patient["id"])
            .one_or_none()
        )
        assert row is not None, "no OrganConsent row for the patient"
        assert row.consent_status == "registered"
        assert "consent_status" not in User.__table__.columns
        assert "organ" not in {
            c.name for c in User.__table__.columns
        }, "User table must not carry organ fields"
        user_row = db.query(User).filter(User.id == patient["id"]).one()
        assert user_row.role == "patient"  # the User row itself is unchanged
    finally:
        db.close()

    # The public /me response also carries no organ fields.
    resp = client.get("/api/auth/me", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert "consent_status" not in resp.json()
    assert "organ" not in json.dumps(resp.json()).lower()

    # My-consent agrees with the registration.
    resp = client.get("/api/organ/my-consent", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["consent_status"] == "registered"

    # Institutions: referral list only.
    resp = client.get("/api/organ/institutions", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    institutions = resp.json()["institutions"]
    assert len(institutions) >= 3
    names = [i["name"] for i in institutions]
    assert any("SIUT" in n for n in names)
    assert any("Shaukat Khanum" in n for n in names)
    assert any("PKLI" in n for n in names)
    assert all("demo referral" in n.lower() for n in names)

    # No organ matching endpoint: /api/match/organ is referral info ONLY.
    resp = client.get("/api/match/organ", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert set(data.keys()) == {"institutions", "guidance", "note"}, data.keys()
    assert "recipients" not in data and "matches" not in data
    assert "matched" not in data and "donors" not in data
    assert len(data["institutions"]) >= 3
    assert "does not match" in data["note"].lower()

    # Withdraw consent.
    resp = client.post("/api/organ/withdraw-consent", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["consent_status"] == "withdrawn"

    db = env.db()
    try:
        row = (
            db.query(OrganConsent)
            .filter(OrganConsent.user_id == patient["id"])
            .one()
        )
        assert row.consent_status == "withdrawn"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Journey F — Health Lab diabetes screener, all-yes -> high band + disclaimer
# ---------------------------------------------------------------------------


def test_journey_f_health_lab_diabetes(env):
    client = env.client
    patient_headers, patient = login(client, PATIENT)

    resp = client.get("/api/health-lab/screeners")
    assert resp.status_code == 200, resp.text
    screeners = resp.json()
    assert len(screeners) == 25, f"expected 25 screeners, got {len(screeners)}"
    ids = {s["id"] for s in screeners}
    assert "diabetes_risk" in ids
    for expected in (
        "hypertension_risk", "heart_disease_risk", "anemia_risk",
        "depression_phq2", "anxiety_gad2", "tb_symptoms",
        "diabetic_retinopathy_risk", "lung_cancer_risk", "parkinsons_risk",
        "alzheimers_memory_risk", "breast_cancer_risk", "blood_cancer_risk",
        "oral_cancer_risk", "brain_tumour_risk", "covid_severity_risk",
        "pregnancy_complications_risk",
    ):
        assert expected in ids, f"missing screener {expected}"

    # All-yes answers, built from the screener's own question list.
    resp = client.get("/api/health-lab/screeners/diabetes_risk")
    assert resp.status_code == 200, resp.text
    questions = resp.json()["questions"]
    assert questions, "diabetes_risk has no questions"
    answers = {q["id"]: "yes" for q in questions}

    resp = client.post(
        "/api/health-lab/screen/diabetes_risk",
        json={"answers": answers},
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    result = resp.json()
    assert result["band"] == "high", result
    assert result["disclaimer"] == DISCLAIMER
    assert result["result_text"], "result_text must be present"
    assert result["recommendations"], "recommendations must be present"
    assert result["doctor_review_available"] is True
    screening_id = result["screening_id"]
    assert isinstance(screening_id, int)

    # Request doctor review on that screening.
    resp = client.post(
        f"/api/health-lab/screenings/{screening_id}/request-review",
        headers=patient_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["doctor_review_requested"] is True
    assert resp.json()["doctor_review_status"] == "requested"

    resp = client.get("/api/health-lab/my-screenings", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    mine = next(
        (s for s in resp.json() if s["id"] == screening_id), None
    )
    assert mine is not None
    assert mine["doctor_review_requested"] is True
    assert mine["result_band"] == "high"


# ---------------------------------------------------------------------------
# Journey F (continued) — the 10 new screeners: all-no -> low band,
# all-yes -> high band, disclaimer on every result, doctor review works.
# ---------------------------------------------------------------------------

NEW_SCREENER_IDS = (
    "diabetic_retinopathy_risk",
    "lung_cancer_risk",
    "parkinsons_risk",
    "alzheimers_memory_risk",
    "breast_cancer_risk",
    "blood_cancer_risk",
    "oral_cancer_risk",
    "brain_tumour_risk",
    "covid_severity_risk",
    "pregnancy_complications_risk",
)


@pytest.mark.parametrize("screener_id", NEW_SCREENER_IDS)
def test_journey_f_new_screeners_bands_and_disclaimer(env, screener_id):
    client = env.client
    patient_headers, _patient = login(client, PATIENT)

    resp = client.get(f"/api/health-lab/screeners/{screener_id}")
    assert resp.status_code == 200, resp.text
    questions = resp.json()["questions"]
    assert questions, f"{screener_id} has no questions"
    assert resp.json()["disclaimer"] == DISCLAIMER

    # All-no answers -> low band, still carries the disclaimer.
    resp = client.post(
        f"/api/health-lab/screen/{screener_id}",
        json={"answers": {q["id"]: "no" for q in questions}},
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    low = resp.json()
    assert low["band"] == "low", low
    assert low["disclaimer"] == DISCLAIMER
    assert low["result_text"] and low["recommendations"]
    assert low["doctor_review_available"] is True

    # All-yes answers -> high band, disclaimer, and doctor-review flow works.
    resp = client.post(
        f"/api/health-lab/screen/{screener_id}",
        json={"answers": {q["id"]: "yes" for q in questions}},
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    high = resp.json()
    assert high["band"] == "high", high
    assert high["disclaimer"] == DISCLAIMER
    assert high["result_text"] and high["recommendations"]
    assert "doctor" in high["result_text"].lower() or any(
        "doctor" in r.lower() for r in high["recommendations"]
    ), f"{screener_id} high band must route to a doctor"

    resp = client.post(
        f"/api/health-lab/screenings/{high['screening_id']}/request-review",
        headers=patient_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["doctor_review_requested"] is True
    assert resp.json()["doctor_review_status"] == "requested"


# ---------------------------------------------------------------------------
# Extra checks — auth, roles, contact privacy, unconfirmed inventory
# ---------------------------------------------------------------------------


def test_extra_auth_and_roles(env):
    client = env.client

    # Wrong password -> 401.
    resp = client.post(
        "/api/auth/login",
        json={"email": PATIENT, "password": "WrongPassword123!"},
    )
    assert resp.status_code == 401, resp.text

    # No token on protected endpoints -> 401.
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401, resp.text
    resp = client.post(
        "/api/blood/requests",
        json={
            "patient_ref": "X", "blood_group": "O+", "units": 1,
            "city": "Peshawar",
            "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
            "urgency": "low", "contact_person": "X", "contact_phone": "0300-0000000",
        },
    )
    assert resp.status_code == 401, resp.text

    # Donor role calling an admin endpoint -> 403.
    donor_headers, _ = login(client, DONOR1)
    resp = client.get("/api/admin/stats", headers=donor_headers)
    assert resp.status_code == 403, resp.text
    resp = client.get("/api/admin/reports", headers=donor_headers)
    assert resp.status_code == 403, resp.text

    # ...while an admin CAN call it (sanity check the 403 is role-based).
    admin_headers, _ = login(client, "admin@lifelink.demo")
    resp = client.get("/api/admin/stats", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["users"] >= 7


def test_extra_contact_privacy_and_unconfirmed_inventory(env):
    client = env.client

    # Public donor search contains NO phone/email fields anywhere.
    resp = client.get(
        "/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"}
    )
    assert resp.status_code == 200, resp.text
    donors = resp.json()
    assert donors, "expected at least one O+ donor in Peshawar"
    allowed_keys = {
        "id", "name", "blood_group", "city", "availability_status", "distance_km",
        # Phase 1: "available from" is public, non-contact availability info.
        "available_from",
    }
    for donor in donors:
        assert set(donor.keys()) <= allowed_keys, donor
    raw = resp.text.lower()
    assert "phone" not in raw and "email" not in raw
    assert "0300" not in resp.text and "@" not in resp.text

    # Public user profile is also contact-free.
    donor_headers, donor = login(client, DONOR1)
    resp = client.get(f"/api/users/{donor['id']}")
    assert resp.status_code == 200, resp.text
    assert set(resp.json().keys()) == {"id", "name", "role", "city", "verified"}

    # Inventory unconfirmed state exists in seeded data (never invented):
    # Lady Reading has B- and AB- blood as unconfirmed with no verified_at.
    lrh_id = lady_reading_id(client)
    resp = client.get(f"/api/hospitals/{lrh_id}/inventory")
    assert resp.status_code == 200, resp.text
    unconfirmed_blood = [
        row for row in resp.json()["blood"] if row["status"] == "unconfirmed"
    ]
    assert unconfirmed_blood, "expected at least one unconfirmed blood group"
    assert any(row["blood_group"] in ("B-", "AB-") for row in unconfirmed_blood)
    assert all(row["verified_at"] is None for row in unconfirmed_blood)

    db = env.db()
    try:
        assert (
            db.query(BloodInventory)
            .filter(BloodInventory.status == "unconfirmed")
            .count()
            >= 1
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Extra — notifications REST endpoints (added by coordinator)
# ---------------------------------------------------------------------------


def test_extra_notifications_endpoints(env):
    client = env.client
    donor_headers, _donor = login(client, DONOR1)
    patient_headers, _patient = login(client, PATIENT)

    # Fresh donor starts with no notifications.
    resp = client.get("/api/notifications", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json() == []

    # Patient creates an O+ request; donor1 (O+, Peshawar) gets notified.
    lrh_id = lady_reading_id(client)
    payload = {
        "patient_ref": "DEMO-NOTIF-001",
        "blood_group": "O+",
        "units": 1,
        "hospital_id": lrh_id,
        "hospital_name": "Lady Reading Hospital",
        "department": "Emergency",
        "city": "Peshawar",
        "lat": 34.0080,
        "lng": 71.5780,
        "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
        "urgency": "high",
        "contact_person": "Test Contact (DEMO)",
        "contact_phone": "0300-0000007",
    }
    resp = client.post("/api/blood/requests", json=payload, headers=patient_headers)
    assert resp.status_code == 201, resp.text

    resp = client.get("/api/notifications", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    notes = resp.json()
    assert len(notes) >= 1
    assert notes[0]["is_read"] is False
    assert notes[0]["type"] == "blood_request"

    note_id = notes[0]["id"]
    resp = client.post(f"/api/notifications/{note_id}/read", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/notifications", headers=donor_headers)
    assert any(n["id"] == note_id and n["is_read"] is True for n in resp.json())

    resp = client.post("/api/notifications/read-all", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/notifications", headers=donor_headers)
    assert all(n["is_read"] is True for n in resp.json())

    # Another user cannot mark this donor's notification as read.
    resp = client.post(f"/api/notifications/{note_id}/read", headers=patient_headers)
    assert resp.status_code == 404, resp.text

    # Unauthenticated access is rejected.
    resp = client.get("/api/notifications")
    assert resp.status_code == 401, resp.text
