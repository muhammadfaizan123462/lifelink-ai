"""LifeLink AI — organ info + community restructure tests.

API-level tests using pytest + fastapi.testclient.TestClient, same fixture
pattern as test_journeys.py: every test gets a FRESH temporary SQLite file
DB (function-scoped fixture); the real ``backend/lifelink.db`` is NEVER
touched, and the TestClient is created WITHOUT a context manager so the
app lifespan (which seeds the real DB) never runs.
"""
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Make `app.*` importable regardless of how pytest is invoked.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Community, CommunityGroup, CommunityPost  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

DEMO_PASSWORD = "Demo1234!"

ADMIN = "admin@lifelink.demo"
MOD = "mod@lifelink.demo"
DONOR1 = "donor1@lifelink.demo"
DONOR2 = "donor2@lifelink.demo"
DONOR3 = "donor3@lifelink.demo"
PATIENT = "patient@lifelink.demo"
ORG = "org@lifelink.demo"


# ---------------------------------------------------------------------------
# Fixture: fresh temp DB + TestClient per test (copied from test_journeys.py)
# ---------------------------------------------------------------------------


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
    resp = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    assert body["access_token"], "login returned no access token"
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _communities(client):
    resp = client.get("/api/community/communities")
    assert resp.status_code == 200, resp.text
    return {c["slug"]: c for c in resp.json()}


# ---------------------------------------------------------------------------
# Communities: admin-only creation
# ---------------------------------------------------------------------------


def test_admin_creates_community_donor_and_moderator_forbidden(env):
    client = env.client
    admin_headers, _ = login(client, ADMIN)
    donor_headers, _ = login(client, DONOR1)
    mod_headers, _ = login(client, MOD)

    resp = client.post(
        "/api/community/communities",
        json={
            "name": "Test Community Abbottabad",
            "kind": "both",
            "city": "Abbottabad",
            "description": "Test community (DEMO).",
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201, resp.text
    created = resp.json()
    assert created["slug"] == "test-community-abbottabad"
    assert created["kind"] == "both"
    assert created["city"] == "Abbottabad"
    assert created["member_count"] == 0
    assert created["group_count"] == 0

    # Duplicate slug -> 409.
    resp = client.post(
        "/api/community/communities",
        json={"name": "Test Community Abbottabad", "kind": "both"},
        headers=admin_headers,
    )
    assert resp.status_code == 409, resp.text

    # Non-admin roles are forbidden.
    resp = client.post(
        "/api/community/communities",
        json={"name": "Donor Community", "kind": "blood"},
        headers=donor_headers,
    )
    assert resp.status_code == 403, resp.text
    resp = client.post(
        "/api/community/communities",
        json={"name": "Moderator Community", "kind": "blood"},
        headers=mod_headers,
    )
    assert resp.status_code == 403, resp.text


def test_seed_creates_ten_communities(env):
    communities = _communities(env.client)
    assert len(communities) == 10, list(communities)
    assert communities["blood-donation"]["kind"] == "blood"
    assert communities["organ-donation"]["kind"] == "organ"
    for city in (
        "peshawar", "karachi", "lahore", "islamabad",
        "rawalpindi", "quetta", "multan", "faisalabad",
    ):
        assert communities[city]["kind"] == "both", city
        assert communities[city]["city"], city


# ---------------------------------------------------------------------------
# Groups: any signed-in user may create; creator auto-joins; join/leave
# ---------------------------------------------------------------------------


def test_group_create_join_leave_idempotent(env):
    client = env.client
    donor1_headers, donor1 = login(client, DONOR1)
    donor2_headers, _ = login(client, DONOR2)
    communities = _communities(client)
    blood_id = communities["blood-donation"]["id"]

    # Any signed-in user may create a group.
    resp = client.post(
        "/api/community/groups",
        json={
            "community_id": blood_id,
            "name": "A+ donors test group (DEMO)",
            "description": "Test group.",
        },
        headers=donor1_headers,
    )
    assert resp.status_code == 201, resp.text
    group = resp.json()
    group_id = group["id"]
    assert group["community_id"] == blood_id
    # Creator is a member.
    assert group["is_member"] is True
    assert group["member_count"] == 1

    # Another user joins; duplicate join is idempotent.
    resp = client.post(
        f"/api/community/groups/{group_id}/join", headers=donor2_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["joined"] is True
    resp = client.post(
        f"/api/community/groups/{group_id}/join", headers=donor2_headers
    )
    assert resp.status_code == 200, resp.text
    detail = client.get(
        f"/api/community/groups/{group_id}", headers=donor2_headers
    ).json()
    assert detail["member_count"] == 2
    assert detail["is_member"] is True

    # Leave works and is idempotent too.
    resp = client.post(
        f"/api/community/groups/{group_id}/leave", headers=donor2_headers
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        f"/api/community/groups/{group_id}/leave", headers=donor2_headers
    )
    assert resp.status_code == 200, resp.text
    detail = client.get(
        f"/api/community/groups/{group_id}", headers=donor2_headers
    ).json()
    assert detail["member_count"] == 1
    assert detail["is_member"] is False

    # Seeded groups exist with their creators as members.
    groups = client.get("/api/community/groups").json()
    names = {g["name"] for g in groups}
    assert "O+ donors Peshawar" in names
    assert "Kidney transplant support" in names
    assert "Blood donors Karachi" in names
    assert "Organ donor families" in names


def test_community_join_leave_idempotent(env):
    client = env.client
    donor1_headers, _ = login(client, DONOR1)
    communities = _communities(client)
    organ_id = communities["organ-donation"]["id"]
    baseline = communities["organ-donation"]["member_count"]

    resp = client.post(
        f"/api/community/communities/{organ_id}/join", headers=donor1_headers
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        f"/api/community/communities/{organ_id}/join", headers=donor1_headers
    )
    assert resp.status_code == 200, resp.text
    detail = client.get(
        f"/api/community/communities/{organ_id}", headers=donor1_headers
    ).json()
    assert detail["is_member"] is True
    # Seeded members (patient + org) are already in this community, so the
    # count is a baseline + 1, not 1. Duplicate join must not add a second row.
    assert detail["member_count"] == baseline + 1, detail
    assert any(g["name"] == "Kidney transplant support" for g in detail["groups"])

    resp = client.post(
        f"/api/community/communities/{organ_id}/leave", headers=donor1_headers
    )
    assert resp.status_code == 200, resp.text
    detail = client.get(
        f"/api/community/communities/{organ_id}", headers=donor1_headers
    ).json()
    assert detail["is_member"] is False
    assert detail["member_count"] == baseline, detail


# ---------------------------------------------------------------------------
# Feed separation + default community mapping
# ---------------------------------------------------------------------------


def test_blood_and_organ_feeds_are_separated(env):
    client = env.client
    patient_headers, _ = login(client, PATIENT)

    # New posts without a community_id land in their kind's community.
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "Blood post for the blood feed (DEMO)",
            "body": "An O+ donor is available in Peshawar this week. (DEMO)",
            "category": "blood_donation",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    blood_post = resp.json()
    assert blood_post["community_name"] == "Blood Donation"
    assert blood_post["community_kind"] == "blood"

    resp = client.post(
        "/api/community/posts",
        json={
            "title": "Organ post for the organ feed (DEMO)",
            "body": "Sharing what I learned about deceased donor pledging. (DEMO)",
            "category": "organ_donation_education",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    organ_post = resp.json()
    assert organ_post["community_name"] == "Organ Donation"
    assert organ_post["community_kind"] == "organ"

    # Blood feed: only blood-kind or "both" communities — never organ-kind.
    blood_feed = client.get(
        "/api/community/posts", params={"kind": "blood"}
    ).json()
    assert any(p["id"] == blood_post["id"] for p in blood_feed)
    assert not any(p["id"] == organ_post["id"] for p in blood_feed)
    assert all(p["community_kind"] in ("blood", "both") for p in blood_feed)

    # Organ feed: only organ-kind or "both" — never blood-kind.
    organ_feed = client.get(
        "/api/community/posts", params={"kind": "organ"}
    ).json()
    assert any(p["id"] == organ_post["id"] for p in organ_feed)
    assert not any(p["id"] == blood_post["id"] for p in organ_feed)
    assert all(p["community_kind"] in ("organ", "both") for p in organ_feed)

    # Seeded posts are separated the same way: the seeded organ sample post
    # is in the Organ Donation community, the seeded blood post in Blood.
    assert any(
        p["title"].startswith("Deceased organ pledging") for p in organ_feed
    )
    assert not any(
        p["title"].startswith("Deceased organ pledging") for p in blood_feed
    )
    assert any(
        p["title"].startswith("Urgent: O+ blood needed") for p in blood_feed
    )
    assert not any(
        p["title"].startswith("Urgent: O+ blood needed") for p in organ_feed
    )


def test_post_without_community_id_gets_default_by_category(env):
    client = env.client
    patient_headers, _ = login(client, PATIENT)

    # General categories default to the Peshawar Community (general posts
    # are Peshawar-local) — this is what keeps Journey D working.
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "General post with no community (DEMO)",
            "body": "A general community update for Peshawar. (DEMO)",
            "category": "general_donations",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    post = resp.json()
    assert post["status"] == "published"
    assert post["community_id"] is not None
    assert post["community_name"] == "Peshawar Community"
    assert post["community_kind"] == "both"

    # The DB row carries the same community (not just the response).
    db = env.db()
    try:
        row = (
            db.query(CommunityPost)
            .filter(CommunityPost.id == post["id"])
            .one()
        )
        assert row.community_id == post["community_id"]
        community = (
            db.query(Community)
            .filter(Community.id == row.community_id)
            .one()
        )
        assert community.slug == "peshawar"
    finally:
        db.close()


def test_post_with_group_id_belongs_to_group_community(env):
    client = env.client
    patient_headers, _ = login(client, PATIENT)
    communities = _communities(client)
    organ_id = communities["organ-donation"]["id"]
    blood_id = communities["blood-donation"]["id"]

    # Create a group in the Organ Donation community.
    resp = client.post(
        "/api/community/groups",
        json={
            "community_id": organ_id,
            "name": "Organ support test group (DEMO)",
            "description": "Test group.",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    group_id = resp.json()["id"]

    # A post in that group belongs to the group's community.
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "Post inside the organ group (DEMO)",
            "body": "Sharing support resources for transplant families. (DEMO)",
            "category": "patient_support",
            "group_id": group_id,
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    post = resp.json()
    assert post["group_id"] == group_id
    assert post["group_name"] == "Organ support test group (DEMO)"
    assert post["community_id"] == organ_id
    assert post["community_name"] == "Organ Donation"

    # A community_id that does not match the group's community is rejected.
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "Mismatched community post (DEMO)",
            "body": "This should be rejected. (DEMO)",
            "category": "patient_support",
            "community_id": blood_id,
            "group_id": group_id,
        },
        headers=patient_headers,
    )
    assert resp.status_code == 400, resp.text

    # group_id filter lists the group post.
    feed = client.get(
        "/api/community/posts", params={"group_id": group_id}
    ).json()
    assert any(p["id"] == post["id"] for p in feed)


# ---------------------------------------------------------------------------
# Organ: donation intent + verified info
# ---------------------------------------------------------------------------


def test_organ_register_interest_with_donation_intent(env):
    client = env.client
    patient_headers, patient = login(client, PATIENT)

    resp = client.post(
        "/api/organ/register-interest",
        json={
            "consent_status": "registered",
            "donation_intent": "sadqa",
            "institution": "SIUT Karachi (demo referral)",
            "notes": "Intent test (DEMO).",
        },
        headers=patient_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["donation_intent"] == "sadqa"
    assert resp.json()["consent_status"] == "registered"

    resp = client.get("/api/organ/my-consent", headers=patient_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["donation_intent"] == "sadqa"

    # Invalid intent -> 422.
    resp = client.post(
        "/api/organ/register-interest",
        json={"consent_status": "registered", "donation_intent": "cash"},
        headers=patient_headers,
    )
    assert resp.status_code == 422, resp.text


def test_organ_info_verified_facts_and_no_money_wording(env):
    client = env.client
    resp = client.get("/api/organ/info")
    assert resp.status_code == 200, resp.text
    info = resp.json()
    text = json.dumps(info)

    assert info["checked_on"] == "2026-12-03"
    assert "not legal or medical advice" in info["disclaimer"].lower()
    assert info["law"]["summary"]
    assert len(info["law"]["points"]) >= 5
    assert info["law"]["sources"], "law facts must carry sources"

    centres = {c["name"]: c for c in info["centres"]}
    siut = next(c for n, c in centres.items() if "SIUT" in n)
    assert "kidney" in siut["organs"] and "liver" in siut["organs"]
    assert siut["sources"], "SIUT must carry sources"
    skm = next(c for n, c in centres.items() if "Shaukat Khanum" in n)
    assert skm["organs"] == ["bone marrow"], skm["organs"]
    akuh = next(c for n, c in centres.items() if "Aga Khan" in n)
    assert "liver" not in akuh["organs"], akuh["organs"]
    assert all(c["sources"] for c in info["centres"]), "every centre needs sources"

    abroad = {a["organ"]: a for a in info["abroad"]["organs"]}
    assert abroad["heart"]["status"] == "abroad-only"
    assert "India" in abroad["heart"]["destination"]
    assert "Chennai" in abroad["heart"]["destination"]
    assert abroad["lung"]["status"] == "abroad-only"
    assert info["abroad"]["sources"], "abroad facts must carry sources"
    assert info["free_donation"]["points"]
    assert info["deceased"]["points"]
    assert info["free_donation"]["sources"]
    assert info["deceased"]["sources"]

    # No money-for-organs wording anywhere in the response: no offer of a
    # price, no payment wording, no buying/selling language, no "Rs "
    # amounts. (The law text may mention the ban on paying for organs —
    # this data phrases that without the word "payment".)
    assert "Rs " not in text
    assert re.search(r"\b(buy|sell|price|payment)\b", text, re.IGNORECASE) is None, (
        "organ info must not contain buy/sell/price/payment wording"
    )


def test_seed_backfills_posts_and_groups(env):
    client = env.client
    db = env.db()
    try:
        # Every seeded post has a community after the backfill.
        unassigned = (
            db.query(CommunityPost)
            .filter(CommunityPost.community_id.is_(None))
            .count()
        )
        assert unassigned == 0
        assert db.query(Community).count() == 10
        assert db.query(CommunityGroup).count() >= 4
        # The group sample post is inside its group and its community.
        group_post = (
            db.query(CommunityPost)
            .filter(
                CommunityPost.title.like("O+ donors Peshawar — group check-in%")
            )
            .one_or_none()
        )
        assert group_post is not None
        assert group_post.group_id is not None
        group = (
            db.query(CommunityGroup)
            .filter(CommunityGroup.id == group_post.group_id)
            .one()
        )
        assert group.name == "O+ donors Peshawar"
        assert group_post.community_id == group.community_id
    finally:
        db.close()
