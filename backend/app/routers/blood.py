"""Blood module (Module 1): donor profiles, blood requests, responses.

Privacy rules (CONTRACT.md):
- Public donor search returns name / group / city / distance / availability
  ONLY — never phone or email.
- A request's contact_phone (and patient_ref) is visible only to the
  requester, staff/admin, or a donor who accepted that request.
- Creating a request creates Notification rows for matching available
  donors and broadcasts over WS (app.main.broadcast is async, so the two
  endpoints that broadcast are async def).
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.main import broadcast
from app.models import (
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    BloodRequestStatusHistory,
    Notification,
    User,
)
from app.schemas import (
    BloodCloseRequest,
    BloodDonorResponseOut,
    BloodHistoryOut,
    BloodRequestCreate,
    BloodRequestOut,
    BloodRespondRequest,
    DonorProfileCreate,
    DonorProfileOut,
    PublicDonorOut,
)
from app.utils import haversine_km

router = APIRouter(prefix="/blood", tags=["blood"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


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
        created_at=req.created_at,
    )


def _write_history(db: Session, req: BloodDonationRequest, old: str | None, new: str, by: int) -> None:
    db.add(
        BloodRequestStatusHistory(
            request_id=req.id, old_status=old, new_status=new, changed_by=by
        )
    )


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
    return profile


@router.get("/donors", response_model=list[PublicDonorOut])
def search_donors(
    blood_group: str | None = None,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    """Public donor search. Response has NO contact info."""
    query = db.query(BloodDonorProfile).filter(BloodDonorProfile.is_active.is_(True))
    if blood_group:
        query = query.filter(BloodDonorProfile.blood_group == blood_group)
    if city:
        query = query.filter(BloodDonorProfile.city.ilike(f"%{city}%"))
    out: list[PublicDonorOut] = []
    for profile in query.all():
        distance = _distance_km(lat, lng, profile.lat, profile.lng)
        if radius_km is not None and lat is not None and lng is not None:
            if distance is None or distance > radius_km:
                continue
        out.append(
            PublicDonorOut(
                id=profile.id,
                name=_display_name(db, profile),
                blood_group=profile.blood_group,
                city=profile.city,
                availability_status=profile.availability_status,
                distance_km=distance,
            )
        )
    out.sort(key=lambda d: (d.distance_km is None, d.distance_km or 0))
    return out


# ---------------------------------------------------------------- requests
@router.post("/requests", response_model=BloodRequestOut, status_code=201)
async def create_request(
    payload: BloodRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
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
        status="open",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    _write_history(db, req, None, "open", current_user.id)
    db.commit()

    # Notify matching available donors: same blood group, consented, active.
    donors = (
        db.query(BloodDonorProfile)
        .filter(
            BloodDonorProfile.blood_group == payload.blood_group,
            BloodDonorProfile.availability_status == "available",
            BloodDonorProfile.consent_to_requests.is_(True),
        )
        .all()
    )
    notified = 0
    for donor in donors:
        if donor.user_id == current_user.id:
            continue
        if payload.city and donor.city and donor.city.lower() != payload.city.lower():
            continue
        db.add(
            Notification(
                user_id=donor.user_id,
                type="blood_request",
                title=f"Blood needed: {payload.blood_group} ({payload.urgency})",
                body=(
                    f"{payload.units} unit(s) of {payload.blood_group} needed in "
                    f"{payload.city}"
                    + (f" at {payload.hospital_name}." if payload.hospital_name else ".")
                ),
                link=f"/blood/requests/{req.id}",
                is_read=False,
            )
        )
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
                {
                    "type": "blood_request",
                    "title": f"Blood needed: {payload.blood_group} ({payload.urgency})",
                    "body": f"{payload.units} unit(s) of {payload.blood_group} needed in {payload.city}.",
                    "link": f"/blood/requests/{req.id}",
                },
            )
        except Exception:
            pass
    if notified:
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
    query = db.query(BloodDonationRequest)
    if blood_group:
        query = query.filter(BloodDonationRequest.blood_group == blood_group)
    if city:
        query = query.filter(BloodDonationRequest.city.ilike(f"%{city}%"))
    if status:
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
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    return _request_out(db, req, current_user)


@router.post("/requests/{request_id}/respond", response_model=BloodDonorResponseOut)
async def respond_to_request(
    request_id: int,
    payload: BloodRespondRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(BloodDonationRequest).filter(BloodDonationRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Blood request not found")
    if req.status not in ("open", "matched"):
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
    response.status = payload.status
    response.responded_at = _now()
    response.notes = payload.notes
    if payload.status == "accepted" and req.status == "open":
        old = req.status
        req.status = "matched"
        _write_history(db, req, old, "matched", current_user.id)
    db.commit()
    db.refresh(response)
    # Tell the requester.
    db.add(
        Notification(
            user_id=req.requester_id,
            type="blood_response",
            title=f"Donor {payload.status} your blood request",
            body=f"{_display_name(db, profile)} {payload.status} the request for {req.blood_group} in {req.city}.",
            link=f"/blood/requests/{req.id}",
            is_read=False,
        )
    )
    db.commit()
    try:
        await broadcast(
            req.requester_id,
            {
                "type": "blood_response",
                "title": f"Donor {payload.status} your blood request",
                "body": f"A donor {payload.status} the request for {req.blood_group} in {req.city}.",
                "link": f"/blood/requests/{req.id}",
            },
        )
    except Exception:
        pass
    return response


@router.post("/requests/{request_id}/close", response_model=BloodRequestOut)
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
    if req.status in ("fulfilled", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Request is already {req.status}")
    old = req.status
    req.status = payload.status
    _write_history(db, req, old, payload.status, current_user.id)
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
