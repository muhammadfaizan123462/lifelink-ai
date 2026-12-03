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
    BloodDonorResponse,
    BloodInventory,
    BloodRequestStatusHistory,
    CommunityPost,
    CommunityReport,
    Conversation,
    EmergencyAssistanceRequest,
    HealthScreening,
    Hospital,
    MarketplaceItem,
    MedicalSupplyInventory,
    ModerationAction,
    OrganConsent,
    TrustReport,
    User,
    UserProfile,
    VerificationRequest,
)
from app.notify import notify
from app.routers.trust import _report_out
from app.schemas import (
    AdminStatsOut,
    AdminVerificationOut,
    AuditLogOut,
    ResolveReportRequest,
    TrustReportOut,
    TrustReportResolveRequest,
    VerificationRequestOut,
    VerificationRequestReview,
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
    elif kind == "volunteer":
        # Phase 2: admin-granted verified-volunteer badge. entity_id is the
        # volunteer's user id; approval marks their profile verified (shown
        # as a badge on their community posts). This is NOT an official or
        # government verification — the badge means "checked by an admin".
        user = db.query(User).filter(User.id == entity_id).first()
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        profile = _profile_for(db, user.id)
        profile.is_verified = approve
        user.is_verified = approve
        name = user.name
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
        # Phase 1 lifecycle: "open" no longer exists — active requests are
        # pending / matching / contacted.
        open_blood_requests=db.query(BloodDonationRequest)
        .filter(BloodDonationRequest.status.in_(("pending", "matching", "contacted")))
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


# ------------------------------------------------- Phase 1: trust + verification queues
@router.get("/trust-reports", response_model=list[TrustReportOut])
def list_trust_reports(
    status: str | None = None,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    """Moderation queue for user-submitted trust reports (Phase 1)."""
    query = db.query(TrustReport)
    if status:
        query = query.filter(TrustReport.status == status)
    rows = query.order_by(TrustReport.created_at.desc()).all()
    return [_report_out(db, r) for r in rows]


def _trust_action_effect(db: Session, report: TrustReport, actor: User) -> str | None:
    """The real effect of an "action" resolution on a trust report's
    target. Returns a short description for the audit log."""
    if report.target_type == "blood_request":
        req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == report.target_id).first()
        if req is not None and req.status in ("pending", "matching", "contacted"):
            old = req.status
            req.status = "cancelled"
            db.add(
                BloodRequestStatusHistory(
                    request_id=req.id, old_status=old, new_status="cancelled",
                    changed_by=actor.id,
                )
            )
            notify(
                db, req.requester_id, "report_update",
                "Your blood request was cancelled after a review",
                "An admin reviewed a report about your blood request and "
                "cancelled it. Contact support if you think this is wrong.",
                link=f"/blood/requests/{req.id}",
            )
            return "blood request cancelled"
    elif report.target_type == "blood_donor":
        profile = db.query(BloodDonorProfile).filter(BloodDonorProfile.id == report.target_id).first()
        if profile is not None and profile.is_active:
            profile.is_active = False
            notify(
                db, profile.user_id, "report_update",
                "Your donor profile was deactivated after a review",
                "An admin reviewed a report about your donor profile and "
                "deactivated it. Contact support if you think this is wrong.",
            )
            return "donor profile deactivated"
    elif report.target_type == "user":
        user = db.query(User).filter(User.id == report.target_id).first()
        if user is not None and not user.is_suspended:
            _set_suspended(db, user.id, True, actor)
            return "user suspended"
    elif report.target_type == "emergency_request":
        row = db.query(EmergencyAssistanceRequest).filter(EmergencyAssistanceRequest.id == report.target_id).first()
        if row is not None and row.status not in ("cancelled", "resolved"):
            row.status = "cancelled"
            return "emergency request cancelled"
    elif report.target_type == "marketplace_item":
        # Phase 2: a reported listing is hidden (removed from the public
        # listing) after review.
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == report.target_id).first()
        if item is not None and item.status != "removed":
            item.status = "removed"
            if item.donor_id:
                notify(
                    db, item.donor_id, "report_update",
                    "Your marketplace listing was removed after a review",
                    "An admin reviewed a report about your listing and removed it. "
                    "Contact support if you think this is wrong.",
                )
            return "marketplace listing removed"
    return None


@router.post("/trust-reports/{report_id}/resolve", response_model=dict)
def resolve_trust_report(
    report_id: int,
    payload: TrustReportResolveRequest,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    report = db.query(TrustReport).filter(TrustReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Trust report not found")
    if report.status != "open":
        raise HTTPException(status_code=400, detail=f"Report is already {report.status}")
    mapping = {"dismiss": "dismissed", "review": "reviewed", "action": "actioned"}
    effect = _trust_action_effect(db, report, current_user) if payload.action == "action" else None
    report.status = mapping[payload.action]
    action_map = {
        "dismiss": "dismiss_report",
        "review": "approve_post",
        "action": "remove_post",
    }
    db.add(
        ModerationAction(
            moderator_id=current_user.id,
            target_type="trust_report",
            target_id=report.id,
            action=action_map[payload.action],
            reason=payload.notes or payload.action,
        )
    )
    _audit(
        db,
        current_user,
        f"trust_report_{payload.action}",
        "trust_report",
        report.id,
        {"notes": payload.notes, "target": f"{report.target_type}#{report.target_id}", "effect": effect},
    )
    if report.reporter_id:
        notify(
            db, report.reporter_id, "report_update",
            "Your report was reviewed",
            f"Your report about {report.target_type} #{report.target_id} was "
            f"{report.status}" + (f" ({effect})" if effect else "") + ".",
        )
    db.commit()
    return {"id": report.id, "status": report.status, "action": payload.action, "effect": effect}


@router.get("/verification-requests", response_model=list[VerificationRequestOut])
def list_verification_requests(
    status: str | None = None,
    kind: str | None = None,
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    """Verification queue (Phase 1): pending donor / hospital /
    organization verification requests from users."""
    query = db.query(VerificationRequest)
    if status:
        query = query.filter(VerificationRequest.status == status)
    if kind:
        query = query.filter(VerificationRequest.kind == kind)
    out = []
    for row in query.order_by(VerificationRequest.created_at.desc()).all():
        user = db.query(User).filter(User.id == row.user_id).first()
        label = None
        if row.kind == "donor":
            p = db.query(BloodDonorProfile).filter(BloodDonorProfile.id == row.subject_id).first()
            label = p.full_name if p else None
        elif row.kind == "hospital":
            h = db.query(Hospital).filter(Hospital.id == row.subject_id).first()
            label = h.name if h else None
        out.append(
            VerificationRequestOut(
                id=row.id,
                user_id=row.user_id,
                user_name=user.name if user else None,
                kind=row.kind,
                subject_id=row.subject_id,
                subject_label=label,
                document_url=row.document_url,
                note=row.note,
                status=row.status,
                review_note=row.review_note,
                created_at=row.created_at,
            )
        )
    return out


@router.post("/verification-requests/{request_id}/decision", response_model=dict)
def decide_verification_request(
    request_id: int,
    payload: VerificationRequestReview,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    """Decide a verification request. Approving applies the underlying
    verification (hospital / donor / organization) via the same path as
    the direct approve endpoint; rejecting only marks the request."""
    row = db.query(VerificationRequest).filter(VerificationRequest.id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Verification request not found")
    if row.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is already {row.status}")
    approve = payload.decision == "approve"
    if approve:
        # _verify_decision commits; the request row is updated after.
        _verify_decision(db, row.kind, row.subject_id, True, current_user)
    row.status = "verified" if approve else "rejected"
    row.review_note = payload.review_note
    _audit(
        db,
        current_user,
        f"verification_request_{payload.decision}",
        "verification_request",
        row.id,
        {"kind": row.kind, "subject_id": row.subject_id, "note": payload.review_note},
    )
    notify(
        db, row.user_id, "verification_update",
        f"Your {row.kind} verification was {'approved' if approve else 'rejected'}",
        payload.review_note or (
            f"An admin reviewed your {row.kind} verification request."
        ),
    )
    db.commit()
    return {
        "id": row.id, "kind": row.kind, "subject_id": row.subject_id,
        "status": row.status, "approved": approve,
    }
