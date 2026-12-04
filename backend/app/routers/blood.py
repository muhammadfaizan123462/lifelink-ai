"""Blood module (Module 1): donor profiles, blood requests, responses.

Phase 1 lifecycle (Dec 2026):
    pending -> matching -> contacted -> fulfilled
    (cancelled / expired are terminal from any active state)
- pending: just created, matching not yet run (or no donors found).
- matching: matching donors found and notified.
- contacted: at least one donor accepted.
- fulfilled / cancelled: closed by the requester (or staff/admin).
- expired: past expires_at without fulfilment (set by the lazy sweep).

Privacy rules (CONTRACT.md):
- Public donor search returns name / group / city / distance / availability
  ONLY — never phone or email. Donors inside the 90-day waiting period
  after a donation are hidden entirely (see app.donor_rules).
- A request's contact_phone (and patient_ref) is visible only to the
  requester, staff/admin, or a donor who accepted that request.
- Creating a request creates Notification rows for matching available
  donors and broadcasts over WS (app.main.broadcast is async, so the two
  endpoints that broadcast are async def).
- Duplicate requests (same requester, group, patient ref / hospital,
  within 24h) are refused with 409.
- Request creation is rate-limited (5/hour per user); responses and
  closes 20/hour per user. The limiter is per-process (see rate_limit).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.donor_rules import (
    available_from,
    badges_for_count,
    is_eligible,
    waiting_reason,
)
from app.main import broadcast
from app.models import (
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    BloodRequestStatusHistory,
    DonationLog,
    User,
)
from app.notify import log_audit, notify
from app.rate_limit import rate_limit
from app.schemas import (
    BloodCloseRequest,
    BloodDonorResponseOut,
    BloodHistoryOut,
    BloodRequestCreate,
    BloodRequestOut,
    BloodRespondRequest,
    BloodResponseListOut,
    DonorAvailabilityUpdate,
    DonorProfileCreate,
    DonorProfileOut,
    LogDonationRequest,
    PublicDonorOut,
)
from app.utils import haversine_km

router = APIRouter(prefix="/blood", tags=["blood"])

# Statuses a request can still move in. Terminal statuses never change.
ACTIVE_STATUSES = ("pending", "matching", "contacted")
TERMINAL_STATUSES = ("fulfilled", "cancelled", "expired")

# A request expires at its required-by time (or 7 days after creation when
# no required-by time is set). Reminders go out once the request is 48h old.
REQUEST_EXPIRY_DAYS = 7
REMINDER_AFTER_HOURS = 48
DUPLICATE_WINDOW_HOURS = 24


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _naive(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def _distance_km(lat, lng, lat2, lng2):
    if lat is None or lng is None or lat2 is None or lng2 is None:
        return None
    try:
        return haversine_km(lat, lng, lat2, lng2)
    except Exception:
        return None


def _display_name(db: Session, profile: BloodDonorProfile) -> str:
    if profile.full_name:
        return profile.full_name
    user = db.query(User).filter(User.id == profile.user_id).first()
    return user.name if user else "Donor"


def _can_view_contact(db: Session, req: BloodDonationRequest, user: User) -> bool:
    if user.id == req.requester_id:
        return True
    if user.is_admin or user.role in ("admin", "moderator", "hospital_staff"):
        return True
    accepted = (
        db.query(BloodDonorResponse)
        .filter(
            BloodDonorResponse.request_id == req.id,
            BloodDonorResponse.donor_id == user.id,
            BloodDonorResponse.status == "accepted",
        )
        .first()
    )
    return accepted is not None


def _request_out(db: Session, req: BloodDonationRequest, viewer: User | None) -> BloodRequestOut:
    show_private = bool(viewer and _can_view_contact(db, req, viewer))
    return BloodRequestOut(
        id=req.id,
        requester_id=req.requester_id,
        patient_ref=req.patient_ref if show_private else None,
        blood_group=req.blood_group,
        units=req.units,
        hospital_id=req.hospital_id,
        hospital_name=req.hospital_name,
        department=req.department,
        city=req.city,
        lat=req.lat,
        lng=req.lng,
        required_at=req.required_at,
        urgency=req.urgency,
        contact_person=req.contact_person if show_private else None,
        contact_phone=req.contact_phone if show_private else None,
        document_url=req.document_url,
        status=req.status,
        expires_at=req.expires_at,
        reminder_sent_at=req.reminder_sent_at,
        created_at=req.created_at,
    )


def _profile_out(profile: BloodDonorProfile) -> DonorProfileOut:
    return DonorProfileOut(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        blood_group=profile.blood_group,
        city=profile.city,
        lat=profile.lat,
        lng=profile.lng,
        availability_status=profile.availability_status,
        last_donation_date=profile.last_donation_date,
        consent_to_requests=profile.consent_to_requests,
        available_from=available_from(profile),
    )


def _write_history(db: Session, req: BloodDonationRequest, old: str | None, new: str, by: int | None) -> None:
    db.add(
        BloodRequestStatusHistory(
            request_id=req.id, old_status=old, new_status=new, changed_by=by
        )
    )


def _set_status(db: Session, req: BloodDonationRequest, new: str, by: int | None) -> None:
    old = req.status
    req.status = new
    _write_history(db, req, old, new, by)


def _sweep_requests(db: Session) -> None:
    """Lazy expiry + reminders. Runs at the start of blood reads/writes —
    there is no background worker on serverless, so the sweep is done
    inline (idempotent: expiry and reminders each happen once)."""
    now = _now()
    now_naive = _naive(now)
    changed = False
    active = (
        db.query(BloodDonationRequest)
        .filter(BloodDonationRequest.status.in_(ACTIVE_STATUSES))
        .all()
    )
    for req in active:
        expires = _naive(req.expires_at)
        if expires is not None and now_naive is not None and now_naive > expires:
            _set_status(db, req, "expired", None)  # system-driven, no actor
            if req.requester_id:
                notify(
                    db,
                    req.requester_id,
                    "blood_request_update",
                    f"Your blood request expired ({req.blood_group})",
                    f"The request for {req.units} unit(s) of {req.blood_group} in "
                    f"{req.city or ''} expired unfulfilled. Create a new one if "
                    "blood is still needed.",
                    link=f"/blood/requests/{req.id}",
                )
            log_audit(db, None, "request_expired", "blood_request", req.id, {})
            changed = True
            continue
        created = _naive(req.created_at)
        if (
            req.reminder_sent_at is None
            and created is not None
            and now_naive is not None
            and (now_naive - created).total_seconds() >= REMINDER_AFTER_HOURS * 3600
        ):
            if req.requester_id:
                notify(
                    db,
                    req.requester_id,
                    "blood_request_reminder",
                    f"Still need blood? ({req.blood_group})",
                    f"Your request for {req.units} unit(s) of {req.blood_group} in "
                    f"{req.city or ''} is still open. Confirm it is still needed "
                    "or close it if blood has been arranged.",
                    link=f"/blood/requests/{req.id}",
                )
            req.reminder_sent_at = now_naive
            changed = True
    if changed:
        db.commit()


def _matching_donors(db: Session, blood_group: str, city: str | None):
    """Donors eligible to be notified for a request: same group, eligible
    under the donor rules, same city when the request names one."""
    profiles = (
        db.query(BloodDonorProfile)
        .filter(
            BloodDonorProfile.blood_group == blood_group,
            BloodDonorProfile.is_active.is_(True),
        )
        .all()
    )
    out = []
    for p in profiles:
        if not is_eligible(p):
            continue
        if city and p.city and p.city.lower() != city.lower():
            continue
        out.append(p)
    return out


# ---------------------------------------------------------------- donors
@router.post("/donors", response_model=DonorProfileOut, status_code=201)
def register_donor(
    payload: DonorProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register or update the caller's own donor profile (upsert by user)."""
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == current_user.id)
        .first()
    )
    if profile is None:
        profile = BloodDonorProfile(user_id=current_user.id)
        db.add(profile)
    profile.full_name = payload.full_name or current_user.name
    profile.blood_group = payload.blood_group
    profile.city = payload.city
    profile.lat = payload.lat
    profile.lng = payload.lng
    profile.contact_preference = payload.contact_preference
    profile.availability_status = payload.availability_status
    profile.last_donation_date = payload.last_donation_date
    profile.consent_to_requests = payload.consent_to_requests
    profile.is_active = True
    db.commit()
    db.refresh(profile)
    return _profile_out(profile)


@router.post("/donors/availability", response_model=DonorProfileOut)
def set_availability(
    payload: DonorAvailabilityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The donor's own availability toggle (+ optional last-donation date).
    The 90-day waiting period is computed, not stored — toggling to
    "available" never overrides it."""
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == current_user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(
            status_code=400, detail="Register as a blood donor first"
        )
    profile.availability_status = payload.availability_status
    if payload.last_donation_date is not None:
        if _naive(payload.last_donation_date) > _naive(_now()):
            raise HTTPException(
                status_code=400, detail="Last donation date cannot be in the future"
            )
        profile.last_donation_date = payload.last_donation_date
    db.commit()
    db.refresh(profile)
    log_audit(
        db,
        current_user.id,
        "donor_availability",
        "blood_donor_profile",
        profile.id,
        {"availability_status": profile.availability_status},
    )
    db.commit()
    return _profile_out(profile)


@router.post("/donors/log-donation", response_model=DonorProfileOut)
def log_donation(
    payload: LogDonationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record a donation (defaults to today). Sets the last-donation date,
    which hides the donor from matching/search until the 90-day safe
    interval passes. Never a claim the app verified the donation — it is
    the donor's own record."""
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == current_user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(
            status_code=400, detail="Register as a blood donor first"
        )
    when = payload.donation_date or _now()
    if _naive(when) > _naive(_now()):
        raise HTTPException(
            status_code=400, detail="Donation date cannot be in the future"
        )
    profile.last_donation_date = _naive(when)
    # Phase 3: one DonationLog row per donation, so the lifetime count
    # (and the thank-you badges) can be computed. Same donor + same date
    # twice = one row (a double-tap on "log donation" must not inflate
    # the count).
    already = (
        db.query(DonationLog)
        .filter(
            DonationLog.donor_id == current_user.id,
            DonationLog.donation_date == _naive(when),
        )
        .first()
    )
    if already is None:
        db.add(DonationLog(donor_id=current_user.id, donation_date=_naive(when)))
    db.commit()
    db.refresh(profile)
    log_audit(
        db,
        current_user.id,
        "donor_log_donation",
        "blood_donor_profile",
        profile.id,
        {"donation_date": profile.last_donation_date.isoformat() if profile.last_donation_date else None},
    )
    db.commit()
    return _profile_out(profile)


@router.get("/donors/me", response_model=DonorProfileOut)
def my_donor_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == current_user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="No donor profile yet")
    return _profile_out(profile)


@router.get("/donors", response_model=list[PublicDonorOut])
def search_donors(
    blood_group: str | None = None,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    """Public donor search. Response has NO contact info. Donors inside
    the 90-day waiting period, paused, or without consent are hidden."""
    query = db.query(BloodDonorProfile).filter(BloodDonorProfile.is_active.is_(True))
    if blood_group:
        query = query.filter(BloodDonorProfile.blood_group == blood_group)
    if city:
        query = query.filter(BloodDonorProfile.city.ilike(f"%{city}%"))
    # Phase 3 — donation counts for the public rows, one grouped query
    # (not one query per donor). Badges are thank-you markers only.
    from sqlalchemy import func as _func

    _counts = dict(
        db.query(DonationLog.donor_id, _func.count())
        .group_by(DonationLog.donor_id)
        .all()
    )
    out: list[PublicDonorOut] = []
    for profile in query.all():
        if not is_eligible(profile):
            continue
        distance = _distance_km(lat, lng, profile.lat, profile.lng)
        if radius_km is not None and lat is not None and lng is not None:
            if distance is None or distance > radius_km:
                continue
        _count = _counts.get(profile.user_id, 0)
        out.append(
            PublicDonorOut(
                id=profile.id,
                name=_display_name(db, profile),
                blood_group=profile.blood_group,
                city=profile.city,
                availability_status=profile.availability_status,
                distance_km=distance,
                available_from=available_from(profile),
                donation_count=_count,
                badges=badges_for_count(_count),
            )
        )
    out.sort(key=lambda d: (d.distance_km is None, d.distance_km or 0))
    return out


# ---------------------------------------------------------------- requests
@router.post(
    "/requests",
    response_model=BloodRequestOut,
    status_code=201,
    dependencies=[Depends(rate_limit("blood_create", 5, 3600))],
)
async def create_request(
    payload: BloodRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _sweep_requests(db)
    # Duplicate detection: same requester + group + (patient ref or
    # hospital) with an active request created in the last 24h.
    since = _naive(_now()) - timedelta(hours=DUPLICATE_WINDOW_HOURS)
    dup_query = db.query(BloodDonationRequest).filter(
        BloodDonationRequest.requester_id == current_user.id,
        BloodDonationRequest.blood_group == payload.blood_group,
        BloodDonationRequest.status.in_(ACTIVE_STATUSES),
        BloodDonationRequest.created_at >= since,
    )
    if payload.patient_ref:
        dup_query = dup_query.filter(
            BloodDonationRequest.patient_ref == payload.patient_ref
        )
    elif payload.hospital_id:
        dup_query = dup_query.filter(
            BloodDonationRequest.hospital_id == payload.hospital_id
        )
    else:
        dup_query = dup_query.filter(BloodDonationRequest.city == payload.city)
    if dup_query.first() is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "A very similar blood request from you is already open. "
                "Check your existing requests before creating a duplicate."
            ),
        )
    req = BloodDonationRequest(
        requester_id=current_user.id,
        patient_ref=payload.patient_ref,
        blood_group=payload.blood_group,
        units=payload.units,
        hospital_id=payload.hospital_id,
        hospital_name=payload.hospital_name,
        department=payload.department,
        city=payload.city,
        lat=payload.lat,
        lng=payload.lng,
        required_at=payload.required_at,
        urgency=payload.urgency,
        contact_person=payload.contact_person,
        contact_phone=payload.contact_phone,
        document_url=payload.document_url,
        status="pending",
        expires_at=_naive(payload.required_at),
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    _write_history(db, req, None, "pending", current_user.id)
    log_audit(db, current_user.id, "request_created", "blood_request", req.id, {
        "blood_group": payload.blood_group, "units": payload.units,
        "city": payload.city,
    })
    db.commit()

    # Notify matching available donors: same blood group, eligible, city.
    donors = _matching_donors(db, payload.blood_group, payload.city)
    notified = 0
    for donor in donors:
        if donor.user_id == current_user.id:
            continue
        title = f"Blood needed: {payload.blood_group} ({payload.urgency})"
        body = (
            f"{payload.units} unit(s) of {payload.blood_group} needed in "
            f"{payload.city}"
            + (f" at {payload.hospital_name}." if payload.hospital_name else ".")
        )
        notify(db, donor.user_id, "blood_request", title, body, link=f"/blood/requests/{req.id}")
        db.add(
            BloodDonorResponse(
                request_id=req.id,
                donor_id=donor.user_id,
                status="notified",
                notes=None,
            )
        )
        notified += 1
        try:
            await broadcast(
                donor.user_id,
                {"type": "blood_request", "title": title, "body": body, "link": f"/blood/requests/{req.id}"},
            )
        except Exception:
            pass
    if notified:
        _set_status(db, req, "matching", current_user.id)
        db.commit()
    return _request_out(db, req, current_user)


@router.get("/requests", response_model=list[BloodRequestOut])
def list_requests(
    blood_group: str | None = None,
    city: str | None = None,
    status: str | None = None,
    urgency: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _sweep_requests(db)
    query = db.query(BloodDonationRequest)
    if blood_group:
        query = query.filter(BloodDonationRequest.blood_group == blood_group)
    if city:
        query = query.filter(BloodDonationRequest.city.ilike(f"%{city}%"))
    if status:
        # "active" is a convenience filter for pending/matching/contacted.
        if status == "active":
            query = query.filter(BloodDonationRequest.status.in_(ACTIVE_STATUSES))
        else:
            query = query.filter(BloodDonationRequest.status == status)
    if urgency:
        query = query.filter(BloodDonationRequest.urgency == urgency)
    rows = query.order_by(BloodDonationRequest.created_at.desc()).all()
    return [_request_out(db, r, current_user) for r in rows]


@router.get("/requests/{request_id}", response_model=BloodRequestOut)
def get_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _sweep_requests(db)
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    return _request_out(db, req, current_user)


@router.get("/requests/{request_id}/responses", response_model=list[BloodResponseListOut])
def list_responses(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Donor responses to a request. The requester / staff / admin see
    all of them (with donor names); a donor sees only their own response;
    anyone else gets 403."""
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    is_privileged = (
        current_user.id == req.requester_id
        or current_user.is_admin
        or current_user.role in ("admin", "moderator", "hospital_staff")
    )
    query = db.query(BloodDonorResponse).filter(
        BloodDonorResponse.request_id == request_id
    )
    if not is_privileged:
        query = query.filter(BloodDonorResponse.donor_id == current_user.id)
        if query.first() is None:
            raise HTTPException(
                status_code=403, detail="Only the requester, staff, or a responding donor can see responses"
            )
    out = []
    for r in query.order_by(BloodDonorResponse.created_at.asc()).all():
        name = None
        if is_privileged or r.donor_id == current_user.id:
            donor_user = db.query(User).filter(User.id == r.donor_id).first()
            profile = (
                db.query(BloodDonorProfile)
                .filter(BloodDonorProfile.user_id == r.donor_id)
                .first()
            )
            name = (profile.full_name if profile and profile.full_name else None) or (
                donor_user.name if donor_user else "Donor"
            )
        out.append(
            BloodResponseListOut(
                id=r.id,
                request_id=r.request_id,
                # Privileged viewers see every donor id; a donor sees their
                # own id on their own response, never anyone else's.
                donor_id=r.donor_id if (is_privileged or r.donor_id == current_user.id) else None,
                donor_name=name,
                status=r.status,
                responded_at=r.responded_at,
                notes=r.notes,
            )
        )
    return out


@router.post(
    "/requests/{request_id}/respond",
    response_model=BloodDonorResponseOut,
    dependencies=[Depends(rate_limit("blood_respond", 20, 3600))],
)
async def respond_to_request(
    request_id: int,
    payload: BloodRespondRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    if req.status not in ACTIVE_STATUSES:
        raise HTTPException(status_code=400, detail=f"Request is {req.status}; it cannot be answered")
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == current_user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(
            status_code=400, detail="Register as a blood donor before responding"
        )
    if payload.status in ("accepted", "completed") and not is_eligible(profile):
        reason = waiting_reason(profile) or "not currently eligible"
        raise HTTPException(
            status_code=400,
            detail=f"You cannot donate right now: {reason}.",
        )
    response = (
        db.query(BloodDonorResponse)
        .filter(
            BloodDonorResponse.request_id == request_id,
            BloodDonorResponse.donor_id == current_user.id,
        )
        .first()
    )
    if response is None:
        response = BloodDonorResponse(
            request_id=request_id, donor_id=current_user.id
        )
        db.add(response)
    if payload.status == "completed" and response.status != "accepted":
        raise HTTPException(
            status_code=400,
            detail="Only a donor who accepted this request can mark it completed",
        )
    response.status = payload.status
    response.responded_at = _now()
    response.notes = payload.notes
    if payload.status == "accepted" and req.status in ("pending", "matching"):
        _set_status(db, req, "contacted", current_user.id)
    if payload.status == "completed":
        # The donation happened: record it so the 90-day interval applies.
        profile.last_donation_date = _naive(_now())
    db.commit()
    db.refresh(response)
    log_audit(
        db,
        current_user.id,
        f"donor_response_{payload.status}",
        "blood_request",
        req.id,
        {"donor_id": current_user.id},
    )
    # Tell the requester (with a contact option: the request page lists
    # accepted donors and links to in-app chat).
    display = _display_name(db, profile)
    if payload.status == "accepted":
        title = "A donor accepted your blood request"
        body = (
            f"{display} accepted the request for {req.blood_group} in "
            f"{req.city}. Open the request to message them in the app."
        )
    elif payload.status == "completed":
        title = "A donor completed a donation for your request"
        body = f"{display} marked their donation for {req.blood_group} as completed."
    else:
        title = "A donor declined your blood request"
        body = f"{display} declined the request for {req.blood_group} in {req.city}."
    notify(db, req.requester_id, "blood_response", title, body, link=f"/blood/requests/{req.id}")
    db.commit()
    try:
        await broadcast(
            req.requester_id,
            {"type": "blood_response", "title": title, "body": body, "link": f"/blood/requests/{req.id}"},
        )
    except Exception:
        pass
    return response


@router.post(
    "/requests/{request_id}/close",
    response_model=BloodRequestOut,
    dependencies=[Depends(rate_limit("blood_close", 20, 3600))],
)
def close_request(
    request_id: int,
    payload: BloodCloseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    allowed = (
        current_user.id == req.requester_id
        or current_user.is_admin
        or current_user.role in ("admin", "moderator", "hospital_staff")
    )
    if not allowed:
        raise HTTPException(
            status_code=403, detail="Only the requester or staff/admin can close this request"
        )
    if req.status in TERMINAL_STATUSES:
        raise HTTPException(status_code=400, detail=f"Request is already {req.status}")
    old = req.status
    req.status = payload.status
    _write_history(db, req, old, payload.status, current_user.id)
    log_audit(
        db,
        current_user.id,
        f"request_{payload.status}",
        "blood_request",
        req.id,
        {"by": current_user.id},
    )
    # On fulfilment, thank the donors who accepted.
    if payload.status == "fulfilled":
        accepted = (
            db.query(BloodDonorResponse)
            .filter(
                BloodDonorResponse.request_id == request_id,
                BloodDonorResponse.status.in_(("accepted", "completed")),
            )
            .all()
        )
        for resp in accepted:
            if resp.donor_id and resp.donor_id != current_user.id:
                notify(
                    db,
                    resp.donor_id,
                    "blood_request_update",
                    f"Blood request fulfilled ({req.blood_group})",
                    "Thank you — the request you responded to has been marked fulfilled.",
                    link=f"/blood/requests/{req.id}",
                )
    db.commit()
    db.refresh(req)
    return _request_out(db, req, current_user)


@router.post("/requests/{request_id}/confirm-still-needed", response_model=BloodRequestOut)
def confirm_still_needed(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The requester confirms the blood is still needed: expiry moves
    7 days out and the reminder cycle resets."""
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    allowed = (
        current_user.id == req.requester_id
        or current_user.is_admin
        or current_user.role in ("admin", "moderator", "hospital_staff")
    )
    if not allowed:
        raise HTTPException(
            status_code=403, detail="Only the requester or staff/admin can confirm this request"
        )
    if req.status not in ACTIVE_STATUSES:
        raise HTTPException(status_code=400, detail=f"Request is {req.status}; it cannot be confirmed")
    req.expires_at = _naive(_now()) + timedelta(days=REQUEST_EXPIRY_DAYS)
    req.reminder_sent_at = None
    log_audit(
        db,
        current_user.id,
        "request_confirmed_still_needed",
        "blood_request",
        req.id,
        {"expires_at": req.expires_at.isoformat() if req.expires_at else None},
    )
    db.commit()
    db.refresh(req)
    return _request_out(db, req, current_user)


@router.get("/requests/{request_id}/history", response_model=list[BloodHistoryOut])
def request_history(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    rows = (
        db.query(BloodRequestStatusHistory)
        .filter(BloodRequestStatusHistory.request_id == request_id)
        .order_by(BloodRequestStatusHistory.changed_at.asc())
        .all()
    )
    return rows
