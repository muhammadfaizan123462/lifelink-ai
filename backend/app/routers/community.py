"""Community module (Module 3): posts, comments, reactions, campaigns.

Medical-claim posts are auto-flagged `under_review` when the body contains
claim keywords (doctor / cure / guarantee / guaranteed / treatment / 100%).

Counts are a SINGLE SOURCE OF TRUTH: likes / comments / shares are always
computed from the actual CommunityReaction / CommunityComment rows
(`_counts()`), never from the stored likes_count / shares_count columns.
Those columns are still bumped on write as a cache, but no read path uses
them, so a stale counter can never make the feed and the detail page disagree.
The detail endpoint also returns the post's comments, which the detail page
renders (previously it got no `comments` array and always showed
"No comments yet").
"""
from datetime import datetime, timedelta, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.auth import ALGORITHM, SECRET_KEY, get_current_user, require_role
from app.database import get_db
from app.models import (
    Community,
    CommunityComment,
    CommunityFollow,
    CommunityGroup,
    CommunityMembership,
    CommunityPost,
    CommunityReaction,
    CommunityReport,
    CommunitySavedPost,
    GroupMembership,
    User,
    VolunteerCampaign,
    VolunteerRegistration,
)
from app.schemas import (
    CampaignCreate,
    CampaignOut,
    CommentCreate,
    CommentOut,
    CommunityCreate,
    CommunityDetailOut,
    CommunityGroupCreate,
    CommunityOut,
    GroupOut,
    PostCreate,
    PostOut,
    ReportCreate,
)

router = APIRouter(prefix="/community", tags=["community"])

# Simple keyword flagging for medical claims (CONTRACT.md).
CLAIM_KEYWORDS = ("doctor", "cure", "guarantee", "guaranteed", "treatment", "100%")


def _now() -> datetime:
    # SQLite stores naive datetimes; keep "now" naive so comparisons work.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _contains_claim(text: str) -> bool:
    low = (text or "").lower()
    return any(kw in low for kw in CLAIM_KEYWORDS)


def _author_name(db: Session, user_id: int | None) -> str | None:
    if user_id is None:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    return user.name if user else None


def _author_is_verified(db: Session, user_id: int | None) -> bool:
    """Phase 2: does the author hold the admin-granted verified-volunteer
    badge? (UserProfile.is_verified, kept in sync with User.is_verified
    by the verification flow.)"""
    if user_id is None:
        return False
    user = db.query(User).filter(User.id == user_id).first()
    return bool(user and user.is_verified)


def _counts(db: Session, post_id: int) -> tuple[int, int, int]:
    """Single source of truth for a post's counts, from the actual rows.

    Returns (likes, comments, shares). The stored likes_count /
    shares_count columns on the post row are NOT read anywhere: they are
    only a write-time cache, so they can never disagree with these counts.
    """
    likes = (
        db.query(CommunityReaction)
        .filter(
            CommunityReaction.post_id == post_id,
            CommunityReaction.reaction_type == "like",
        )
        .count()
    )
    shares = (
        db.query(CommunityReaction)
        .filter(
            CommunityReaction.post_id == post_id,
            CommunityReaction.reaction_type == "share",
        )
        .count()
    )
    comments = (
        db.query(CommunityComment)
        .filter(CommunityComment.post_id == post_id)
        .count()
    )
    return likes, comments, shares


def _comments_out(db: Session, post_id: int) -> list[CommentOut]:
    rows = (
        db.query(CommunityComment)
        .filter(CommunityComment.post_id == post_id)
        .order_by(CommunityComment.created_at.asc(), CommunityComment.id.asc())
        .all()
    )
    return [
        CommentOut(
            id=c.id,
            post_id=c.post_id,
            author_id=c.author_id,
            author_name=_author_name(db, c.author_id),
            parent_id=c.parent_id,
            body=c.body,
            created_at=c.created_at,
        )
        for c in rows
    ]


def _post_out(
    db: Session, post: CommunityPost, review_note: str | None = None,
    include_comments: bool = False,
) -> PostOut:
    likes, comments, shares = _counts(db, post.id)
    community = (
        db.query(Community).filter(Community.id == post.community_id).first()
        if post.community_id is not None
        else None
    )
    group = (
        db.query(CommunityGroup).filter(CommunityGroup.id == post.group_id).first()
        if post.group_id is not None
        else None
    )
    return PostOut(
        id=post.id,
        author_id=post.author_id,
        author_name=_author_name(db, post.author_id),
        # Phase 2: admin-granted verified-volunteer badge on the author.
        author_is_verified=_author_is_verified(db, post.author_id),
        category=post.category,
        title=post.title,
        body=post.body,
        image_url=post.image_url,
        campaign_id=post.campaign_id,
        community_id=post.community_id,
        community_name=community.name if community else None,
        community_kind=community.kind if community else None,
        group_id=post.group_id,
        group_name=group.name if group else None,
        status=post.status,
        is_verified_campaign=bool(post.is_verified_campaign),
        likes_count=likes,
        comments_count=comments,
        shares_count=shares,
        created_at=post.created_at,
        review_note=review_note,
        comments=_comments_out(db, post.id) if include_comments else None,
    )


def _post_or_404(db: Session, post_id: int) -> CommunityPost:
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


def _campaign_out(db: Session, c: VolunteerCampaign, registered: int) -> CampaignOut:
    org = db.query(User).filter(User.id == c.org_id).first() if c.org_id else None
    return CampaignOut(
        id=c.id,
        org_id=c.org_id,
        org_name=org.name if org else None,
        title=c.title,
        description=c.description,
        category=c.category,
        city=c.city,
        start_date=c.start_date,
        end_date=c.end_date,
        volunteers_needed=c.volunteers_needed,
        volunteers_registered=registered,
        status=c.status,
        created_at=c.created_at,
    )


def _registered_count(db: Session, campaign_id: int) -> int:
    return (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.campaign_id == campaign_id,
            VolunteerRegistration.status.in_(["registered", "confirmed"]),
        )
        .count()
    )


# ---------------------------------------------------------------------------
# Communities & groups
# ---------------------------------------------------------------------------
_optional_bearer = HTTPBearer(auto_error=False)


def _optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """Current user when a valid token is sent, else None (public reads)."""
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
    except JWTError:
        return None
    if user_id is None:
        return None
    return db.query(User).filter(User.id == int(user_id)).first()


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "community"


def _default_community_for_category(db: Session, category: str) -> Community | None:
    """Default community for a post category (SAME mapping as seed.py):
    blood_donation -> Blood Donation; organ_donation_education -> Organ
    Donation; every other category -> Peshawar Community (the general
    posts are Peshawar-local)."""
    if category == "blood_donation":
        slug = "blood-donation"
    elif category == "organ_donation_education":
        slug = "organ-donation"
    else:
        slug = "peshawar"
    return db.query(Community).filter(Community.slug == slug).first()


def _member_count(db: Session, community_id: int) -> int:
    return (
        db.query(CommunityMembership)
        .filter(CommunityMembership.community_id == community_id)
        .count()
    )


def _group_member_count(db: Session, group_id: int) -> int:
    return (
        db.query(GroupMembership)
        .filter(GroupMembership.group_id == group_id)
        .count()
    )


def _group_count(db: Session, community_id: int) -> int:
    return (
        db.query(CommunityGroup)
        .filter(CommunityGroup.community_id == community_id)
        .count()
    )


def _community_out(db: Session, c: Community, user: User | None = None) -> CommunityOut:
    is_member = False
    if user is not None:
        is_member = (
            db.query(CommunityMembership)
            .filter(
                CommunityMembership.community_id == c.id,
                CommunityMembership.user_id == user.id,
            )
            .first()
            is not None
        )
    return CommunityOut(
        id=c.id,
        name=c.name,
        slug=c.slug,
        kind=c.kind,
        city=c.city,
        description=c.description,
        member_count=_member_count(db, c.id),
        group_count=_group_count(db, c.id),
        is_member=is_member,
        is_demo=bool(c.is_demo),
    )


def _group_out(
    db: Session, g: CommunityGroup, user: User | None = None
) -> GroupOut:
    community = (
        db.query(Community).filter(Community.id == g.community_id).first()
    )
    is_member = False
    if user is not None:
        is_member = (
            db.query(GroupMembership)
            .filter(
                GroupMembership.group_id == g.id,
                GroupMembership.user_id == user.id,
            )
            .first()
            is not None
        )
    return GroupOut(
        id=g.id,
        community_id=g.community_id,
        community_name=community.name if community else None,
        name=g.name,
        description=g.description,
        member_count=_group_member_count(db, g.id),
        is_member=is_member,
        is_demo=bool(g.is_demo),
    )


def _community_or_404(db: Session, community_id: int) -> Community:
    community = db.query(Community).filter(Community.id == community_id).first()
    if community is None:
        raise HTTPException(status_code=404, detail="Community not found")
    return community


def _group_or_404(db: Session, group_id: int) -> CommunityGroup:
    group = db.query(CommunityGroup).filter(CommunityGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return group


@router.get("/communities", response_model=list[CommunityOut])
def list_communities(
    user: User | None = Depends(_optional_user),
    db: Session = Depends(get_db),
):
    communities = db.query(Community).order_by(Community.id.asc()).all()
    return [_community_out(db, c, user) for c in communities]


@router.post("/communities", response_model=CommunityOut, status_code=201)
def create_community(
    payload: CommunityCreate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    slug = _slugify(payload.name)
    existing = db.query(Community).filter(Community.slug == slug).first()
    if existing is not None:
        raise HTTPException(
            status_code=409, detail=f"A community with slug '{slug}' already exists"
        )
    community = Community(
        name=payload.name,
        slug=slug,
        kind=payload.kind,
        city=payload.city,
        description=payload.description,
        created_by=current_user.id,
        is_demo=False,
    )
    db.add(community)
    db.commit()
    db.refresh(community)
    return _community_out(db, community)


@router.get("/communities/{community_id}", response_model=CommunityDetailOut)
def get_community(
    community_id: int,
    user: User | None = Depends(_optional_user),
    db: Session = Depends(get_db),
):
    community = _community_or_404(db, community_id)
    out = _community_out(db, community, user)
    groups = (
        db.query(CommunityGroup)
        .filter(CommunityGroup.community_id == community.id)
        .order_by(CommunityGroup.id.asc())
        .all()
    )
    data = out.model_dump()
    data["groups"] = [_group_out(db, g, user) for g in groups]
    data["is_member"] = out.is_member
    return CommunityDetailOut(**data)


@router.post("/communities/{community_id}/join", response_model=dict)
def join_community(
    community_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _community_or_404(db, community_id)
    existing = (
        db.query(CommunityMembership)
        .filter(
            CommunityMembership.community_id == community_id,
            CommunityMembership.user_id == current_user.id,
        )
        .first()
    )
    if existing is None:
        db.add(
            CommunityMembership(
                community_id=community_id, user_id=current_user.id
            )
        )
        db.commit()
    return {"joined": True, "community_id": community_id}


@router.post("/communities/{community_id}/leave", response_model=dict)
def leave_community(
    community_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _community_or_404(db, community_id)
    existing = (
        db.query(CommunityMembership)
        .filter(
            CommunityMembership.community_id == community_id,
            CommunityMembership.user_id == current_user.id,
        )
        .first()
    )
    if existing is not None:
        db.delete(existing)
        db.commit()
    return {"left": True, "community_id": community_id}


@router.get("/groups", response_model=list[GroupOut])
def list_groups(
    community_id: int | None = None,
    kind: str | None = None,
    user: User | None = Depends(_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(CommunityGroup)
    if community_id is not None:
        query = query.filter(CommunityGroup.community_id == community_id)
    if kind is not None:
        community_ids = [
            c.id
            for c in db.query(Community)
            .filter(Community.kind.in_([kind, "both"]))
            .all()
        ]
        query = query.filter(CommunityGroup.community_id.in_(community_ids))
    return [
        _group_out(db, g, user)
        for g in query.order_by(CommunityGroup.id.asc()).all()
    ]


@router.post("/groups", response_model=GroupOut, status_code=201)
def create_group(
    payload: CommunityGroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    community = _community_or_404(db, payload.community_id)
    group = CommunityGroup(
        community_id=community.id,
        name=payload.name,
        description=payload.description,
        created_by=current_user.id,
        is_demo=False,
    )
    db.add(group)
    db.flush()
    # Creator auto-joins the group they just created.
    db.add(GroupMembership(group_id=group.id, user_id=current_user.id))
    db.commit()
    db.refresh(group)
    return _group_out(db, group, current_user)


@router.get("/groups/{group_id}", response_model=GroupOut)
def get_group(
    group_id: int,
    user: User | None = Depends(_optional_user),
    db: Session = Depends(get_db),
):
    return _group_out(db, _group_or_404(db, group_id), user)


@router.post("/groups/{group_id}/join", response_model=dict)
def join_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _group_or_404(db, group_id)
    existing = (
        db.query(GroupMembership)
        .filter(
            GroupMembership.group_id == group_id,
            GroupMembership.user_id == current_user.id,
        )
        .first()
    )
    if existing is None:
        db.add(GroupMembership(group_id=group_id, user_id=current_user.id))
        db.commit()
    return {"joined": True, "group_id": group_id}


@router.post("/groups/{group_id}/leave", response_model=dict)
def leave_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _group_or_404(db, group_id)
    existing = (
        db.query(GroupMembership)
        .filter(
            GroupMembership.group_id == group_id,
            GroupMembership.user_id == current_user.id,
        )
        .first()
    )
    if existing is not None:
        db.delete(existing)
        db.commit()
    return {"left": True, "group_id": group_id}


# ---------------------------------------------------------------- posts
@router.get("/posts", response_model=list[PostOut])
def list_posts(
    category: str | None = None,
    kind: str | None = None,
    community_id: int | None = None,
    group_id: int | None = None,
    trending: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    query = db.query(CommunityPost).filter(
        CommunityPost.status.in_(["published", "under_review"])
    )
    if category:
        query = query.filter(CommunityPost.category == category)
    if kind:
        # A kind filter matches communities of that kind OR "both" (city
        # communities carry both blood and organ posts).
        matching_ids = [
            c.id
            for c in db.query(Community)
            .filter(Community.kind.in_([kind, "both"]))
            .all()
        ]
        query = query.filter(CommunityPost.community_id.in_(matching_ids))
    if community_id is not None:
        query = query.filter(CommunityPost.community_id == community_id)
    if group_id is not None:
        query = query.filter(CommunityPost.group_id == group_id)
    posts = query.order_by(CommunityPost.created_at.desc()).all()
    if trending:
        cutoff = _now() - timedelta(days=7)
        scored = []
        for post in posts:
            if post.created_at and post.created_at < cutoff:
                continue
            likes, comments, _shares = _counts(db, post.id)
            scored.append((likes + comments, post))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        posts = [p for _, p in scored]
    return [_post_out(db, p) for p in posts]


@router.get("/trending", response_model=list[PostOut])
def trending_posts(kind: str | None = None, db: Session = Depends(get_db)):
    """Top posts by likes + comments in the last 7 days."""
    cutoff = _now() - timedelta(days=7)
    query = db.query(CommunityPost).filter(
        CommunityPost.status == "published",
        CommunityPost.created_at >= cutoff,
    )
    if kind:
        matching_ids = [
            c.id
            for c in db.query(Community)
            .filter(Community.kind.in_([kind, "both"]))
            .all()
        ]
        query = query.filter(CommunityPost.community_id.in_(matching_ids))
    posts = query.all()
    scored = []
    for post in posts:
        likes, comments, _shares = _counts(db, post.id)
        scored.append((likes + comments, post))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [_post_out(db, p) for _, p in scored[:10]]


@router.post("/posts", response_model=PostOut, status_code=201)
def create_post(
    payload: PostCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flagged = _contains_claim(payload.body) or _contains_claim(payload.title)
    # Resolve the community: a group_id pins the post to that group's
    # community (a provided community_id must match it); else an explicit
    # community_id; else the default community for the category (same
    # mapping as the seed backfill).
    group_id: int | None = None
    community_id: int | None = None
    if payload.group_id is not None:
        group = _group_or_404(db, payload.group_id)
        if payload.community_id is not None and payload.community_id != group.community_id:
            raise HTTPException(
                status_code=400,
                detail="community_id does not match the group's community",
            )
        group_id = group.id
        community_id = group.community_id
    elif payload.community_id is not None:
        community_id = _community_or_404(db, payload.community_id).id
    else:
        default_community = _default_community_for_category(db, payload.category)
        community_id = default_community.id if default_community else None
    post = CommunityPost(
        author_id=current_user.id,
        category=payload.category,
        title=payload.title,
        body=payload.body,
        image_url=payload.image_url,
        campaign_id=payload.campaign_id,
        community_id=community_id,
        group_id=group_id,
        status="under_review" if flagged else "published",
        is_verified_campaign=False,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    note = (
        "This post was automatically flagged for review because it contains "
        "medical-claim language (e.g. cure / guarantee / treatment)."
        if flagged
        else None
    )
    return _post_out(db, post, review_note=note)


@router.get("/posts/{post_id}", response_model=PostOut)
def get_post(post_id: int, db: Session = Depends(get_db)):
    post = _post_or_404(db, post_id)
    if post.status == "removed":
        raise HTTPException(status_code=404, detail="Post not found")
    # Detail page renders post.comments, so include them (the list endpoint
    # stays light and returns comments=None).
    return _post_out(db, post, include_comments=True)


@router.post("/posts/{post_id}/like", response_model=PostOut)
def like_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = _post_or_404(db, post_id)
    existing = (
        db.query(CommunityReaction)
        .filter(
            CommunityReaction.post_id == post_id,
            CommunityReaction.user_id == current_user.id,
            CommunityReaction.reaction_type == "like",
        )
        .first()
    )
    if existing is None:
        db.add(
            CommunityReaction(
                post_id=post_id, user_id=current_user.id, reaction_type="like"
            )
        )
        post.likes_count = int(post.likes_count or 0) + 1
        db.commit()
        db.refresh(post)
    return _post_out(db, post)


@router.post("/posts/{post_id}/comment", response_model=CommentOut, status_code=201)
def comment_post(
    post_id: int,
    payload: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _post_or_404(db, post_id)
    if payload.parent_id is not None:
        parent = (
            db.query(CommunityComment)
            .filter(
                CommunityComment.id == payload.parent_id,
                CommunityComment.post_id == post_id,
            )
            .first()
        )
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent comment not found")
    comment = CommunityComment(
        post_id=post_id,
        author_id=current_user.id,
        parent_id=payload.parent_id,
        body=payload.body,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentOut(
        id=comment.id,
        post_id=comment.post_id,
        author_id=comment.author_id,
        author_name=current_user.name,
        parent_id=comment.parent_id,
        body=comment.body,
        created_at=comment.created_at,
    )


@router.post("/posts/{post_id}/share", response_model=PostOut)
def share_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = _post_or_404(db, post_id)
    # Idempotent like `like_post`: a second share by the same user must not
    # insert a duplicate row (uq_post_reaction would 500) nor double-count.
    existing = (
        db.query(CommunityReaction)
        .filter(
            CommunityReaction.post_id == post_id,
            CommunityReaction.user_id == current_user.id,
            CommunityReaction.reaction_type == "share",
        )
        .first()
    )
    if existing is None:
        db.add(
            CommunityReaction(
                post_id=post_id, user_id=current_user.id, reaction_type="share"
            )
        )
        post.shares_count = int(post.shares_count or 0) + 1
        db.commit()
        db.refresh(post)
    return _post_out(db, post)


@router.post("/posts/{post_id}/save", response_model=dict)
def save_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _post_or_404(db, post_id)
    existing = (
        db.query(CommunitySavedPost)
        .filter(
            CommunitySavedPost.post_id == post_id,
            CommunitySavedPost.user_id == current_user.id,
        )
        .first()
    )
    if existing is None:
        db.add(CommunitySavedPost(post_id=post_id, user_id=current_user.id))
        db.commit()
    return {"saved": True, "post_id": post_id}


@router.post("/posts/{post_id}/report", response_model=dict, status_code=201)
def report_post(
    post_id: int,
    payload: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _post_or_404(db, post_id)
    db.add(
        CommunityReport(
            post_id=post_id,
            comment_id=None,
            reporter_id=current_user.id,
            reason=payload.reason,
            details=payload.details,
            status="open",
        )
    )
    db.commit()
    return {"reported": True, "post_id": post_id}


@router.post("/posts/{post_id}/follow-author", response_model=dict)
def follow_author(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = _post_or_404(db, post_id)
    if post.author_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot follow yourself")
    author = db.query(User).filter(User.id == post.author_id).first()
    is_org = bool(author and author.role == "organization")
    existing = (
        db.query(CommunityFollow)
        .filter(CommunityFollow.follower_id == current_user.id)
        .filter(
            (CommunityFollow.followee_org_id == post.author_id)
            if is_org
            else (CommunityFollow.followee_user_id == post.author_id)
        )
        .first()
    )
    if existing is None:
        follow = CommunityFollow(follower_id=current_user.id)
        if is_org:
            follow.followee_org_id = post.author_id
        else:
            follow.followee_user_id = post.author_id
        db.add(follow)
        db.commit()
    return {"following": True, "author_id": post.author_id}


# ---------------------------------------------------------------- campaigns
@router.get("/campaigns", response_model=list[CampaignOut])
def list_campaigns(
    city: str | None = None,
    status: str | None = None,
    # Phase 2: blood-drive calendar filters on category="blood_drive".
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(VolunteerCampaign)
    if city:
        query = query.filter(VolunteerCampaign.city.ilike(f"%{city}%"))
    if status:
        query = query.filter(VolunteerCampaign.status == status)
    if category:
        query = query.filter(VolunteerCampaign.category == category)
    return [
        _campaign_out(db, c, _registered_count(db, c.id))
        for c in query.order_by(VolunteerCampaign.created_at.desc()).all()
    ]


@router.post("/campaigns", response_model=CampaignOut, status_code=201)
def create_campaign(
    payload: CampaignCreate,
    current_user: User = Depends(require_role("organization", "admin")),
    db: Session = Depends(get_db),
):
    campaign = VolunteerCampaign(
        org_id=current_user.id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        city=payload.city,
        start_date=payload.start_date,
        end_date=payload.end_date,
        volunteers_needed=payload.volunteers_needed,
        status="active",
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return _campaign_out(db, campaign, 0)


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = (
        db.query(VolunteerCampaign)
        .filter(VolunteerCampaign.id == campaign_id)
        .first()
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return _campaign_out(db, campaign, _registered_count(db, campaign.id))


@router.post("/campaigns/{campaign_id}/register", response_model=dict, status_code=201)
def register_volunteer(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    campaign = (
        db.query(VolunteerCampaign)
        .filter(VolunteerCampaign.id == campaign_id)
        .first()
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != "active":
        raise HTTPException(status_code=400, detail="Campaign is not active")
    existing = (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.campaign_id == campaign_id,
            VolunteerRegistration.user_id == current_user.id,
            VolunteerRegistration.status.in_(["registered", "confirmed"]),
        )
        .first()
    )
    if existing:
        return {"registered": True, "campaign_id": campaign_id, "already": True}
    db.add(
        VolunteerRegistration(
            campaign_id=campaign_id, user_id=current_user.id, status="registered"
        )
    )
    db.commit()
    return {"registered": True, "campaign_id": campaign_id}


# ---------------------------------------------------------------------------
# Phase 2 — campaign tools: cancel an RSVP, organiser dashboard
# (registrations list + confirm), close a campaign.
# ---------------------------------------------------------------------------


def _campaign_or_404(db: Session, campaign_id: int) -> VolunteerCampaign:
    campaign = (
        db.query(VolunteerCampaign)
        .filter(VolunteerCampaign.id == campaign_id)
        .first()
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


def _require_organiser(
    db: Session, campaign: VolunteerCampaign, user: User
) -> None:
    if user.is_admin or campaign.org_id == user.id:
        return
    raise HTTPException(
        status_code=403,
        detail="Only the campaign organiser or an admin can do this",
    )


@router.get("/campaigns/{campaign_id}/my-registration", response_model=dict)
def my_campaign_registration(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """My own RSVP state for one campaign — drives the RSVP button label.

    Returns {"registered": bool, "status": str | None}. A cancelled RSVP
    counts as not registered, so the button offers RSVP again.
    """
    campaign = _campaign_or_404(db, campaign_id)
    reg = (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.campaign_id == campaign.id,
            VolunteerRegistration.user_id == current_user.id,
            VolunteerRegistration.status.in_(["registered", "confirmed"]),
        )
        .first()
    )
    return {
        "registered": reg is not None,
        "status": reg.status if reg else None,
        "campaign_id": campaign.id,
    }


@router.post("/campaigns/{campaign_id}/unregister", response_model=dict)
def unregister_volunteer(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel my own RSVP (registered → cancelled)."""
    campaign = _campaign_or_404(db, campaign_id)
    reg = (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.campaign_id == campaign.id,
            VolunteerRegistration.user_id == current_user.id,
            VolunteerRegistration.status.in_(["registered", "confirmed"]),
        )
        .first()
    )
    if reg is None:
        raise HTTPException(status_code=404, detail="You are not registered for this campaign")
    reg.status = "cancelled"
    db.commit()
    return {"registered": False, "campaign_id": campaign_id}


@router.get("/campaigns/{campaign_id}/registrations", response_model=list[dict])
def list_campaign_registrations(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Organiser dashboard: who RSVP'd (name + status). Only the organiser
    or an admin sees the list."""
    campaign = _campaign_or_404(db, campaign_id)
    _require_organiser(db, campaign, current_user)
    regs = (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.campaign_id == campaign.id,
            # Cancelled RSVPs are history, not the current list — the
            # organiser dashboard shows who is actually coming.
            VolunteerRegistration.status.in_(["registered", "confirmed"]),
        )
        .order_by(VolunteerRegistration.created_at.asc())
        .all()
    )
    out = []
    for reg in regs:
        user = db.query(User).filter(User.id == reg.user_id).first()
        out.append({
            "id": reg.id,
            "user_id": reg.user_id,
            "user_name": user.name if user else None,
            "status": reg.status,
            "created_at": reg.created_at,
        })
    return out


@router.post("/campaigns/{campaign_id}/registrations/{reg_id}/confirm", response_model=dict)
def confirm_registration(
    campaign_id: int,
    reg_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    campaign = _campaign_or_404(db, campaign_id)
    _require_organiser(db, campaign, current_user)
    reg = (
        db.query(VolunteerRegistration)
        .filter(
            VolunteerRegistration.id == reg_id,
            VolunteerRegistration.campaign_id == campaign.id,
        )
        .first()
    )
    if reg is None:
        raise HTTPException(status_code=404, detail="Registration not found")
    if reg.status != "registered":
        raise HTTPException(status_code=400, detail=f"Registration is {reg.status}")
    reg.status = "confirmed"
    db.commit()
    return {"id": reg.id, "status": "confirmed"}


@router.post("/campaigns/{campaign_id}/close", response_model=CampaignOut)
def close_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    campaign = _campaign_or_404(db, campaign_id)
    _require_organiser(db, campaign, current_user)
    if campaign.status != "active":
        raise HTTPException(status_code=400, detail=f"Campaign is {campaign.status}")
    campaign.status = "closed"
    db.commit()
    db.refresh(campaign)
    return _campaign_out(db, campaign, _registered_count(db, campaign.id))
