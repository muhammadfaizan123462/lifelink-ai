"""Hospitals module (Module 2): directory, verification, inventory, staff,
hospital blood requests, and emergency assistance requests.

One router object holds both /hospitals/* and /emergency/* paths because
app.main mounts only `hospitals.router`.

Honesty rule (CONTRACT.md): never invent stock — inventory rows only ever
store what staff submits, with an explicit status (available / unavailable /
unconfirmed) and verified_at. Emergency responses always carry the
"not an emergency service" notice.
"""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import (
    BloodDonationRequest,
    BloodInventory,
    EmergencyAssistanceRequest,
    EmergencyContact,
    EmergencyProfile,
    Hospital,
    HospitalStaff,
    HospitalVerificationDocument,
    InventoryUpdateLog,
    MedicalSupplyInventory,
    User,
)
from app.notify import log_audit
from app.rate_limit import rate_limit
from app.schemas import (
    BloodInventoryOut,
    EmergencyContactCreate,
    EmergencyContactOut,
    EmergencyContactUpdate,
    EmergencyCreate,
    EmergencyOut,
    EmergencyProfileOut,
    EmergencyProfileUpsert,
    EmergencyStatusUpdate,
    HospitalCreate,
    HospitalOut,
    HospitalStaffAdd,
    HospitalStaffOut,
    HospitalUpdate,
    HospitalVerifyRequest,
    InventoryOut,
    InventoryUpdateRequest,
    SupplyInventoryOut,
)

router = APIRouter(tags=["hospitals", "emergency"])

EMERGENCY_NOTICE = (
    "LifeLink AI is not an emergency service. For life-threatening "
    "emergencies call local emergency services (1122 in Pakistan) immediately."
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slug(name: str, db: Session) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "hospital"
    slug, n = base, 1
    while db.query(Hospital).filter(Hospital.slug == slug).first():
        n += 1
        slug = f"{base}-{n}"
    return slug


def _hospital_or_404(db: Session, hospital_id: int) -> Hospital:
    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if hospital is None:
        raise HTTPException(status_code=404, detail="Hospital not found")
    return hospital


def _is_staff_of(db: Session, hospital_id: int, user: User) -> bool:
    if user.is_admin or user.role == "admin":
        return True
    row = (
        db.query(HospitalStaff)
        .filter(
            HospitalStaff.hospital_id == hospital_id,
            HospitalStaff.user_id == user.id,
            HospitalStaff.is_authorized.is_(True),
        )
        .first()
    )
    return row is not None


def _require_staff_or_admin(db: Session, hospital_id: int, user: User) -> None:
    if not _is_staff_of(db, hospital_id, user):
        raise HTTPException(
            status_code=403,
            detail="Only staff of this hospital or an admin can do this",
        )


def _hospital_out(h: Hospital) -> HospitalOut:
    return HospitalOut(
        id=h.id,
        name=h.name,
        slug=h.slug,
        is_verified=bool(h.is_verified),
        verification_status=h.verification_status,
        address=h.address,
        city=h.city,
        lat=h.lat,
        lng=h.lng,
        phone=h.phone,
        emergency_phone=h.emergency_phone,
        departments=h.departments or [],
        services=h.services or [],
        has_blood_bank=bool(h.has_blood_bank),
        hours=h.hours,
        wheelchair_accessible=bool(h.wheelchair_accessible),
        is_demo=bool(h.is_demo),
    )


def _inventory_out(db: Session, hospital_id: int) -> InventoryOut:
    blood = (
        db.query(BloodInventory)
        .filter(BloodInventory.hospital_id == hospital_id)
        .order_by(BloodInventory.blood_group.asc())
        .all()
    )
    supplies = (
        db.query(MedicalSupplyInventory)
        .filter(MedicalSupplyInventory.hospital_id == hospital_id)
        .order_by(MedicalSupplyInventory.item_name.asc())
        .all()
    )
    return InventoryOut(
        hospital_id=hospital_id,
        blood=[BloodInventoryOut.model_validate(b) for b in blood],
        supplies=[SupplyInventoryOut.model_validate(s) for s in supplies],
    )


# ---------------------------------------------------------------- directory
@router.get("/hospitals", response_model=list[HospitalOut])
def list_hospitals(
    city: str | None = None,
    verified: bool | None = None,
    has_blood_bank: bool | None = None,
    # Phase 2 — hospital service finder ("which hospital in Peshawar
    # provides dialysis?") + step-free access filter. `service` matches
    # against the hospital's services list (case-insensitive, substring).
    service: str | None = None,
    wheelchair_accessible: bool | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Hospital)
    if city:
        query = query.filter(Hospital.city.ilike(f"%{city}%"))
    if verified is not None:
        query = query.filter(Hospital.is_verified.is_(verified))
    if has_blood_bank is not None:
        query = query.filter(Hospital.has_blood_bank.is_(has_blood_bank))
    if wheelchair_accessible is not None:
        query = query.filter(Hospital.wheelchair_accessible.is_(wheelchair_accessible))
    rows = query.order_by(Hospital.name.asc()).all()
    if service:
        # services is a JSON list — filter in Python (same as labs tests).
        needle = service.strip().lower()
        rows = [
            h for h in rows
            if any(needle in str(s).lower() for s in (h.services or []))
            or any(needle in str(d).lower() for d in (h.departments or []))
        ]
    return [_hospital_out(h) for h in rows]


@router.get("/hospitals/{hospital_id}", response_model=HospitalOut)
def get_hospital(hospital_id: int, db: Session = Depends(get_db)):
    return _hospital_out(_hospital_or_404(db, hospital_id))


@router.post("/hospitals", response_model=HospitalOut, status_code=201)
def create_hospital(
    payload: HospitalCreate,
    current_user: User = Depends(require_role("hospital_staff", "admin")),
    db: Session = Depends(get_db),
):
    """Creates a hospital in pending verification — never auto-verified."""
    hospital = Hospital(
        name=payload.name,
        slug=_slug(payload.name, db),
        is_verified=False,
        verification_status="pending",
        address=payload.address,
        city=payload.city,
        lat=payload.lat,
        lng=payload.lng,
        phone=payload.phone,
        emergency_phone=payload.emergency_phone,
        departments=payload.departments,
        services=payload.services,
        has_blood_bank=payload.has_blood_bank,
        hours=payload.hours,
        is_demo=False,
    )
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    if current_user.role == "hospital_staff":
        db.add(
            HospitalStaff(
                hospital_id=hospital.id,
                user_id=current_user.id,
                role_in_hospital="staff",
                is_authorized=True,
            )
        )
        db.commit()
    return _hospital_out(hospital)


@router.put("/hospitals/{hospital_id}", response_model=HospitalOut)
def update_hospital(
    hospital_id: int,
    payload: HospitalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    hospital = _hospital_or_404(db, hospital_id)
    _require_staff_or_admin(db, hospital_id, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(hospital, field, value)
    hospital.last_updated_at = _now()
    db.commit()
    db.refresh(hospital)
    return _hospital_out(hospital)


@router.post("/hospitals/{hospital_id}/verify", response_model=HospitalOut)
def verify_hospital(
    hospital_id: int,
    payload: HospitalVerifyRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Admin only. Sets the verification state and records the doc review."""
    hospital = _hospital_or_404(db, hospital_id)
    verified = payload.verification_status == "verified"
    hospital.verification_status = payload.verification_status
    hospital.is_verified = verified
    hospital.last_updated_at = _now()
    doc = (
        db.query(HospitalVerificationDocument)
        .filter(HospitalVerificationDocument.hospital_id == hospital_id)
        .order_by(HospitalVerificationDocument.id.desc())
        .first()
    )
    if doc is None:
        doc = HospitalVerificationDocument(
            hospital_id=hospital_id,
            doc_type=payload.doc_type or "verification",
            file_url=None,
        )
        db.add(doc)
    doc.status = "approved" if verified else "rejected"
    doc.reviewed_by = current_user.id
    doc.reviewed_at = _now()
    db.commit()
    db.refresh(hospital)
    return _hospital_out(hospital)


# ---------------------------------------------------------------- inventory
@router.get("/hospitals/{hospital_id}/inventory", response_model=InventoryOut)
def get_inventory(hospital_id: int, db: Session = Depends(get_db)):
    _hospital_or_404(db, hospital_id)
    return _inventory_out(db, hospital_id)


@router.put("/hospitals/{hospital_id}/inventory", response_model=InventoryOut)
def update_inventory(
    hospital_id: int,
    payload: InventoryUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Staff/admin of this hospital (or admin). Stores ONLY what staff
    submits — never invents stock. Sets status + verified_at=now and writes
    an InventoryUpdateLog row per changed line."""
    hospital = _hospital_or_404(db, hospital_id)
    _require_staff_or_admin(db, hospital_id, current_user)
    now = _now()
    for item in payload.blood:
        row = (
            db.query(BloodInventory)
            .filter(
                BloodInventory.hospital_id == hospital_id,
                BloodInventory.blood_group == item.blood_group,
            )
            .first()
        )
        old = (
            {"units_available": row.units_available, "status": row.status}
            if row
            else None
        )
        status = item.status or ("available" if item.units_available > 0 else "unavailable")
        if row is None:
            row = BloodInventory(hospital_id=hospital_id, blood_group=item.blood_group)
            db.add(row)
            db.flush()  # assign row.id before logging it
        row.units_available = item.units_available
        row.status = status
        row.verified_at = now
        row.updated_by = current_user.id
        db.add(
            InventoryUpdateLog(
                hospital_id=hospital_id,
                updated_by=current_user.id,
                entity_type="blood",
                entity_id=row.id,
                old_value=old,
                new_value={"units_available": item.units_available, "status": status},
            )
        )
    for item in payload.supplies:
        row = (
            db.query(MedicalSupplyInventory)
            .filter(
                MedicalSupplyInventory.hospital_id == hospital_id,
                MedicalSupplyInventory.item_name == item.item_name,
            )
            .first()
        )
        old = {"quantity": row.quantity, "status": row.status} if row else None
        status = item.status or ("available" if item.quantity > 0 else "unavailable")
        if row is None:
            row = MedicalSupplyInventory(
                hospital_id=hospital_id,
                item_name=item.item_name,
                category=item.category,
            )
            db.add(row)
            db.flush()  # assign row.id before logging it
        row.category = item.category
        row.quantity = item.quantity
        row.status = status
        row.verified_at = now
        row.updated_by = current_user.id
        db.add(
            InventoryUpdateLog(
                hospital_id=hospital_id,
                updated_by=current_user.id,
                entity_type="supply",
                entity_id=row.id,
                old_value=old,
                new_value={"quantity": item.quantity, "status": status},
            )
        )
    hospital.last_updated_at = now
    db.commit()
    return _inventory_out(db, hospital_id)


# ---------------------------------------------------------------- staff
@router.get("/hospitals/{hospital_id}/staff", response_model=list[HospitalStaffOut])
def list_staff(
    hospital_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _hospital_or_404(db, hospital_id)
    rows = (
        db.query(HospitalStaff)
        .filter(HospitalStaff.hospital_id == hospital_id)
        .all()
    )
    out = []
    for row in rows:
        user = db.query(User).filter(User.id == row.user_id).first()
        out.append(
            HospitalStaffOut(
                id=row.id,
                hospital_id=row.hospital_id,
                user_id=row.user_id,
                user_name=user.name if user else None,
                role_in_hospital=row.role_in_hospital,
                is_authorized=bool(row.is_authorized),
            )
        )
    return out


@router.post("/hospitals/{hospital_id}/staff", response_model=HospitalStaffOut, status_code=201)
def add_staff(
    hospital_id: int,
    payload: HospitalStaffAdd,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    _hospital_or_404(db, hospital_id)
    user = db.query(User).filter(User.id == payload.user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    existing = (
        db.query(HospitalStaff)
        .filter(
            HospitalStaff.hospital_id == hospital_id,
            HospitalStaff.user_id == payload.user_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User is already staff of this hospital")
    row = HospitalStaff(
        hospital_id=hospital_id,
        user_id=payload.user_id,
        role_in_hospital=payload.role_in_hospital,
        is_authorized=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return HospitalStaffOut(
        id=row.id,
        hospital_id=row.hospital_id,
        user_id=row.user_id,
        user_name=user.name,
        role_in_hospital=row.role_in_hospital,
        is_authorized=True,
    )


@router.get("/hospitals/{hospital_id}/requests", response_model=list[dict])
def hospital_blood_requests(
    hospital_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Blood requests naming this hospital; staff of the hospital or admin."""
    _hospital_or_404(db, hospital_id)
    _require_staff_or_admin(db, hospital_id, current_user)
    rows = (
        db.query(BloodDonationRequest)
        .filter(BloodDonationRequest.hospital_id == hospital_id)
        .order_by(BloodDonationRequest.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "requester_id": r.requester_id,
            "patient_ref": r.patient_ref,
            "blood_group": r.blood_group,
            "units": r.units,
            "hospital_name": r.hospital_name,
            "city": r.city,
            "required_at": r.required_at,
            "urgency": r.urgency,
            "contact_person": r.contact_person,
            "contact_phone": r.contact_phone,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


# ---------------------------------------------------------------- emergency
def _emergency_out(row: EmergencyAssistanceRequest, viewer: User | None) -> EmergencyOut:
    show_phone = bool(
        viewer
        and (
            viewer.id == row.requester_id
            or viewer.is_admin
            or viewer.role in ("admin", "moderator", "hospital_staff")
        )
    )
    return EmergencyOut(
        id=row.id,
        requester_id=row.requester_id,
        emergency_type=row.emergency_type,
        patient_location=row.patient_location,
        lat=row.lat,
        lng=row.lng,
        hospital_id=row.hospital_id,
        hospital_name=row.hospital_name,
        blood_group=row.blood_group,
        units=row.units,
        supply_needed=row.supply_needed,
        contact_person=row.contact_person if show_phone else None,
        contact_phone=row.contact_phone if show_phone else None,
        urgency=row.urgency,
        status=row.status,
        instructions=row.instructions,
        created_at=row.created_at,
        notice=EMERGENCY_NOTICE,
    )


@router.post("/emergency", response_model=EmergencyOut, status_code=201)
def create_emergency(
    payload: EmergencyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = EmergencyAssistanceRequest(
        requester_id=current_user.id,
        emergency_type=payload.emergency_type,
        patient_location=payload.patient_location,
        lat=payload.lat,
        lng=payload.lng,
        hospital_id=payload.hospital_id,
        hospital_name=payload.hospital_name,
        blood_group=payload.blood_group,
        units=payload.units,
        supply_needed=payload.supply_needed,
        contact_person=payload.contact_person,
        contact_phone=payload.contact_phone,
        urgency=payload.urgency,
        status="open",
        instructions=payload.instructions,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _emergency_out(row, current_user)


@router.get("/emergency", response_model=list[EmergencyOut])
def list_emergencies(
    status: str | None = None,
    city: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(EmergencyAssistanceRequest)
    if status:
        query = query.filter(EmergencyAssistanceRequest.status == status)
    if city:
        query = query.filter(EmergencyAssistanceRequest.patient_location.ilike(f"%{city}%"))
    rows = query.order_by(EmergencyAssistanceRequest.created_at.desc()).all()
    return [_emergency_out(r, current_user) for r in rows]


@router.get("/emergency/{emergency_id}", response_model=EmergencyOut)
def get_emergency(
    emergency_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmergencyAssistanceRequest)
        .filter(EmergencyAssistanceRequest.id == emergency_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Emergency request not found")
    return _emergency_out(row, current_user)


@router.put("/emergency/{emergency_id}/status", response_model=EmergencyOut)
def update_emergency_status(
    emergency_id: int,
    payload: EmergencyStatusUpdate,
    current_user: User = Depends(require_role("hospital_staff", "admin")),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmergencyAssistanceRequest)
        .filter(EmergencyAssistanceRequest.id == emergency_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Emergency request not found")
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return _emergency_out(row, current_user)


# ------------------------------------------- emergency contacts + profile (Phase 1)
# The user's own contacts (max 3) and saved emergency profile. Contact
# numbers are private to the owner — they are never listed publicly and
# are only shown to the owner (and, in a real emergency flow, to staff
# the owner contacts). Consent is required before the profile is stored.
MAX_EMERGENCY_CONTACTS = 3


def _contact_out(c: EmergencyContact) -> EmergencyContactOut:
    return EmergencyContactOut(
        id=c.id,
        user_id=c.user_id,
        name=c.name,
        phone=c.phone,
        relation=c.relation,
        is_whatsapp=c.is_whatsapp,
    )


@router.get("/emergency-contacts", response_model=list[EmergencyContactOut])
def list_emergency_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.created_at.asc())
        .all()
    )
    return [_contact_out(c) for c in rows]


@router.post(
    "/emergency-contacts",
    response_model=EmergencyContactOut,
    status_code=201,
    dependencies=[Depends(rate_limit("emergency_contact", 10, 3600))],
)
def add_emergency_contact(
    payload: EmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .count()
    )
    if count >= MAX_EMERGENCY_CONTACTS:
        raise HTTPException(
            status_code=409,
            detail=f"Up to {MAX_EMERGENCY_CONTACTS} emergency contacts are supported",
        )
    row = EmergencyContact(
        user_id=current_user.id,
        name=payload.name,
        phone=payload.phone,
        relation=payload.relation,
        is_whatsapp=payload.is_whatsapp,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "emergency_contact_created", "emergency_contact", row.id, {})
    db.commit()
    return _contact_out(row)


@router.put("/emergency-contacts/{contact_id}", response_model=EmergencyContactOut)
def update_emergency_contact(
    contact_id: int,
    payload: EmergencyContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    if payload.name is not None:
        row.name = payload.name
    if payload.phone is not None:
        row.phone = payload.phone
    if payload.relation is not None:
        row.relation = payload.relation
    if payload.is_whatsapp is not None:
        row.is_whatsapp = payload.is_whatsapp
    db.commit()
    db.refresh(row)
    return _contact_out(row)


@router.delete("/emergency-contacts/{contact_id}", status_code=204)
def delete_emergency_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    db.delete(row)
    db.commit()
    return None


@router.get("/emergency-profile", response_model=EmergencyProfileOut)
def get_emergency_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmergencyProfile)
        .filter(EmergencyProfile.user_id == current_user.id)
        .first()
    )
    if row is None:
        return EmergencyProfileOut(user_id=current_user.id)
    return EmergencyProfileOut(
        user_id=row.user_id,
        full_name=row.full_name,
        blood_group=row.blood_group,
        allergies=row.allergies,
        medications=row.medications,
        preferred_hospital=row.preferred_hospital,
        notes=row.notes,
        consent_given=row.consent_given,
        consent_at=row.consent_at,
    )


@router.put("/emergency-profile", response_model=EmergencyProfileOut)
def save_emergency_profile(
    payload: EmergencyProfileUpsert,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save the caller's emergency profile. Explicit consent is required
    every time the profile is (re)saved — without it, nothing is stored."""
    if not payload.consent_given:
        raise HTTPException(
            status_code=400,
            detail="Consent is required to save an emergency profile",
        )
    row = (
        db.query(EmergencyProfile)
        .filter(EmergencyProfile.user_id == current_user.id)
        .first()
    )
    if row is None:
        row = EmergencyProfile(user_id=current_user.id)
        db.add(row)
    if payload.full_name is not None:
        row.full_name = payload.full_name
    if payload.blood_group is not None:
        row.blood_group = payload.blood_group
    if payload.allergies is not None:
        row.allergies = payload.allergies
    if payload.medications is not None:
        row.medications = payload.medications
    if payload.preferred_hospital is not None:
        row.preferred_hospital = payload.preferred_hospital
    if payload.notes is not None:
        row.notes = payload.notes
    if not row.consent_given:
        row.consent_at = _now()
    row.consent_given = True
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "emergency_profile_saved", "emergency_profile", row.user_id, {})
    db.commit()
    return EmergencyProfileOut(
        user_id=row.user_id,
        full_name=row.full_name,
        blood_group=row.blood_group,
        allergies=row.allergies,
        medications=row.medications,
        preferred_hospital=row.preferred_hospital,
        notes=row.notes,
        consent_given=row.consent_given,
        consent_at=row.consent_at,
    )
