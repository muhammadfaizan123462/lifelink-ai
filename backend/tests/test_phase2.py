"""LifeLink AI — Phase 2 acceptance tests (healthcare ecosystem).

Covers the Phase 2 contract from ui-review/expansion-brief.md:
- doctor directory + appointment requests (create / duplicate 409 /
  decide / cancel + permissions),
- pharmacy + medicine info directory (no dosage anywhere),
- diagnostic lab directory (test filter), ambulance directory
  (no availability claims),
- vitals log + reminders (owner-only, family-member scoping),
- family profiles (consent-gated), education library,
- community help requests (no phone numbers in public text),
- caregivers (one listing per user, no phone numbers),
- marketplace safeguards (30-day expiry sweep, mark as given,
  medicine listings blocked, report -> admin hides listing),
- verified-volunteer badge (request -> admin approve -> badge on posts),
- campaign tools (blood-drive filter, RSVP cancel, organiser dashboard,
  confirm, close),
- hospital service finder (service + wheelchair filters),
- migration v1_phase2 on a pre-Phase 2 database.

Same fixture style as test_phase1.py: fresh temp SQLite DB per test,
TestClient without a context manager (lifespan never runs, real DB untouched).
"""
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.migrations import run_migrations  # noqa: E402
from app.models import MarketplaceItem, User  # noqa: E402
from app.rate_limit import reset_for_tests  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

PASSWORD = "Demo1234!"
DONOR1 = "donor1@lifelink.demo"
DONOR2 = "donor2@lifelink.demo"
PATIENT = "patient@lifelink.demo"
ADMIN = "admin@lifelink.demo"
ORG = "org@lifelink.demo"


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
    db_path = f"/tmp/lifelink_phase2_{uuid.uuid4().hex}.db"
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
# Doctors + appointments
# ---------------------------------------------------------------------------


def test_doctors_list_and_filters(env):
    resp = env.client.get("/api/eco/doctors")
    assert resp.status_code == 200, resp.text
    doctors = resp.json()
    assert len(doctors) == 6, doctors
    assert all("is_verified" in d for d in doctors)

    resp = env.client.get("/api/eco/doctors", params={"specialty": "Cardiology"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Dr. Ayesha Khan"

    resp = env.client.get("/api/eco/doctors", params={"specialty": "Paediatrics"})
    assert len(resp.json()) == 1
    # hospital filter: LRH has 2 seeded doctors
    lrh = env.client.get("/api/hospitals", params={"city": "Peshawar"}).json()
    lrh_id = next(h["id"] for h in lrh if h["slug"] == "lady-reading-hospital")
    resp = env.client.get("/api/eco/doctors", params={"hospital_id": lrh_id})
    assert len(resp.json()) == 2, resp.json()

    resp = env.client.get("/api/eco/doctors/99999")
    assert resp.status_code == 404


def test_doctor_create_admin_only(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/eco/doctors",
        json={"name": "Dr. Test", "specialty": "Medicine", "city": "Peshawar"},
        headers=headers,
    )
    assert resp.status_code == 403, resp.text

    headers, _ = login(env.client, ADMIN)
    resp = env.client.post(
        "/api/eco/doctors",
        json={"name": "Dr. Test", "specialty": "Medicine", "city": "Peshawar",
              "is_verified": True},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["is_verified"] is True
    assert resp.json()["is_demo"] is False


def test_appointment_flow(env):
    headers, _ = login(env.client, PATIENT)
    doctors = env.client.get("/api/eco/doctors").json()
    doc_id = doctors[0]["id"]

    # Bad date -> 400
    resp = env.client.post(
        "/api/eco/appointments",
        json={"doctor_id": doc_id, "preferred_date": "tomorrow"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text

    resp = env.client.post(
        "/api/eco/appointments",
        json={"doctor_id": doc_id, "preferred_date": "2026-12-10",
              "preferred_time": "10:00 AM", "reason": "Follow-up check"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    appt = resp.json()
    assert appt["status"] == "pending"
    assert appt["doctor_name"] == doctors[0]["name"]

    # Duplicate pending request for the same doctor -> 409
    resp = env.client.post(
        "/api/eco/appointments",
        json={"doctor_id": doc_id, "preferred_date": "2026-12-11"},
        headers=headers,
    )
    assert resp.status_code == 409, resp.text

    # Mine lists it
    resp = env.client.get("/api/eco/appointments/mine", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    # A random user cannot decide (403); admin can confirm
    headers2, _ = login(env.client, DONOR1)
    resp = env.client.post(
        f"/api/eco/appointments/{appt['id']}/decide",
        json={"decision": "confirmed", "note": "Come at 10 AM"},
        headers=headers2,
    )
    assert resp.status_code == 403, resp.text

    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post(
        f"/api/eco/appointments/{appt['id']}/decide",
        json={"decision": "confirmed", "note": "Come at 10 AM"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "confirmed"

    # Deciding again -> 400
    resp = env.client.post(
        f"/api/eco/appointments/{appt['id']}/decide",
        json={"decision": "declined"},
        headers=admin_headers,
    )
    assert resp.status_code == 400, resp.text

    # Owner cancels
    resp = env.client.post(
        f"/api/eco/appointments/{appt['id']}/cancel", headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "cancelled"


# ---------------------------------------------------------------------------
# Directories: pharmacy, medicines, labs, ambulance
# ---------------------------------------------------------------------------


def test_pharmacies_list_and_24h_filter(env):
    resp = env.client.get("/api/eco/pharmacies")
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 4, resp.json()
    resp = env.client.get("/api/eco/pharmacies", params={"is_24h": True})
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Sehat Pharmacy"
    resp = env.client.get("/api/eco/pharmacies", params={"q": "City Care"})
    assert len(resp.json()) == 1


def test_medicines_have_no_dosage(env):
    resp = env.client.get("/api/eco/medicines")
    assert resp.status_code == 200, resp.text
    meds = resp.json()
    assert len(meds) == 8, meds
    # No dosage anywhere: no "<number> mg/ml/tablet" pattern in the text.
    dosage = re.compile(r"\d+\s*(mg|ml|tablet|capsule|g)\b", re.IGNORECASE)
    for m in meds:
        assert not dosage.search(m["use_text"]), m
        assert not dosage.search(m.get("important_notes") or ""), m
    resp = env.client.get("/api/eco/medicines", params={"q": "paracetamol"})
    assert len(resp.json()) == 1
    resp = env.client.get("/api/eco/medicines", params={"category": "diabetes"})
    assert len(resp.json()) == 2, resp.json()


def test_labs_list_and_test_filter(env):
    resp = env.client.get("/api/eco/labs")
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 3, resp.json()
    resp = env.client.get("/api/eco/labs", params={"test": "CBC"})
    assert len(resp.json()) == 3
    resp = env.client.get("/api/eco/labs", params={"test": "Thyroid"})
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Peshawar Diagnostic Lab"
    resp = env.client.get("/api/eco/labs", params={"home_sampling": True})
    assert len(resp.json()) == 2


def test_ambulance_directory(env):
    resp = env.client.get("/api/eco/ambulance")
    assert resp.status_code == 200, resp.text
    providers = resp.json()
    assert len(providers) == 3, providers
    # Every entry has a phone to CALL — and no availability claim anywhere
    # (no "available now" / vehicle status field on any provider).
    assert all(p["phone"] for p in providers)
    assert all("availability" not in p and "is_available" not in p for p in providers)
    resp = env.client.get(
        "/api/eco/ambulance", params={"provider_type": "wheelchair_transport"}
    )
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Sehat Transport Service"
    # 1122 is listed as the emergency number
    assert any(p["phone"] == "1122" for p in providers)


# ---------------------------------------------------------------------------
# Vitals + reminders
# ---------------------------------------------------------------------------


def test_vitals_crud_and_privacy(env):
    headers, user = login(env.client, PATIENT)
    # BP without diastolic -> 400
    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "bp", "systolic": 120},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text
    # Sugar without value -> 400
    resp = env.client.post(
        "/api/eco/vitals", json={"kind": "sugar"}, headers=headers
    )
    assert resp.status_code == 400, resp.text

    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "bp", "systolic": 120, "diastolic": 80},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    bp_id = resp.json()["id"]
    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "sugar", "value": 110, "unit": "mg/dL"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    resp = env.client.get("/api/eco/vitals", headers=headers)
    assert len(resp.json()) == 2
    resp = env.client.get("/api/eco/vitals", params={"kind": "bp"}, headers=headers)
    assert len(resp.json()) == 1

    # Another user cannot see or delete my readings
    headers2, _ = login(env.client, DONOR1)
    resp = env.client.get("/api/eco/vitals", headers=headers2)
    assert resp.json() == []
    resp = env.client.delete(f"/api/eco/vitals/{bp_id}", headers=headers2)
    assert resp.status_code == 403, resp.text

    resp = env.client.delete(f"/api/eco/vitals/{bp_id}", headers=headers)
    assert resp.status_code == 204, resp.text
    resp = env.client.get("/api/eco/vitals", headers=headers)
    assert len(resp.json()) == 1


def test_vitals_family_member_scoping(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/eco/family",
        json={"name": "Ammi", "relation": "mother", "birth_year": 1975,
              "consent_given": True},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    member_id = resp.json()["id"]

    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "weight", "value": 62, "unit": "kg", "member_id": member_id},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    # My own list does not mix in the member's reading
    resp = env.client.get("/api/eco/vitals", headers=headers)
    assert resp.json() == []
    resp = env.client.get(
        "/api/eco/vitals", params={"member_id": member_id}, headers=headers
    )
    assert len(resp.json()) == 1
    assert resp.json()[0]["member_name"] == "Ammi"

    # Another user's member id -> 403
    headers2, _ = login(env.client, DONOR1)
    resp = env.client.post(
        "/api/eco/vitals",
        json={"kind": "weight", "value": 70, "unit": "kg", "member_id": member_id},
        headers=headers2,
    )
    assert resp.status_code == 403, resp.text


def test_reminders_crud(env):
    headers, _ = login(env.client, PATIENT)
    when = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    resp = env.client.post(
        "/api/eco/reminders",
        json={"kind": "medication", "title": "Blood pressure tablet",
              "remind_at": when, "repeat": "daily"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    rid = resp.json()["id"]
    resp = env.client.post(
        "/api/eco/reminders",
        json={"kind": "vaccination", "title": "Child polio drops",
              "remind_at": when, "repeat": "once"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    resp = env.client.get("/api/eco/reminders", headers=headers)
    assert len(resp.json()) == 2
    resp = env.client.get(
        "/api/eco/reminders", params={"upcoming": True}, headers=headers
    )
    assert len(resp.json()) == 2

    resp = env.client.post(f"/api/eco/reminders/{rid}/done", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_done"] is True
    resp = env.client.get(
        "/api/eco/reminders", params={"upcoming": True}, headers=headers
    )
    assert len(resp.json()) == 1

    resp = env.client.delete(f"/api/eco/reminders/{rid}", headers=headers)
    assert resp.status_code == 204, resp.text


# ---------------------------------------------------------------------------
# Family profiles (consent-gated)
# ---------------------------------------------------------------------------


def test_family_consent_required(env):
    headers, _ = login(env.client, PATIENT)
    # No consent -> 400, nothing stored
    resp = env.client.post(
        "/api/eco/family",
        json={"name": "Abbu", "relation": "father"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text
    resp = env.client.get("/api/eco/family", headers=headers)
    assert resp.json() == []

    resp = env.client.post(
        "/api/eco/family",
        json={"name": "Abbu", "relation": "father", "birth_year": 1970,
              "blood_group": "O+", "consent_given": True},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["consent_given"] is True
    assert resp.json()["consent_at"] is not None
    member_id = resp.json()["id"]

    # Update + delete by owner
    resp = env.client.put(
        f"/api/eco/family/{member_id}",
        json={"name": "Abbu Jan", "relation": "father", "birth_year": 1970,
              "consent_given": True},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Abbu Jan"

    headers2, _ = login(env.client, DONOR1)
    resp = env.client.delete(f"/api/eco/family/{member_id}", headers=headers2)
    assert resp.status_code == 403, resp.text
    resp = env.client.delete(f"/api/eco/family/{member_id}", headers=headers)
    assert resp.status_code == 204, resp.text


# ---------------------------------------------------------------------------
# Education library
# ---------------------------------------------------------------------------


def test_education_library(env):
    resp = env.client.get("/api/eco/education")
    assert resp.status_code == 200, resp.text
    articles = resp.json()
    assert len(articles) == 8, articles
    # List view omits the long body
    assert all(a["body"] is None for a in articles)
    # Nothing is falsely marked clinician-reviewed
    assert all(a["reviewed"] is False for a in articles)

    resp = env.client.get("/api/eco/education", params={"category": "diabetes"})
    assert len(resp.json()) == 1
    article_id = resp.json()[0]["id"]
    resp = env.client.get(f"/api/eco/education/{article_id}")
    assert resp.status_code == 200
    assert resp.json()["body"], "detail must include the body"
    assert "تشخیص" in resp.json()["body"]  # disclaimer: not a diagnosis

    resp = env.client.get("/api/eco/education", params={"q": "بلڈ پریشر"})
    assert len(resp.json()) == 1

    # Admin-only create
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/eco/education",
        json={"title": "Test", "category": "heart", "body": "Test body"},
        headers=headers,
    )
    assert resp.status_code == 403, resp.text
    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post(
        "/api/eco/education",
        json={"title": "Test article", "category": "heart",
              "summary": "s", "body": "Test body", "language": "en"},
        headers=admin_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["reviewed"] is False


# ---------------------------------------------------------------------------
# Help requests + caregivers
# ---------------------------------------------------------------------------


def test_help_requests(env):
    headers, _ = login(env.client, PATIENT)
    # Phone number in the text -> 400 (contact goes through the app)
    resp = env.client.post(
        "/api/eco/help-requests",
        json={"title": "Need a ride", "kind": "transport",
              "details": "Call me on 0300-1234567 please"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text

    resp = env.client.post(
        "/api/eco/help-requests",
        json={"title": "Need a ride to hospital", "kind": "transport",
              "city": "Peshawar", "details": "Follow-up visit next week."},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    help_id = resp.json()["id"]
    assert resp.json()["status"] == "open"

    # Public list carries no phone numbers
    resp = env.client.get("/api/eco/help-requests")
    assert resp.status_code == 200
    assert any(h["id"] == help_id for h in resp.json())
    assert not any("0300" in (h.get("details") or "") for h in resp.json())

    # Another user cannot fulfil it
    headers2, _ = login(env.client, DONOR1)
    resp = env.client.post(
        f"/api/eco/help-requests/{help_id}/fulfill", headers=headers2
    )
    assert resp.status_code == 403, resp.text
    resp = env.client.post(
        f"/api/eco/help-requests/{help_id}/fulfill", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "fulfilled"
    # Fulfilling again -> 400
    resp = env.client.post(
        f"/api/eco/help-requests/{help_id}/fulfill", headers=headers
    )
    assert resp.status_code == 400, resp.text


def test_caregivers(env):
    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/eco/caregivers",
        json={"name": "Bilal Ahmed", "city": "Peshawar",
              "skills": ["Elderly care"], "availability": "Weekends"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["is_verified"] is False
    cid = resp.json()["id"]

    # One listing per user -> 409
    resp = env.client.post(
        "/api/eco/caregivers",
        json={"name": "Bilal Ahmed", "city": "Peshawar", "skills": []},
        headers=headers,
    )
    assert resp.status_code == 409, resp.text

    resp = env.client.get("/api/eco/caregivers")
    assert len(resp.json()) == 3  # 2 seeded + 1 new
    resp = env.client.get("/api/eco/caregivers", params={"skill": "Wheelchair"})
    assert len(resp.json()) == 1
    # No phone numbers in any public listing
    assert not any("phone" in c for c in resp.json())

    headers2, _ = login(env.client, DONOR1)
    resp = env.client.delete(f"/api/eco/caregivers/{cid}", headers=headers2)
    assert resp.status_code == 403, resp.text
    resp = env.client.delete(f"/api/eco/caregivers/{cid}", headers=headers)
    assert resp.status_code == 204, resp.text


# ---------------------------------------------------------------------------
# Marketplace safeguards
# ---------------------------------------------------------------------------


def test_marketplace_safeguards(env):
    headers, _ = login(env.client, PATIENT)
    # Medicine listings are blocked
    resp = env.client.post(
        "/api/marketplace/items",
        json={"title": "Paracetamol tablets", "category": "medicine",
              "city": "Peshawar"},
        headers=headers,
    )
    assert resp.status_code == 400, resp.text

    resp = env.client.post(
        "/api/marketplace/items",
        json={"title": "Spare crutches", "category": "equipment",
              "city": "Peshawar"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["status"] == "available"
    assert item["expires_at"] is not None
    # ~30 days out (stored datetimes are naive UTC wall-clock).
    exp = datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
    if exp.tzinfo is not None:
        exp = exp.replace(tzinfo=None)
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    assert timedelta(days=29) < exp - now_naive < timedelta(days=31)
    item_id = item["id"]

    # Backdate the expiry in the DB, then list -> lazy sweep expires it
    with env.db() as db:
        db.execute(
            text("UPDATE marketplace_items SET expires_at = :exp WHERE id = :id"),
            {"exp": datetime.now(timezone.utc) - timedelta(days=1), "id": item_id},
        )
        db.commit()
    resp = env.client.get("/api/marketplace/items")
    expired = next(i for i in resp.json() if i["id"] == item_id)
    assert expired["status"] == "expired", expired

    # Mark as given (donor hands it over directly)
    resp = env.client.post(
        "/api/marketplace/items",
        json={"title": "Walking frame", "category": "equipment",
              "city": "Peshawar"},
        headers=headers,
    )
    item2_id = resp.json()["id"]
    resp = env.client.post(
        f"/api/marketplace/items/{item2_id}/mark-given", headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "donated"

    # Report a listing -> admin action hides it
    headers2, _ = login(env.client, DONOR1)
    resp = env.client.post(
        "/api/trust/reports",
        json={"target_type": "marketplace_item", "target_id": item2_id,
              "reason": "Wrong item"},
        headers=headers2,
    )
    assert resp.status_code == 201, resp.text
    report_id = resp.json()["id"]
    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post(
        f"/api/admin/trust-reports/{report_id}/resolve",
        json={"action": "action"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["effect"] == "marketplace listing removed"
    resp = env.client.get(f"/api/marketplace/items/{item2_id}")
    assert resp.json()["status"] == "removed"


# ---------------------------------------------------------------------------
# Verified-volunteer badge
# ---------------------------------------------------------------------------


def test_volunteer_verification_badge(env):
    headers, user = login(env.client, PATIENT)
    resp = env.client.post(
        "/api/trust/verification-requests",
        json={"kind": "volunteer", "note": "I volunteer at blood drives"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["kind"] == "volunteer"
    req_id = resp.json()["id"]

    # Duplicate pending -> 409
    resp = env.client.post(
        "/api/trust/verification-requests",
        json={"kind": "volunteer"},
        headers=headers,
    )
    assert resp.status_code == 409, resp.text

    # Admin approves -> user verified
    admin_headers, _ = login(env.client, ADMIN)
    resp = env.client.post(
        f"/api/admin/verification-requests/{req_id}/decision",
        json={"decision": "approve"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    with env.db() as db:
        u = db.query(User).filter(User.id == user["id"]).first()
        assert u.is_verified is True

    # Their community post now carries the badge
    resp = env.client.post(
        "/api/community/posts",
        json={"category": "volunteer_activities", "title": "Helping at the drive",
              "body": "I will be at the blood drive on Saturday."},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["author_is_verified"] is True
    post_id = resp.json()["id"]
    resp = env.client.get(f"/api/community/posts/{post_id}")
    assert resp.json()["author_is_verified"] is True


# ---------------------------------------------------------------------------
# Campaign tools: blood drives, RSVP, organiser dashboard
# ---------------------------------------------------------------------------


def test_campaign_tools(env):
    # Blood-drive calendar filter
    resp = env.client.get("/api/community/campaigns", params={"category": "blood_drive"})
    assert resp.status_code == 200, resp.text
    drives = resp.json()
    assert len(drives) == 1, drives
    assert drives[0]["title"] == "Blood Donation Drive — Hayatabad"
    drive_id = drives[0]["id"]

    headers, _ = login(env.client, PATIENT)
    resp = env.client.post(f"/api/community/campaigns/{drive_id}/register", headers=headers)
    assert resp.status_code == 201, resp.text

    # Cancel my RSVP, then re-register
    resp = env.client.post(f"/api/community/campaigns/{drive_id}/unregister", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["registered"] is False
    resp = env.client.post(f"/api/community/campaigns/{drive_id}/register", headers=headers)
    assert resp.status_code == 201, resp.text

    # Organiser dashboard: org owns the drive
    org_headers, _ = login(env.client, ORG)
    resp = env.client.get(
        f"/api/community/campaigns/{drive_id}/registrations", headers=org_headers
    )
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 1
    assert resp.json()[0]["user_name"] == "Bilal Ahmed"
    reg_id = resp.json()[0]["id"]

    # A non-organiser cannot see the list
    resp = env.client.get(
        f"/api/community/campaigns/{drive_id}/registrations", headers=headers
    )
    assert resp.status_code == 403, resp.text

    # Organiser confirms the registration, then closes the campaign
    resp = env.client.post(
        f"/api/community/campaigns/{drive_id}/registrations/{reg_id}/confirm",
        headers=org_headers,
    )
    assert resp.status_code == 200, resp.text

    # my-registration drives the RSVP button label.
    resp = env.client.get(
        f"/api/community/campaigns/{drive_id}/my-registration", headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["registered"] is True
    assert resp.json()["status"] == "confirmed"
    # a user who never registered is not registered
    donor_headers, _ = login(env.client, DONOR1)
    resp = env.client.get(
        f"/api/community/campaigns/{drive_id}/my-registration", headers=donor_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["registered"] is False
    assert resp.json()["status"] is None
    resp = env.client.post(
        f"/api/community/campaigns/{drive_id}/close", headers=org_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "closed"
    # Registering on a closed campaign -> 400
    resp = env.client.post(f"/api/community/campaigns/{drive_id}/register", headers=headers)
    assert resp.status_code == 400, resp.text


# ---------------------------------------------------------------------------
# Hospital service finder + wheelchair filter
# ---------------------------------------------------------------------------


def test_hospital_service_finder(env):
    resp = env.client.get("/api/hospitals", params={"service": "Dialysis"})
    assert resp.status_code == 200, resp.text
    names = {h["name"] for h in resp.json()}
    assert names == {"Lady Reading Hospital", "Khyber Teaching Hospital"}, names

    resp = env.client.get("/api/hospitals", params={"service": "Maternity"})
    assert len(resp.json()) == 2

    resp = env.client.get("/api/hospitals", params={"service": "dialysis"})
    assert len(resp.json()) == 2  # case-insensitive

    resp = env.client.get("/api/hospitals", params={"wheelchair_accessible": True})
    assert resp.status_code == 200
    names = {h["name"] for h in resp.json()}
    assert names == {"Lady Reading Hospital", "Khyber Teaching Hospital"}, names
    assert all(h["wheelchair_accessible"] is True for h in resp.json())

    resp = env.client.get("/api/hospitals", params={"service": "No Such Service"})
    assert resp.json() == []


# ---------------------------------------------------------------------------
# Migration v1_phase2 on a pre-Phase 2 database
# ---------------------------------------------------------------------------


def test_migration_v1_phase2_on_old_db(env):
    # First run creates schema_migrations + applies both versions (the
    # column adds are no-ops here — create_all already made them).
    assert "v1_phase2" in run_migrations(env.engine)
    # Simulate a pre-Phase 2 DB: drop the two new columns and the
    # migration record, then re-run migrations.
    with env.engine.begin() as conn:
        conn.execute(text("ALTER TABLE hospitals DROP COLUMN wheelchair_accessible"))
        conn.execute(text("ALTER TABLE marketplace_items DROP COLUMN expires_at"))
        conn.execute(text("DELETE FROM schema_migrations WHERE version = 'v1_phase2'"))
    applied = run_migrations(env.engine)
    assert "v1_phase2" in applied, applied
    # Idempotent: second run applies nothing
    assert run_migrations(env.engine) == []

    with env.engine.begin() as conn:
        cols = {c["name"] for c in conn.dialect.get_columns(conn, "hospitals")}
        assert "wheelchair_accessible" in cols
        cols = {c["name"] for c in conn.dialect.get_columns(conn, "marketplace_items")}
        assert "expires_at" in cols
        # Backfill: seeded items got an expiry ~30 days after creation
        rows = conn.execute(
            text("SELECT expires_at FROM marketplace_items")
        ).fetchall()
        assert rows and all(r[0] is not None for r in rows)


def test_seed_phase2_backfills_pre_phase2_db(env):
    """A database seeded BEFORE Phase 2 (users + hospitals exist, Phase 2
    tables empty, hospital services stale without Maternity/ICU) must get
    the full ecosystem on the next seed run — and a second run must be a
    no-op. This is the bug the local dev DB hit (empty directories live).
    """
    from app.models import (
        AmbulanceProvider,
        Caregiver,
        Doctor,
        EducationArticle,
        HelpRequest,
        Hospital,
        Lab,
        MedicineInfo,
        Pharmacy,
        VolunteerCampaign,
    )
    from app.seed import seed_phase2_demo_data

    db = env.db()
    try:
        # Simulate the pre-Phase 2 state: wipe the Phase 2 tables, strip
        # Maternity/ICU from the hospital service lists, clear the flags.
        for model in (Doctor, Pharmacy, MedicineInfo, Lab, AmbulanceProvider,
                      EducationArticle, Caregiver, HelpRequest):
            db.query(model).delete()
        db.query(VolunteerCampaign).filter(
            VolunteerCampaign.category == "blood_drive").delete()
        for h in db.query(Hospital).all():
            h.services = [s for s in (h.services or []) if s not in ("Maternity", "ICU")]
            h.wheelchair_accessible = False
        db.commit()
        assert db.query(Doctor).count() == 0
        assert db.query(VolunteerCampaign).filter(
            VolunteerCampaign.category == "blood_drive").count() == 0

        seed_phase2_demo_data(db)

        assert db.query(Doctor).count() == 6
        assert db.query(Pharmacy).count() == 4
        assert db.query(MedicineInfo).count() == 8
        assert db.query(Lab).count() == 3
        assert db.query(AmbulanceProvider).count() == 3
        assert db.query(EducationArticle).count() == 8
        assert db.query(Caregiver).count() == 2
        assert db.query(HelpRequest).count() == 2
        assert db.query(VolunteerCampaign).filter(
            VolunteerCampaign.category == "blood_drive").count() == 1
        lrh = db.query(Hospital).filter(
            Hospital.slug == "lady-reading-hospital").first()
        kth = db.query(Hospital).filter(
            Hospital.slug == "khyber-teaching-hospital").first()
        assert lrh.wheelchair_accessible is True
        assert kth.wheelchair_accessible is True
        assert "Maternity" in (lrh.services or [])
        assert "Maternity" in (kth.services or [])

        # The API sees it too: service finder + wheelchair filter.
        resp = env.client.get("/api/hospitals", params={"service": "Maternity"})
        assert resp.status_code == 200, resp.text
        assert len(resp.json()) == 2, resp.json()
        resp = env.client.get("/api/eco/doctors")
        assert resp.status_code == 200, resp.text
        assert len(resp.json()) == 6

        # Idempotent: a second run adds nothing.
        seed_phase2_demo_data(db)
        assert db.query(Doctor).count() == 6
        assert db.query(VolunteerCampaign).filter(
            VolunteerCampaign.category == "blood_drive").count() == 1
    finally:
        db.close()
