"""Admin module (Module 6): verifications, reports, users, audit log,
inventory monitor, stats.

Admin/moderator only (require_role('admin', 'moderator')); approve/reject
and suspend/unsuspend are admin-only. Every admin action writes an
AuditLog row.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.models import (
    AuditLog,
    BloodDonationRequest,
    BloodDonorProfile,
    BloodInventory,
    CommunityPost,
    CommunityReport,
    Conversation,
    HealthScreening,
    Hospital,
    MarketplaceItem,
    MedicalSupplyInventory,
    ModerationAction,
    OrganConsent,
    User,
    UserProfile,
)
from app.schemas import (
    AdminStatsOut,
    AdminVerificationOut,
    AuditLogOut,
    ResolveReportRequest,
)

router = APIRouter(prefix="/admin", tags=["admin"])

admin_only = require_role("admin")
mod_or_admin = require_role("admin", "moderator")


def _now() -> datetime:
    # SQLite stores naive datetimes; keep "now" naive so comparisons work.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _audit(
    db: Session,
    actor: User,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
    )


def _profile_for(db: Session, user_id: int) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


# ---------------------------------------------------------------- verifications
@router.get("/verifications", response_model=list[AdminVerificationOut])
def list_verifications(
    type: str | None = None,
    status: str | None = None,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    out: list[AdminVerificationOut] = []
    kinds = [type] if type in ("hospital", "organization", "donor") else [
        "hospital",
        "organization",
        "donor",
    ]
    if "hospital" in kinds:
        query = db.query(Hospital)
        if status:
            query = query.filter(Hospital.verification_status == status)
        for h in query.order_by(Hospital.created_at.desc()).all():
            out.append(
                AdminVerificationOut(
                    kind="hospital",
                    id=h.id,
                    name=h.name,
                    status=h.verification_status,
                    city=h.city,
                    created_at=h.created_at,
                )
            )
    if "organization" in kinds:
        for u in db.query(User).filter(User.role == "organization").order_by(User.created_at.desc()).all():
            profile = db.query(UserProfile).filter(UserProfile.user_id == u.id).first()
            state = "verified" if (u.is_verified or (profile and profile.is_verified)) else "pending"
            if status and state != status:
                continue
            out.append(
                AdminVerificationOut(
                    kind="organization",
                    id=u.id,
                    name=u.name,
                    status=state,
                    city=u.city,
                    created_at=u.created_at,
                )
            )
    if "donor" in kinds:
        for p in db.query(BloodDonorProfile).order_by(BloodDonorProfile.created_at.desc()).all():
            profile = db.query(UserProfile).filter(UserProfile.user_id == p.user_id).first()
            user = db.query(User).filter(User.id == p.user_id).first()
            state = "verified" if (profile and profile.is_verified) or (user and user.is_verified) else "pending"
            if status and state != status:
                continue
            out.append(
                AdminVerificationOut(
                    kind="donor",
                    id=p.id,
                    name=p.full_name or (user.name if user else "Donor"),
                    status=state,
                    city=p.city,
                    created_at=p.created_at,
                )
            )
    return out


def _verify_decision(
    db: Session, kind: str, entity_id: int, approve: bool, actor: User
) -> dict:
    if kind == "hospital":
        hospital = db.query(Hospital).filter(Hospital.id == entity_id).first()
        if hospital is None:
            raise HTTPException(status_code=404, detail="Hospital not found")
        hospital.verification_status = "verified" if approve else "rejected"
        hospital.is_verified = approve
        hospital.last_updated_at = _now()
        name = hospital.name
    elif kind in ("organization", "donor"):
        if kind == "organization":
            user = db.query(User).filter(User.id == entity_id).first()
            if user is None or user.role != "organization":
                raise HTTPException(status_code=404, detail="Organization not found")
            target_user_id = user.id
            name = user.name
        else:
            profile_row = (
                db.query(BloodDonorProfile)
                .filter(BloodDonorProfile.id == entity_id)
                .first()
            )
            if profile_row is None:
                raise HTTPException(status_code=404, detail="Donor profile not found")
            target_user_id = profile_row.user_id
            user = db.query(User).filter(User.id == target_user_id).first()
            name = profile_row.full_name or (user.name if user else "Donor")
        profile = _profile_for(db, target_user_id)
        profile.is_verified = approve
        if user is not None:
            user.is_verified = approve
    else:
        raise HTTPException(status_code=400, detail=f"Unknown verification kind: {kind}")
    _audit(
        db,
        actor,
        f"verification_{'approve' if approve else 'reject'}",
        kind,
        entity_id,
        {"name": name},
    )
    db.commit()
    return {"kind": kind, "id": entity_id, "name": name, "approved": approve}


@router.post("/verifications/{kind}/{entity_id}/approve", response_model=dict)
def approve_verification(
    kind: str,
    entity_id: int,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    return _verify_decision(db, kind, entity_id, True, current_user)


@router.post("/verifications/{kind}/{entity_id}/reject", response_model=dict)
def reject_verification(
    kind: str,
    entity_id: int,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    return _verify_decision(db, kind, entity_id, False, current_user)


# ---------------------------------------------------------------- reports
@router.get("/reports", response_model=list[dict])
def list_reports(
    status: str | None = None,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    query = db.query(CommunityReport)
    if status:
        query = query.filter(CommunityReport.status == status)
    out = []
    for r in query.order_by(CommunityReport.created_at.desc()).all():
        reporter = db.query(User).filter(User.id == r.reporter_id).first()
        out.append(
            {
                "id": r.id,
                "post_id": r.post_id,
                "comment_id": r.comment_id,
                "reporter_id": r.reporter_id,
                "reporter_name": reporter.name if reporter else None,
                "reason": r.reason,
                "details": r.details,
                "status": r.status,
                "created_at": r.created_at,
            }
        )
    return out


@router.post("/reports/{report_id}/resolve", response_model=dict)
def resolve_report(
    report_id: int,
    payload: ResolveReportRequest,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    report = db.query(CommunityReport).filter(CommunityReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    mapping = {"dismiss": "dismissed", "review": "reviewed", "action": "actioned"}
    report.status = mapping[payload.action]
    if payload.action == "action" and report.post_id:
        # An "action" resolution that records remove_post must actually remove it.
        post = db.query(CommunityPost).filter(CommunityPost.id == report.post_id).first()
        if post is not None:
            post.status = "removed"
    action_map = {
        "dismiss": "dismiss_report",
        "review": "approve_post",
        "action": "remove_post",
    }
    db.add(
        ModerationAction(
            moderator_id=current_user.id,
            target_type="report",
            target_id=report.id,
            action=action_map[payload.action],
            reason=payload.notes or payload.action,
        )
    )
    _audit(
        db,
        current_user,
        f"report_{payload.action}",
        "community_report",
        report.id,
        {"notes": payload.notes, "post_id": report.post_id},
    )
    db.commit()
    return {"id": report.id, "status": report.status, "action": payload.action}


# ---------------------------------------------------------------- users
@router.get("/users", response_model=list[dict])
def list_users(
    search: str | None = None,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if search:
        like = f"%{search}%"
        query = query.filter(User.name.ilike(like) | User.email.ilike(like))
    out = []
    for u in query.order_by(User.created_at.desc()).all():
        profile = db.query(UserProfile).filter(UserProfile.user_id == u.id).first()
        out.append(
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "city": u.city,
                "is_admin": bool(u.is_admin),
                "is_suspended": bool(u.is_suspended),
                "is_verified": bool(u.is_verified or (profile and profile.is_verified)),
                "created_at": u.created_at,
            }
        )
    return out


def _set_suspended(db: Session, user_id: int, suspend: bool, actor: User) -> dict:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == actor.id:
        raise HTTPException(status_code=400, detail="You cannot suspend your own account")
    user.is_suspended = suspend
    _audit(
        db,
        actor,
        "user_suspend" if suspend else "user_unsuspend",
        "user",
        user.id,
        {"name": user.name},
    )
    db.commit()
    return {"id": user.id, "name": user.name, "is_suspended": bool(user.is_suspended)}


@router.post("/users/{user_id}/suspend", response_model=dict)
def suspend_user(
    user_id: int,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    return _set_suspended(db, user_id, True, current_user)


@router.post("/users/{user_id}/unsuspend", response_model=dict)
def unsuspend_user(
    user_id: int,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    return _set_suspended(db, user_id, False, current_user)


# ---------------------------------------------------------------- audit log
@router.get("/audit-log", response_model=list[AuditLogOut])
def list_audit_log(
    limit: int = 100,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(max(1, min(limit, 500)))
        .all()
    )
    return rows


# ---------------------------------------------------------------- inventory monitor
@router.get("/inventory-monitor", response_model=list[dict])
def inventory_monitor(
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    """Hospitals whose inventory has not been updated in > 7 days
    (or that have no inventory rows at all)."""
    cutoff = _now() - timedelta(days=7)
    out = []
    for h in db.query(Hospital).order_by(Hospital.name.asc()).all():
        latest = None
        for row in db.query(BloodInventory).filter(BloodInventory.hospital_id == h.id).all():
            when = row.verified_at or row.updated_at or row.created_at
            if when and (latest is None or when > latest):
                latest = when
        for row in (
            db.query(MedicalSupplyInventory)
            .filter(MedicalSupplyInventory.hospital_id == h.id)
            .all()
        ):
            when = row.verified_at or row.updated_at or row.created_at
            if when and (latest is None or when > latest):
                latest = when
        if latest is None or latest < cutoff:
            out.append(
                {
                    "hospital_id": h.id,
                    "hospital_name": h.name,
                    "city": h.city,
                    "is_verified": bool(h.is_verified),
                    "last_inventory_update": latest,
                    "stale": True,
                }
            )
    return out


# ---------------------------------------------------------------- stats
@router.get("/stats", response_model=AdminStatsOut)
def stats(
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    return AdminStatsOut(
        users=db.query(User).count(),
        donors=db.query(BloodDonorProfile).count(),
        hospitals=db.query(Hospital).count(),
        open_blood_requests=db.query(BloodDonationRequest)
        .filter(BloodDonationRequest.status == "open")
        .count(),
        posts=db.query(CommunityPost).count(),
        open_reports=db.query(CommunityReport)
        .filter(CommunityReport.status == "open")
        .count(),
        screenings=db.query(HealthScreening).count(),
        marketplace_items=db.query(MarketplaceItem).count(),
        conversations=db.query(Conversation).count(),
        organ_consents=db.query(OrganConsent).count(),
    )
