"""Matching module (Module 5): explainable matching for items, blood,
hospitals — and organ referral information ONLY (no organ matching).

Every result carries `match_reasons`: human-readable strings explaining
WHY it matched. Blood results sort by urgency then distance; hospitals
sort verified-first, then newest verified_at.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.donor_rules import is_eligible
from app.models import (
    BloodBankProfile,
    BloodDonorProfile,
    BloodInventory,
    Hospital,
    MarketplaceItem,
    User,
)
from app.schemas import MatchItemOut, OrganReferralOut
from app.utils import haversine_km

router = APIRouter(prefix="/match", tags=["matching"])

ORGAN_INSTITUTIONS = [
    {
        "name": "SIUT Karachi (demo referral)",
        "city": "Karachi",
        "note": "Authorised transplant institution — contact directly for organ donation guidance.",
    },
    {
        "name": "Shaukat Khanum (demo referral)",
        "city": "Lahore",
        "note": "Authorised transplant institution — contact directly for organ donation guidance.",
    },
    {
        "name": "PKLI Lahore (demo referral)",
        "city": "Lahore",
        "note": "Authorised transplant institution — contact directly for organ donation guidance.",
    },
]

URGENCY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _distance(lat, lng, lat2, lng2):
    if lat is None or lng is None or lat2 is None or lng2 is None:
        return None
    try:
        return haversine_km(lat, lng, lat2, lng2)
    except Exception:
        return None


def _age_text(when: datetime | None) -> str | None:
    if not when:
        return None
    if when.tzinfo is not None:
        when = when.replace(tzinfo=None)
    # SQLite stores naive datetimes; compare against naive "now".
    delta = datetime.now(timezone.utc).replace(tzinfo=None) - when
    if delta.total_seconds() < 0:
        return "just now"
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return "updated less than an hour ago"
    if hours < 24:
        return f"updated {int(hours)}h ago"
    return f"updated {int(hours // 24)}d ago"


@router.get("/items", response_model=list[MatchItemOut])
def match_items(
    q: str | None = None,
    category: str | None = None,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    db: Session = Depends(get_db),
):
    """Available donated items, with a reason for each match."""
    query = db.query(MarketplaceItem).filter(MarketplaceItem.status == "available")
    if category:
        query = query.filter(MarketplaceItem.category.ilike(f"%{category}%"))
    if city:
        query = query.filter(MarketplaceItem.city.ilike(f"%{city}%"))
    if q:
        like = f"%{q}%"
        query = query.filter(
            MarketplaceItem.title.ilike(like) | MarketplaceItem.description.ilike(like)
        )
    out = []
    for item in query.order_by(MarketplaceItem.created_at.desc()).all():
        reasons = ["Available now"]
        if category and item.category and category.lower() in item.category.lower():
            reasons.append(f"Category matches '{item.category}'")
        if city and item.city:
            reasons.append(f"Located in {item.city}")
        if q:
            reasons.append(f"Matches your search '{q}'")
        if item.condition:
            reasons.append(f"Condition: {item.condition}")
        distance = _distance(lat, lng, item.lat, item.lng)
        if distance is not None:
            reasons.append(f"{distance} km away")
        out.append(
            MatchItemOut(
                kind="item",
                id=item.id,
                title=item.title,
                city=item.city,
                distance_km=distance,
                match_reasons=reasons,
                extra={"category": item.category, "condition": item.condition},
            )
        )
    out.sort(key=lambda m: (m.distance_km is None, m.distance_km or 0))
    return out


@router.get("/blood")
def match_blood(
    blood_group: str | None = None,
    city: str | None = None,
    urgency: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Matching donors + blood banks for a blood group, with reasons.

    Sorted by urgency (critical first) then distance. Contact details are
    never included here — use a blood request to contact a donor.
    """
    donor_query = db.query(BloodDonorProfile).filter(
        BloodDonorProfile.availability_status == "available",
        BloodDonorProfile.consent_to_requests.is_(True),
    )
    if blood_group:
        donor_query = donor_query.filter(BloodDonorProfile.blood_group == blood_group)
    if city:
        donor_query = donor_query.filter(BloodDonorProfile.city.ilike(f"%{city}%"))

    donors = []
    for profile in donor_query.all():
        # The 90-day waiting period hides recently-donated donors even
        # when their stored availability still says "available".
        if not is_eligible(profile):
            continue
        reasons = []
        if blood_group:
            reasons.append(f"Same blood group {blood_group}")
        elif profile.blood_group:
            reasons.append(f"Blood group {profile.blood_group}")
        reasons.append("Available to donate now")
        if city and profile.city:
            reasons.append(f"Located in {profile.city}")
        distance = _distance(lat, lng, profile.lat, profile.lng)
        if distance is not None:
            reasons.append(f"{distance} km away")
        user = db.query(User).filter(User.id == profile.user_id).first()
        donors.append(
            {
                "kind": "donor",
                "id": profile.id,
                "name": profile.full_name or (user.name if user else "Donor"),
                "blood_group": profile.blood_group,
                "city": profile.city,
                "distance_km": distance,
                "match_reasons": reasons,
            }
        )
    donors.sort(key=lambda d: (d["distance_km"] is None, d["distance_km"] or 0))

    banks = []
    bank_query = db.query(BloodBankProfile).filter(BloodBankProfile.is_active.is_(True))
    for bank in bank_query.all():
        hospital = (
            db.query(Hospital).filter(Hospital.id == bank.hospital_id).first()
            if bank.hospital_id
            else None
        )
        if city and hospital and hospital.city and city.lower() not in hospital.city.lower():
            continue
        reasons = ["Blood bank"]
        if hospital:
            if hospital.is_verified:
                reasons.append("Verified hospital")
            if hospital.city:
                reasons.append(f"Located in {hospital.city}")
        if blood_group and hospital:
            row = (
                db.query(BloodInventory)
                .filter(
                    BloodInventory.hospital_id == hospital.id,
                    BloodInventory.blood_group == blood_group,
                )
                .first()
            )
            if row:
                if row.status == "available" and row.units_available > 0:
                    reasons.append(f"{row.units_available} unit(s) of {blood_group} in stock")
                elif row.status == "unconfirmed":
                    reasons.append(f"{blood_group} stock unconfirmed — call to verify")
                else:
                    reasons.append(f"{blood_group} currently unavailable here")
                age = _age_text(row.verified_at)
                if age:
                    reasons.append(f"Inventory {age}")
        distance = _distance(lat, lng, hospital.lat, hospital.lng) if hospital else None
        if distance is not None:
            reasons.append(f"{distance} km away")
        banks.append(
            {
                "kind": "blood_bank",
                "id": bank.id,
                "name": bank.name,
                "hospital_id": bank.hospital_id,
                "hospital_name": hospital.name if hospital else None,
                "city": hospital.city if hospital else None,
                "distance_km": distance,
                "match_reasons": reasons,
            }
        )
    banks.sort(key=lambda b: (b["distance_km"] is None, b["distance_km"] or 0))
    return {
        "urgency": urgency or "medium",
        "urgency_rank": URGENCY_RANK.get((urgency or "medium").lower(), 2),
        "donors": donors,
        "blood_banks": banks,
    }


@router.get("/hospitals", response_model=list[MatchItemOut])
def match_hospitals(
    service: str | None = None,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    db: Session = Depends(get_db),
):
    """Hospitals, verified first, then newest verified_at, with reasons."""
    query = db.query(Hospital)
    if city:
        query = query.filter(Hospital.city.ilike(f"%{city}%"))
    hospitals = query.all()

    def sort_key(h: Hospital):
        verified_at = h.last_updated_at
        return (
            0 if h.is_verified else 1,
            -(verified_at.timestamp() if verified_at else 0),
        )

    hospitals.sort(key=sort_key)
    out = []
    for h in hospitals:
        services = h.services or []
        departments = h.departments or []
        if service:
            hay = " ".join(str(s) for s in list(services) + list(departments)).lower()
            if service.lower() not in hay and service.lower() not in (h.name or "").lower():
                continue
        reasons = []
        if h.is_verified:
            reasons.append("Verified hospital")
        else:
            reasons.append("Not yet verified — confirm details by phone")
        if service:
            reasons.append(f"Offers '{service}'")
        if h.has_blood_bank:
            reasons.append("Has a blood bank")
        if h.city:
            reasons.append(f"Located in {h.city}")
        age = _age_text(h.last_updated_at)
        if age:
            reasons.append(f"Information {age}")
        distance = _distance(lat, lng, h.lat, h.lng)
        if distance is not None:
            reasons.append(f"{distance} km away")
        out.append(
            MatchItemOut(
                kind="hospital",
                id=h.id,
                title=h.name,
                city=h.city,
                distance_km=distance,
                match_reasons=reasons,
                extra={
                    "verified": bool(h.is_verified),
                    "has_blood_bank": bool(h.has_blood_bank),
                },
            )
        )
    return out


@router.get("/organ", response_model=OrganReferralOut)
def match_organ():
    """Organ referral information ONLY — no donor/recipient matching."""
    return OrganReferralOut(
        institutions=ORGAN_INSTITUTIONS,
        guidance=(
            "Organ donation in Pakistan is arranged only through authorised "
            "transplant institutions. If you are interested in registering as "
            "an organ donor, use POST /api/organ/register-interest to record "
            "your interest, then contact one of the institutions above directly "
            "— they will explain consent, eligibility, and the legal process. "
            "LifeLink AI never matches donors with recipients and never shares "
            "your details with any institution."
        ),
    )
