"""Community module (Module 3): posts, comments, reactions, campaigns.

Medical-claim posts are auto-flagged `under_review` when the body contains
claim keywords (doctor / cure / guarantee / guaranteed / treatment / 100%).
Like/share counters on the post row are kept in sync with the reaction
table; comment counts are computed from the comment table.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import (
    CommunityComment,
    CommunityFollow,
    CommunityPost,
    CommunityReaction,
    CommunityReport,
    CommunitySavedPost,
    User,
    VolunteerCampaign,
    VolunteerRegistration,
)
from app.schemas import (
    CampaignCreate,
    CampaignOut,
    CommentCreate,
    CommentOut,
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


def _post_out(db: Session, post: CommunityPost, review_note: str | None = None) -> PostOut:
    comments = (
        db.query(CommunityComment)
        .filter(CommunityComment.post_id == post.id)
        .count()
    )
    return PostOut(
        id=post.id,
        author_id=post.author_id,
        author_name=_author_name(db, post.author_id),
        category=post.category,
        title=post.title,
        body=post.body,
        image_url=post.image_url,
        campaign_id=post.campaign_id,
        status=post.status,
        is_verified_campaign=bool(post.is_verified_campaign),
        likes_count=int(post.likes_count or 0),
        comments_count=comments,
        shares_count=int(post.shares_count or 0),
        created_at=post.created_at,
        review_note=review_note,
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


# ---------------------------------------------------------------- posts
@router.get("/posts", response_model=list[PostOut])
def list_posts(
    category: str | None = None,
    trending: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    query = db.query(CommunityPost).filter(
        CommunityPost.status.in_(["published", "under_review"])
    )
    if category:
        query = query.filter(CommunityPost.category == category)
    posts = query.order_by(CommunityPost.created_at.desc()).all()
    if trending:
        cutoff = _now() - timedelta(days=7)
        scored = []
        for post in posts:
            if post.created_at and post.created_at < cutoff:
                continue
            comments = (
                db.query(CommunityComment)
                .filter(CommunityComment.post_id == post.id)
                .count()
            )
            scored.append(((post.likes_count or 0) + comments, post))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        posts = [p for _, p in scored]
    return [_post_out(db, p) for p in posts]


@router.get("/trending", response_model=list[PostOut])
def trending_posts(db: Session = Depends(get_db)):
    """Top posts by likes + comments in the last 7 days."""
    cutoff = _now() - timedelta(days=7)
    posts = (
        db.query(CommunityPost)
        .filter(
            CommunityPost.status == "published",
            CommunityPost.created_at >= cutoff,
        )
        .all()
    )
    scored = []
    for post in posts:
        comments = (
            db.query(CommunityComment)
            .filter(CommunityComment.post_id == post.id)
            .count()
        )
        scored.append(((post.likes_count or 0) + comments, post))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [_post_out(db, p) for _, p in scored[:10]]


@router.post("/posts", response_model=PostOut, status_code=201)
def create_post(
    payload: PostCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flagged = _contains_claim(payload.body) or _contains_claim(payload.title)
    post = CommunityPost(
        author_id=current_user.id,
        category=payload.category,
        title=payload.title,
        body=payload.body,
        image_url=payload.image_url,
        campaign_id=payload.campaign_id,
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
    return _post_out(db, post)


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
    db: Session = Depends(get_db),
):
    query = db.query(VolunteerCampaign)
    if city:
        query = query.filter(VolunteerCampaign.city.ilike(f"%{city}%"))
    if status:
        query = query.filter(VolunteerCampaign.status == status)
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
