"""LifeLink AI — Phase 1 acceptance tests (trust + blood loop).

Covers the Phase 1 contract from ui-review/expansion-brief.md:
- lifecycle pending -> matching -> contacted -> fulfilled (+ cancelled /
  expired), duplicate refusal, expiry + "still needed?" reminders,
- donor matching / accept / decline / completed, availability toggle +
  last-donation date + 90-day safe interval hiding donors,
- trust reports + admin resolution effects, verification requests +
  admin decision, notification centre + preferences,
- emergency contacts (max 3) + consent-gated emergency profile,
- rate limiting on request creation, audit log entries.

Same fixture style as test_journeys.py: fresh temp SQLite DB per test,
TestClient without a context manager (lifespan never runs, real DB untouched).
"""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    Notification,
    TrustReport,
    User,
    VerificationRequest,
)
from app.rate_limit import reset_for_tests  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

PASSWORD = "Test1234!"
DONOR1 = "donor1@lifelink.demo"
PATIENT = "patient@lifelink.demo"
ADMIN = "admin@lifelink.demo"
MOD = "mod@lifelink.demo"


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
    db_path = f"/tmp/lifelink_phase1_{uuid.uuid4().hex}.db"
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
    reset_for_tests()  # in-memory rate-limit buckets must not leak across tests
    client = TestClient(app)
    yield Env(client, session_factory, engine, db_path)
    app.dependency_overrides.clear()
    engine.dispose()
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


def login(client, email, password=PASSWORD):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def register(client, email, role="donor", name="Phase One User", city="Peshawar"):
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": PASSWORD, "role": role, "city": city},
    )
    assert resp.status_code in (200, 201), resp.text
    return login(client, email)


def register_donor(client, email, group="O+", last_donation_days_ago=None):
    headers, user = register(client, email)
    payload = {
        "full_name": f"Donor {email}",
        "blood_group": group,
        "city": "Peshawar",
        "availability_status": "available",
        "consent_to_requests": True,
    }
    if last_donation_days_ago is not None:
        payload["last_donation_date"] = (
            datetime.now(timezone.utc) - timedelta(days=last_donation_days_ago)
        ).isoformat()
    resp = client.post("/api/blood/donors", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return headers, user, resp.json()


def make_request(client, headers, patient_ref=None, group="O+", required_hours=6):
    resp = client.post(
        "/api/blood/requests",
        json={
            "patient_ref": patient_ref or f"P1-{uuid.uuid4().hex[:8]}",
            "blood_group": group,
            "units": 2,
            "hospital_name": "Lady Reading Hospital",
            "department": "Emergency",
            "city": "Peshawar",
            "lat": 34.0080,
            "lng": 71.5780,
            "required_at": (
                datetime.now(timezone.utc) + timedelta(hours=required_hours)
            ).isoformat(),
            "urgency": "high",
            "contact_person": "Test Person",
            "contact_phone": "0300-0000006",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _notifications(db, user_id, ntype=None):
    q = db.query(Notification).filter(Notification.user_id == user_id)
    if ntype:
        q = q.filter(Notification.type == ntype)
    return q.all()


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------


def test_lifecycle_pending_matching_contacted_fulfilled(env):
    client = env.client
    donor_headers, donor, _ = register_donor(client, "p1donor@lifelink.demo")
    patient_headers, _patient = register(client, "p1patient@lifelink.demo", role="patient")

    req = make_request(client, patient_headers)
    request_id = req["id"]
    # Donors were notified, so the request moved pending -> matching.
    assert req["status"] == "matching"
    assert req["expires_at"], "expires_at must be set on creation"

    db = env.db()
    try:
        notified = (
            db.query(BloodDonorResponse)
            .filter(
                BloodDonorResponse.request_id == request_id,
                BloodDonorResponse.donor_id == donor["id"],
            )
            .first()
        )
        assert notified is not None and notified.status == "notified"
        assert _notifications(db, donor["id"], "blood_request"), "donor not notified"
    finally:
        db.close()

    # Donor accepts -> contacted; requester is notified.
    resp = client.post(
        f"/api/blood/requests/{request_id}/respond",
        json={"status": "accepted", "notes": "On my way."},
        headers=donor_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"
    resp = client.get(f"/api/blood/requests/{request_id}", headers=patient_headers)
    assert resp.json()["status"] == "contacted"
    db = env.db()
    try:
        assert _notifications(db, _patient["id"], "blood_response"), "requester not notified of accept"
    finally:
        db.close()

    # Donor marks the donation completed -> last donation date is set.
    resp = client.post(
        f"/api/blood/requests/{request_id}/respond",
        json={"status": "completed"},
        headers=donor_headers,
    )
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/blood/donors/me", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["last_donation_date"], "completed should record the donation"
    assert resp.json()["available_from"], "available_from must be computed after donation"

    # Patient closes as fulfilled.
    resp = client.post(
        f"/api/blood/requests/{request_id}/close",
        json={"status": "fulfilled"},
        headers=patient_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "fulfilled"

    resp = client.get(f"/api/blood/requests/{request_id}/history", headers=patient_headers)
    transitions = [row["new_status"] for row in resp.json()]
    assert transitions == ["pending", "matching", "contacted", "fulfilled"], transitions

    # A fulfilled request cannot be answered or closed again.
    resp = client.post(
        f"/api/blood/requests/{request_id}/respond",
        json={"status": "accepted"},
        headers=donor_headers,
    )
    assert resp.status_code == 400, resp.text
    resp = client.post(
        f"/api/blood/requests/{request_id}/close",
        json={"status": "cancelled"},
        headers=patient_headers,
    )
    assert resp.status_code == 400, resp.text


def test_duplicate_request_rejected(env):
    client = env.client
    patient_headers, _ = register(client, "p1dup@lifelink.demo", role="patient")
    ref = f"P1-DUP-{uuid.uuid4().hex[:6]}"
    make_request(client, patient_headers, patient_ref=ref)
    resp = client.post(
        "/api/blood/requests",
        json={
            "patient_ref": ref, "blood_group": "O+", "units": 1, "city": "Peshawar",
            "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
            "urgency": "low", "contact_person": "X", "contact_phone": "0300-0000000",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 409, resp.text


def test_request_expiry(env):
    client = env.client
    patient_headers, patient = register(client, "p1exp@lifelink.demo", role="patient")
    req = make_request(client, patient_headers, required_hours=-1)
    request_id = req["id"]
    # First read after the required-by time sweeps it to expired.
    resp = client.get(f"/api/blood/requests/{request_id}", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "expired"
    db = env.db()
    try:
        assert _notifications(db, patient["id"], "blood_request_update"), "no expiry notice"
    finally:
        db.close()
    # An expired request cannot be answered.
    donor_headers, _, _ = register_donor(client, "p1expdonor@lifelink.demo")
    resp = client.post(
        f"/api/blood/requests/{request_id}/respond",
        json={"status": "accepted"},
        headers=donor_headers,
    )
    assert resp.status_code == 400, resp.text


def test_still_needed_reminder_and_confirm(env):
    client = env.client
    patient_headers, patient = register(client, "p1rem@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    request_id = req["id"]
    # Age the request past 48h in the DB; the next list triggers the sweep.
    db = env.db()
    try:
        row = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
        row.created_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=49)
        db.commit()
    finally:
        db.close()
    resp = client.get("/api/blood/requests", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    db = env.db()
    try:
        assert _notifications(db, patient["id"], "blood_request_reminder"), "no reminder sent"
        row = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
        assert row.reminder_sent_at is not None
    finally:
        db.close()
    # Confirming "still needed" extends expiry by 7 days and resets the cycle.
    resp = client.post(
        f"/api/blood/requests/{request_id}/confirm-still-needed", headers=patient_headers
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["reminder_sent_at"] is None
    expires = datetime.fromisoformat(body["expires_at"].replace("Z", "+00:00"))
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    delta = (expires - datetime.now(timezone.utc)).total_seconds()
    assert 6 * 24 * 3600 < delta <= 7 * 24 * 3600 + 60, f"expiry not ~7 days out: {delta}s"


def test_close_permissions(env):
    client = env.client
    patient_headers, _ = register(client, "p1close@lifelink.demo", role="patient")
    other_headers, _ = register(client, "p1other@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    resp = client.post(
        f"/api/blood/requests/{req['id']}/close",
        json={"status": "cancelled"},
        headers=other_headers,
    )
    assert resp.status_code == 403, resp.text
    resp = client.post(
        f"/api/blood/requests/{req['id']}/close",
        json={"status": "cancelled"},
        headers=patient_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "cancelled"


# ---------------------------------------------------------------------------
# Donor availability + 90-day safe interval
# ---------------------------------------------------------------------------


def test_waiting_period_hides_donor(env):
    client = env.client
    recent_headers, recent_user, recent_profile = register_donor(
        client, "p1recent@lifelink.demo", last_donation_days_ago=10
    )
    old_headers, old_user, old_profile = register_donor(
        client, "p1old@lifelink.demo", last_donation_days_ago=100
    )
    resp = client.get("/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"})
    assert resp.status_code == 200, resp.text
    # The public listing carries the donor PROFILE id, never the user id.
    ids = {d["id"] for d in resp.json()}
    assert old_profile["id"] in ids, "donor 100 days out must be listed"
    assert recent_profile["id"] not in ids, "donor 10 days out must be hidden"
    # The recent donor cannot accept a request either.
    patient_headers, _ = register(client, "p1wait@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    resp = client.post(
        f"/api/blood/requests/{req['id']}/respond",
        json={"status": "accepted"},
        headers=recent_headers,
    )
    assert resp.status_code == 400, resp.text
    assert "too recent" in resp.text or "eligible from" in resp.text
    # The old donor CAN accept.
    resp = client.post(
        f"/api/blood/requests/{req['id']}/respond",
        json={"status": "accepted"},
        headers=old_headers,
    )
    assert resp.status_code == 200, resp.text


def test_availability_toggle_and_log_donation(env):
    client = env.client
    headers, user, profile = register_donor(client, "p1avail@lifelink.demo", last_donation_days_ago=120)
    # Unavailable -> hidden from public search.
    resp = client.post(
        "/api/blood/donors/availability",
        json={"availability_status": "unavailable"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["availability_status"] == "unavailable"
    resp = client.get("/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"})
    assert profile["id"] not in {d["id"] for d in resp.json()}
    # Available again -> listed.
    resp = client.post(
        "/api/blood/donors/availability",
        json={"availability_status": "available"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"})
    assert profile["id"] in {d["id"] for d in resp.json()}
    # Log a donation -> hidden again, available_from ~90 days out.
    resp = client.post("/api/blood/donors/log-donation", json={}, headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["last_donation_date"]
    assert body["available_from"]
    available_from = datetime.fromisoformat(body["available_from"].replace("Z", "+00:00"))
    if available_from.tzinfo is None:
        available_from = available_from.replace(tzinfo=timezone.utc)
    delta = (available_from - datetime.now(timezone.utc)).total_seconds()
    assert 89 * 24 * 3600 < delta <= 90 * 24 * 3600 + 60, f"available_from not ~90 days: {delta}s"
    resp = client.get("/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"})
    assert profile["id"] not in {d["id"] for d in resp.json()}
    # A future donation date is refused.
    resp = client.post(
        "/api/blood/donors/log-donation",
        json={"donation_date": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text


# ---------------------------------------------------------------------------
# Trust reports
# ---------------------------------------------------------------------------


def test_trust_report_request_action_cancels(env):
    client = env.client
    patient_headers, patient = register(client, "p1rep@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    reporter_headers, _ = register(client, "p1reporter@lifelink.demo", role="patient")
    resp = client.post(
        "/api/trust/reports",
        json={"target_type": "blood_request", "target_id": req["id"], "reason": "Suspicious or fake", "details": "Test report."},
        headers=reporter_headers,
    )
    assert resp.status_code == 201, resp.text
    report = resp.json()
    assert report["status"] == "open"
    assert report["target_label"], "report should carry a target label"

    admin_headers, _ = login(client, ADMIN, password="Demo1234!")
    resp = client.get("/api/admin/trust-reports", params={"status": "open"}, headers=admin_headers)
    assert resp.status_code == 200, resp.text
    assert any(r["id"] == report["id"] for r in resp.json())

    resp = client.post(
        f"/api/admin/trust-reports/{report['id']}/resolve",
        json={"action": "action", "notes": "Confirmed fake."},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["effect"] == "blood request cancelled"
    resp = client.get(f"/api/blood/requests/{req['id']}", headers=patient_headers)
    assert resp.json()["status"] == "cancelled"
    # The reporter was told the outcome.
    db = env.db()
    try:
        reporter = db.query(User).filter(User.email == "p1reporter@lifelink.demo").first()
        assert _notifications(db, reporter.id, "report_update")
    finally:
        db.close()


def test_trust_report_validation_and_dismiss(env):
    client = env.client
    headers, user = register(client, "p1repv@lifelink.demo", role="patient")
    # Unknown target -> 404.
    resp = client.post(
        "/api/trust/reports",
        json={"target_type": "blood_request", "target_id": 999999, "reason": "Other"},
        headers=headers,
    )
    assert resp.status_code == 404, resp.text
    # Reporting yourself -> 400.
    resp = client.post(
        "/api/trust/reports",
        json={"target_type": "user", "target_id": user["id"], "reason": "Other"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text
    # A moderator can dismiss (but not decide verification requests).
    patient_headers, _ = register(client, "p1repv2@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    resp = client.post(
        "/api/trust/reports",
        json={"target_type": "blood_request", "target_id": req["id"], "reason": "Other"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    report_id = resp.json()["id"]
    mod_headers, _ = login(client, MOD, password="Demo1234!")
    resp = client.post(
        f"/api/admin/trust-reports/{report_id}/resolve",
        json={"action": "dismiss", "notes": "Looks fine."},
        headers=mod_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "dismissed"
    resp = client.get(f"/api/blood/requests/{req['id']}", headers=patient_headers)
    assert resp.json()["status"] == "matching", "dismiss must not change the request"


def test_trust_report_donor_action_deactivates(env):
    client = env.client
    donor_headers, donor_user, profile = register_donor(client, "p1bad@lifelink.demo", last_donation_days_ago=120)
    reporter_headers, _ = register(client, "p1repd@lifelink.demo", role="patient")
    resp = client.post(
        "/api/trust/reports",
        json={"target_type": "blood_donor", "target_id": profile["id"], "reason": "Abusive behaviour"},
        headers=reporter_headers,
    )
    assert resp.status_code == 201, resp.text
    admin_headers, _ = login(client, ADMIN, password="Demo1234!")
    resp = client.post(
        f"/api/admin/trust-reports/{resp.json()['id']}/resolve",
        json={"action": "action"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["effect"] == "donor profile deactivated"
    resp = client.get("/api/blood/donors", params={"blood_group": "O+", "city": "Peshawar"})
    assert profile["id"] not in {d["id"] for d in resp.json()}


# ---------------------------------------------------------------------------
# Verification requests
# ---------------------------------------------------------------------------


def test_verification_request_flow(env):
    client = env.client
    donor_headers, donor_user, _ = register_donor(client, "p1ver@lifelink.demo", last_donation_days_ago=120)
    resp = client.post(
        "/api/trust/verification-requests",
        json={"kind": "donor"},
        headers=donor_headers,
    )
    assert resp.status_code == 201, resp.text
    vr = resp.json()
    assert vr["status"] == "pending"
    # A second pending request for the same subject is refused.
    resp = client.post(
        "/api/trust/verification-requests",
        json={"kind": "donor"},
        headers=donor_headers,
    )
    assert resp.status_code == 409, resp.text
    # A moderator may list the queue but may NOT decide (admin-only).
    mod_headers, _ = login(client, MOD, password="Demo1234!")
    resp = client.get("/api/admin/verification-requests", params={"status": "pending"}, headers=mod_headers)
    assert resp.status_code == 200, resp.text
    assert any(r["id"] == vr["id"] for r in resp.json())
    resp = client.post(
        f"/api/admin/verification-requests/{vr['id']}/decision",
        json={"decision": "approve"},
        headers=mod_headers,
    )
    assert resp.status_code == 403, resp.text
    # Admin approves: the donor becomes verified and is notified.
    admin_headers, _ = login(client, ADMIN, password="Demo1234!")
    resp = client.post(
        f"/api/admin/verification-requests/{vr['id']}/decision",
        json={"decision": "approve", "review_note": "ID checked."},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "verified"
    db = env.db()
    try:
        user = db.query(User).filter(User.id == donor_user["id"]).first()
        assert user.is_verified, "approved donor must be marked verified"
        assert _notifications(db, donor_user["id"], "verification_update")
    finally:
        db.close()
    # The donor can see their own request state.
    resp = client.get("/api/trust/verification-requests/mine", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()[0]["status"] == "verified"


def test_verification_request_requires_donor_profile(env):
    client = env.client
    headers, _ = register(client, "p1vernoprofile@lifelink.demo", role="patient")
    resp = client.post(
        "/api/trust/verification-requests",
        json={"kind": "donor"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text


# ---------------------------------------------------------------------------
# Notifications: centre + preferences
# ---------------------------------------------------------------------------


def test_notification_preferences_gate_invitations(env):
    client = env.client
    donor_headers, donor_user, _ = register_donor(client, "p1quiet@lifelink.demo", last_donation_days_ago=120)
    # Defaults are all on.
    resp = client.get("/api/notifications/preferences", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["donor_invitations"] is True
    # Turn donor invitations off.
    resp = client.put(
        "/api/notifications/preferences",
        json={"donor_invitations": False},
        headers=donor_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["donor_invitations"] is False
    # A matching request is created: the donor is matched (response row)
    # but receives NO invitation notification.
    patient_headers, _ = register(client, "p1quietp@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    db = env.db()
    try:
        assert not _notifications(db, donor_user["id"], "blood_request"), "opted-out donor was notified"
        matched = (
            db.query(BloodDonorResponse)
            .filter(
                BloodDonorResponse.request_id == req["id"],
                BloodDonorResponse.donor_id == donor_user["id"],
            )
            .first()
        )
        assert matched is not None, "matching record must still exist"
    finally:
        db.close()


def test_notification_read_unread(env):
    client = env.client
    donor_headers, donor_user, _ = register_donor(client, "p1notif@lifelink.demo", last_donation_days_ago=120)
    patient_headers, _ = register(client, "p1notifp@lifelink.demo", role="patient")
    make_request(client, patient_headers)
    resp = client.get("/api/notifications", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    notes = resp.json()
    assert notes and all(not n["is_read"] for n in notes)
    first = notes[0]
    resp = client.post(f"/api/notifications/{first['id']}/read", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/notifications", headers=donor_headers)
    read = {n["id"]: n for n in resp.json()}
    assert read[first["id"]]["is_read"] is True
    resp = client.post("/api/notifications/read-all", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    resp = client.get("/api/notifications", headers=donor_headers)
    assert all(n["is_read"] for n in resp.json())


def test_responses_visibility(env):
    client = env.client
    donor_headers, donor_user, _ = register_donor(client, "p1resp@lifelink.demo", last_donation_days_ago=120)
    patient_headers, _ = register(client, "p1respp@lifelink.demo", role="patient")
    stranger_headers, _ = register(client, "p1stranger@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    client.post(
        f"/api/blood/requests/{req['id']}/respond",
        json={"status": "accepted"},
        headers=donor_headers,
    )
    # Requester sees responses with the donor name.
    resp = client.get(f"/api/blood/requests/{req['id']}/responses", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) >= 1
    assert resp.json()[0]["donor_name"]
    # A stranger gets 403.
    resp = client.get(f"/api/blood/requests/{req['id']}/responses", headers=stranger_headers)
    assert resp.status_code == 403, resp.text
    # The responding donor sees their own response.
    resp = client.get(f"/api/blood/requests/{req['id']}/responses", headers=donor_headers)
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 1
    assert resp.json()[0]["donor_id"] == donor_user["id"]


# ---------------------------------------------------------------------------
# Emergency contacts + profile
# ---------------------------------------------------------------------------


def test_emergency_contacts(env):
    client = env.client
    headers, user = register(client, "p1emerg@lifelink.demo", role="patient")
    ids = []
    for i in range(3):
        resp = client.post(
            "/api/emergency-contacts",
            json={"name": f"Contact {i}", "phone": f"0300-000000{i}", "relation": "Family"},
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
        ids.append(resp.json()["id"])
    # A fourth contact is refused (max 3).
    resp = client.post(
        "/api/emergency-contacts",
        json={"name": "Contact 3", "phone": "0300-0000003"},
        headers=headers,
    )
    assert resp.status_code == 409, resp.text
    # Update + delete work; another user sees none of these.
    resp = client.put(
        f"/api/emergency-contacts/{ids[0]}",
        json={"relation": "Brother"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["relation"] == "Brother"
    resp = client.delete(f"/api/emergency-contacts/{ids[2]}", headers=headers)
    assert resp.status_code == 204, resp.text
    resp = client.get("/api/emergency-contacts", headers=headers)
    assert len(resp.json()) == 2
    other_headers, _ = register(client, "p1emerg2@lifelink.demo", role="patient")
    resp = client.get("/api/emergency-contacts", headers=other_headers)
    assert resp.json() == []


def test_emergency_profile_consent(env):
    client = env.client
    headers, user = register(client, "p1emprof@lifelink.demo", role="patient")
    # No consent -> nothing is stored.
    resp = client.put(
        "/api/emergency-profile",
        json={"full_name": "Test", "blood_group": "O+", "consent_given": False},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text
    resp = client.put(
        "/api/emergency-profile",
        json={
            "full_name": "Test Person", "blood_group": "O+",
            "allergies": "Peanuts", "medications": "None",
            "preferred_hospital": "Lady Reading Hospital",
            "consent_given": True,
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["consent_given"] is True
    assert body["consent_at"], "consent timestamp must be recorded"
    assert body["allergies"] == "Peanuts"
    resp = client.get("/api/emergency-profile", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["full_name"] == "Test Person"


# ---------------------------------------------------------------------------
# Rate limiting + audit log
# ---------------------------------------------------------------------------


def test_rate_limit_request_creation(env):
    client = env.client
    headers, _ = register(client, "p1rate@lifelink.demo", role="patient")
    for i in range(5):
        resp = client.post(
            "/api/blood/requests",
            json={
                "patient_ref": f"P1-RATE-{i}-{uuid.uuid4().hex[:6]}",
                "blood_group": "O+", "units": 1, "city": "Peshawar",
                "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
                "urgency": "low", "contact_person": "X", "contact_phone": "0300-0000000",
            },
            headers=headers,
        )
        assert resp.status_code == 201, f"request {i}: {resp.text}"
    resp = client.post(
        "/api/blood/requests",
        json={
            "patient_ref": f"P1-RATE-5-{uuid.uuid4().hex[:6]}",
            "blood_group": "O+", "units": 1, "city": "Peshawar",
            "required_at": (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
            "urgency": "low", "contact_person": "X", "contact_phone": "0300-0000000",
        },
        headers=headers,
    )
    assert resp.status_code == 429, resp.text


def test_audit_log_records_phase1_actions(env):
    client = env.client
    patient_headers, _ = register(client, "p1audit@lifelink.demo", role="patient")
    req = make_request(client, patient_headers)
    admin_headers, _ = login(client, ADMIN, password="Demo1234!")
    resp = client.get("/api/admin/audit-log", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    actions = {row["action"] for row in resp.json()}
    assert "request_created" in actions, f"no request_created in audit log: {actions}"
