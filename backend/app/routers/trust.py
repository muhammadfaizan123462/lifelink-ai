"""Trust module (Phase 1): user-submitted trust reports (flag a blood
request, donor, emergency request or user) and verification requests
(donor / hospital / organization asks an admin to verify them).

Submitting a report or a verification request never changes anything by
itself — only an admin decision does (see routers/admin.py). All
submissions are rate-limited and audited.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    BloodDonationRequest,
    BloodDonorProfile,
    EmergencyAssistanceRequest,
    HospitalStaff,
    MarketplaceItem,
    TrustReport,
    User,
    VerificationRequest,
)
from app.notify import log_audit, notify
from app.rate_limit import rate_limit
from app.schemas import (
    TrustReportCreate,
    TrustReportOut,
    VerificationRequestCreate,
    VerificationRequestOut,
)

router = APIRouter(prefix="/trust", tags=["trust"])


def _admin_ids(db: Session) -> list[int]:
    return [
        u.id
        for u in db.query(User)
        .filter((User.is_admin.is_(True)) | (User.role == "admin"))
        .all()
    ]


def _target_label(db: Session, target_type: str, target_id: int) -> str | None:
    if target_type == "blood_request":
        r = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == target_id).first()
        return f"{r.blood_group} · {r.units} unit(s) · {r.city}" if r else None
    if target_type == "blood_donor":
        p = db.query(BloodDonorProfile).filter(BloodDonorProfile.id == target_id).first()
        return f"{p.full_name} ({p.blood_group}, {p.city})" if p else None
    if target_type == "emergency_request":
        e = db.query(EmergencyAssistanceRequest).filter(EmergencyAssistanceRequest.id == target_id).first()
        return f"{e.emergency_type} · {e.patient_location}" if e else None
    if target_type == "user":
        u = db.query(User).filter(User.id == target_id).first()
        return u.name if u else None
    if target_type == "marketplace_item":
        # Phase 2: report a marketplace listing (scam / wrong item / medicine).
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == target_id).first()
        return f"{item.title} ({item.category})" if item else None
    return None


def _target_exists(db: Session, target_type: str, target_id: int) -> bool:
    return _target_label(db, target_type, target_id) is not None


def _report_out(db: Session, r: TrustReport) -> TrustReportOut:
    reporter = db.query(User).filter(User.id == r.reporter_id).first()
    return TrustReportOut(
        id=r.id,
        reporter_id=r.reporter_id,
        reporter_name=reporter.name if reporter else None,
        target_type=r.target_type,
        target_id=r.target_id,
        target_label=_target_label(db, r.target_type, r.target_id),
        reason=r.reason,
        details=r.details,
        status=r.status,
        created_at=r.created_at,
    )


# ---------------------------------------------------------------- reports
@router.post(
    "/reports",
    response_model=TrustReportOut,
    status_code=201,
    dependencies=[Depends(rate_limit("trust_report", 10, 3600))],
)
def submit_report(
    payload: TrustReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not _target_exists(db, payload.target_type, payload.target_id):
        raise HTTPException(status_code=404, detail="Reported item not found")
    if payload.target_type == "user" and payload.target_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot report yourself")
    row = TrustReport(
        reporter_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason,
        details=payload.details,
        status="open",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "trust_report_created", "trust_report", row.id, {
        "target_type": payload.target_type, "target_id": payload.target_id,
    })
    for admin_id in _admin_ids(db):
        notify(
            db, admin_id, "trust_report",
            "New trust report needs review",
            f"{payload.target_type} #{payload.target_id}: {payload.reason}",
            link="/admin",
        )
    db.commit()
    return _report_out(db, row)


@router.get("/reports/mine", response_model=list[TrustReportOut])
def my_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(TrustReport)
        .filter(TrustReport.reporter_id == current_user.id)
        .order_by(TrustReport.created_at.desc())
        .all()
    )
    return [_report_out(db, r) for r in rows]


# ---------------------------------------------------------------- verification requests
@router.post(
    "/verification-requests",
    response_model=VerificationRequestOut,
    status_code=201,
    dependencies=[Depends(rate_limit("verification_request", 5, 3600))],
)
def submit_verification_request(
    payload: VerificationRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject_id: int | None = None
    subject_label: str | None = None
    if payload.kind == "donor":
        profile = (
            db.query(BloodDonorProfile)
            .filter(BloodDonorProfile.user_id == current_user.id)
            .first()
        )
        if profile is None:
            raise HTTPException(
                status_code=400, detail="Register as a blood donor first"
            )
        subject_id = profile.id
        subject_label = profile.full_name
    elif payload.kind == "hospital":
        if not payload.subject_id:
            raise HTTPException(status_code=400, detail="hospital id is required")
        staff = (
            db.query(HospitalStaff)
            .filter(
                HospitalStaff.hospital_id == payload.subject_id,
                HospitalStaff.user_id == current_user.id,
            )
            .first()
        )
        if staff is None and not current_user.is_admin:
            raise HTTPException(
                status_code=403,
                detail="Only staff of that hospital can request its verification",
            )
        subject_id = payload.subject_id
    elif payload.kind == "volunteer":
        # Phase 2: a volunteer asks for the admin-granted verified-volunteer
        # badge. The subject is the caller themself; approval sets their
        # profile verified (see admin._verify_decision).
        subject_id = current_user.id
        subject_label = current_user.name
    else:  # organization
        if current_user.role != "organization" and not current_user.is_admin:
            raise HTTPException(
                status_code=403,
                detail="Only organization accounts can request organization verification",
            )
        subject_id = current_user.id
        subject_label = current_user.name
    # One open request per subject at a time.
    existing = (
        db.query(VerificationRequest)
        .filter(
            VerificationRequest.kind == payload.kind,
            VerificationRequest.subject_id == subject_id,
            VerificationRequest.status == "pending",
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="A verification request for this is already pending"
        )
    row = VerificationRequest(
        user_id=current_user.id,
        kind=payload.kind,
        subject_id=subject_id,
        document_url=payload.document_url,
        note=payload.note,
        status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "verification_requested", "verification_request", row.id, {
        "kind": payload.kind, "subject_id": subject_id,
    })
    for admin_id in _admin_ids(db):
        notify(
            db, admin_id, "verification_request",
            "New verification request",
            f"{payload.kind} verification requested by {current_user.name}.",
            link="/admin",
        )
    db.commit()
    return VerificationRequestOut(
        id=row.id,
        user_id=row.user_id,
        user_name=current_user.name,
        kind=row.kind,
        subject_id=row.subject_id,
        subject_label=subject_label,
        document_url=row.document_url,
        note=row.note,
        status=row.status,
        review_note=row.review_note,
        created_at=row.created_at,
    )


@router.get("/verification-requests/mine", response_model=list[VerificationRequestOut])
def my_verification_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(VerificationRequest)
        .filter(VerificationRequest.user_id == current_user.id)
        .order_by(VerificationRequest.created_at.desc())
        .all()
    )
    out = []
    for row in rows:
        label = None
        if row.kind == "donor":
            p = db.query(BloodDonorProfile).filter(BloodDonorProfile.id == row.subject_id).first()
            label = p.full_name if p else None
        out.append(
            VerificationRequestOut(
                id=row.id,
                user_id=row.user_id,
                user_name=current_user.name,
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
