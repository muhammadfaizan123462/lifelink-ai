"""LifeLink AI — fix round 2 count-consistency tests.

Proves the three backend count bugs stay fixed:
(a) community feed vs detail vs trending return identical likes/comments/
    shares counts, computed from the actual reaction/comment rows;
(b) the marketplace listing shows all 5 seeded items (including with the
    status=available filter the public page uses) and matches admin stats;
(c) every seeded hospital has >= 1 staff row via the staff endpoint.

Same fixture pattern as test_journeys.py: every test gets a FRESH temporary
SQLite file DB; the real ``backend/lifelink.db`` is NEVER touched.
"""
import os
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
from app.models import CommunityPost, Hospital, MarketplaceItem  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402

DEMO_PASSWORD = "Demo1234!"

ADMIN = "admin@lifelink.demo"
DONOR1 = "donor1@lifelink.demo"
DONOR2 = "donor2@lifelink.demo"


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
    db_path = f"/tmp/lifelink_counts_test_{uuid.uuid4().hex}.db"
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


def login(client, email, password=DEMO_PASSWORD):
    """Log in; return (headers, user-dict). Asserts the login itself works."""
    resp = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"login failed for {email}: {resp.text}"
    body = resp.json()
    assert body["access_token"], "login returned no access token"
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _find_post(posts, post_id):
    post = next((p for p in posts if p["id"] == post_id), None)
    assert post is not None, f"post {post_id} missing from list: {posts}"
    return post


# ---------------------------------------------------------------------------
# (a) Community counts: one source of truth (reaction/comment rows)
# ---------------------------------------------------------------------------


def test_community_counts_list_detail_trending_agree(env):
    client = env.client
    author_headers, _ = login(client, DONOR1)
    liker_headers, _ = login(client, DONOR2)

    # Fresh post with neutral wording (no medical-claim keywords, so it is
    # published, not under_review).
    resp = client.post(
        "/api/community/posts",
        json={
            "title": "My first blood donation camp (test)",
            "body": "Sharing my experience donating blood at the camp last weekend.",
            "category": "healthcare_awareness",
        },
        headers=author_headers,
    )
    assert resp.status_code == 201, resp.text
    post_id = resp.json()["id"]
    assert resp.json()["likes_count"] == 0
    assert resp.json()["comments_count"] == 0

    # One like + one comment from another user.
    resp = client.post(f"/api/community/posts/{post_id}/like", headers=liker_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["likes_count"] == 1
    resp = client.post(
        f"/api/community/posts/{post_id}/comment",
        json={"body": "Thank you for sharing this!"},
        headers=liker_headers,
    )
    assert resp.status_code == 201, resp.text

    # List, detail and trending must all report the same counts.
    listed = _find_post(client.get("/api/community/posts").json(), post_id)
    detail = client.get(f"/api/community/posts/{post_id}").json()
    trending = _find_post(client.get("/api/community/trending").json(), post_id)
    for view in (listed, detail, trending):
        assert view["likes_count"] == 1, view
        assert view["comments_count"] == 1, view
        assert view["shares_count"] == 0, view

    # The detail response must actually carry the comment rows — previously
    # it returned no `comments` array, so the detail page always showed
    # "No comments yet" even when comments_count was 1.
    assert detail["comments"] is not None, "detail must include comments"
    assert len(detail["comments"]) == 1
    assert detail["comments"][0]["body"] == "Thank you for sharing this!"

    # Repeat like / share must not double-count (and a repeat share must not
    # 500 on the (post, user, type) unique constraint).
    resp = client.post(f"/api/community/posts/{post_id}/like", headers=liker_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["likes_count"] == 1
    for _ in range(2):
        resp = client.post(
            f"/api/community/posts/{post_id}/share", headers=liker_headers
        )
        assert resp.status_code == 200, resp.text
    assert resp.json()["shares_count"] == 1
    detail = client.get(f"/api/community/posts/{post_id}").json()
    assert detail["likes_count"] == 1
    assert detail["shares_count"] == 1

    # A stale stored counter must NOT leak into the API: corrupt
    # likes_count directly in the DB and the counts must still come from
    # the reaction rows.
    session = env.db()
    try:
        post = session.query(CommunityPost).filter(CommunityPost.id == post_id).one()
        post.likes_count = 99
        post.shares_count = 42
        session.commit()
    finally:
        session.close()
    detail = client.get(f"/api/community/posts/{post_id}").json()
    assert detail["likes_count"] == 1, detail
    assert detail["shares_count"] == 1, detail
    listed = _find_post(client.get("/api/community/posts").json(), post_id)
    assert listed["likes_count"] == 1, listed
    assert listed["shares_count"] == 1, listed


def test_community_seeded_post_counts_agree(env):
    """Seeded post 3 has 1 comment row and 0 reactions: feed and detail
    must agree on 0 likes / 1 comment (previously the detail page could
    show the comment count but render 'No comments yet')."""
    client = env.client
    posts = client.get("/api/community/posts").json()
    post3 = next(
        (p for p in posts if p["title"].startswith("Why I donate blood")), None
    )
    assert post3 is not None, posts
    detail = client.get(f"/api/community/posts/{post3['id']}").json()
    assert post3["likes_count"] == detail["likes_count"] == 0
    assert post3["comments_count"] == detail["comments_count"] == 1
    assert len(detail["comments"]) == 1
    assert "Thank you for sharing your story" in detail["comments"][0]["body"]


# ---------------------------------------------------------------------------
# (b) Marketplace listing is complete and matches the admin count
# ---------------------------------------------------------------------------


def test_marketplace_listing_complete(env):
    client = env.client
    session = env.db()
    try:
        assert session.query(MarketplaceItem).count() == 5
    finally:
        session.close()

    # Unfiltered listing: all 5 seeded items.
    resp = client.get("/api/marketplace/items")
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 5, resp.json()

    # The public listing page filters status=available: all 5 must still
    # show (previously the donated wheelchair was hidden -> 4).
    resp = client.get("/api/marketplace/items", params={"status": "available"})
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 5, resp.json()
    titles = {item["title"] for item in resp.json()}
    assert any("Wheelchair" in t for t in titles), titles

    # Admin stats must count the same 5 items as the listing shows.
    admin_headers, _ = login(client, ADMIN)
    resp = client.get("/api/admin/stats", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["marketplace_items"] == 5, resp.json()


# ---------------------------------------------------------------------------
# (c) Every seeded hospital has >= 1 staff row
# ---------------------------------------------------------------------------


def test_every_hospital_has_staff(env):
    client = env.client
    admin_headers, _ = login(client, ADMIN)

    hospitals = client.get("/api/hospitals").json()
    assert len(hospitals) == 3, hospitals
    session = env.db()
    try:
        assert session.query(Hospital).count() == 3
    finally:
        session.close()

    for hospital in hospitals:
        resp = client.get(
            f"/api/hospitals/{hospital['id']}/staff", headers=admin_headers
        )
        assert resp.status_code == 200, resp.text
        staff = resp.json()
        assert len(staff) >= 1, (
            f"{hospital['name']} has no staff rows: {staff}"
        )
        assert all(row["is_authorized"] for row in staff), staff
