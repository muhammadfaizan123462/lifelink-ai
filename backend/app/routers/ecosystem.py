"""Ecosystem module (Phase 2): doctors + appointments, pharmacy / lab /
ambulance directories, vitals + reminders, family profiles, education
library, help requests, caregivers.

Guardrails (same as Phase 1): no diagnosis, treatment plan, dosage or
medicine recommendation anywhere; no live bed / ICU / blood-stock /
ambulance-availability claims; no organ matching or prices; no public
phone numbers for donors or caregivers (contact goes through the app);
directory entries are admin-curated and labelled demo where they are
demo data. Appointment "requests" are requests, never guaranteed bookings.
"""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import (
    AmbulanceProvider,
    AppointmentRequest,
    Caregiver,
    Doctor,
    EducationArticle,
    FamilyMember,
    HealthReminder,
    HelpRequest,
    Hospital,
    HospitalStaff,
    Lab,
    MedicineInfo,
    Pharmacy,
    User,
    VitalReading,
)
from app.notify import log_audit, notify
from app.rate_limit import rate_limit
from app.schemas import (
    AmbulanceCreate,
    AmbulanceOut,
    AppointmentCreate,
    AppointmentDecide,
    AppointmentOut,
    CaregiverCreate,
    CaregiverOut,
    DoctorCreate,
    DoctorOut,
    EducationArticleCreate,
    EducationArticleOut,
    FamilyMemberCreate,
    FamilyMemberOut,
    HelpRequestCreate,
    HelpRequestOut,
    LabCreate,
    LabOut,
    MedicineInfoOut,
    PharmacyCreate,
    PharmacyOut,
    ReminderCreate,
    ReminderOut,
    VitalCreate,
    VitalOut,
)

router = APIRouter(prefix="/eco", tags=["ecosystem"])

admin_only = require_role("admin")

# Phone numbers must never appear in public help-request text — contact
# goes through the app. A Pakistani mobile (03XX-XXXXXXX / 03XXXXXXXXX)
# or an 11-digit run is rejected.
_PHONE_RE = re.compile(r"(?:03\d{2}[- ]?\d{7}|\b\d{11}\b)")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _has_phone(text: str | None) -> bool:
    return bool(text) and bool(_PHONE_RE.search(text))


# ---------------------------------------------------------------------------
# Doctors + appointments
# ---------------------------------------------------------------------------


def _doctor_out(db: Session, d: Doctor) -> DoctorOut:
    hospital = (
        db.query(Hospital).filter(Hospital.id == d.hospital_id).first()
        if d.hospital_id
        else None
    )
    return DoctorOut(
        id=d.id,
        name=d.name,
        specialty=d.specialty,
        qualifications=d.qualifications,
        hospital_id=d.hospital_id,
        hospital_name=hospital.name if hospital else None,
        city=d.city,
        phone=d.phone,
        days=d.days,
        hours=d.hours,
        is_verified=d.is_verified,
        is_demo=d.is_demo,
        created_at=d.created_at,
    )


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(
    specialty: str | None = None,
    city: str | None = None,
    hospital_id: int | None = None,
    verified: bool | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Doctor)
    if specialty:
        query = query.filter(Doctor.specialty.ilike(f"%{specialty}%"))
    if city:
        query = query.filter(Doctor.city.ilike(f"%{city}%"))
    if hospital_id is not None:
        query = query.filter(Doctor.hospital_id == hospital_id)
    if verified is not None:
        query = query.filter(Doctor.is_verified.is_(verified))
    return [_doctor_out(db, d) for d in query.order_by(Doctor.name.asc()).all()]


@router.get("/doctors/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)):
    d = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if d is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return _doctor_out(db, d)


@router.post("/doctors", response_model=DoctorOut, status_code=201)
def create_doctor(
    payload: DoctorCreate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    if payload.hospital_id is not None:
        hospital = db.query(Hospital).filter(Hospital.id == payload.hospital_id).first()
        if hospital is None:
            raise HTTPException(status_code=404, detail="Hospital not found")
    row = Doctor(
        name=payload.name,
        specialty=payload.specialty,
        qualifications=payload.qualifications,
        hospital_id=payload.hospital_id,
        city=payload.city,
        phone=payload.phone,
        days=payload.days,
        hours=payload.hours,
        is_verified=payload.is_verified,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "doctor_created", "doctor", row.id, {"name": row.name})
    db.commit()
    return _doctor_out(db, row)


def _appointment_out(db: Session, a: AppointmentRequest) -> AppointmentOut:
    doctor = db.query(Doctor).filter(Doctor.id == a.doctor_id).first()
    hospital = (
        db.query(Hospital).filter(Hospital.id == doctor.hospital_id).first()
        if doctor and doctor.hospital_id
        else None
    )
    user = db.query(User).filter(User.id == a.user_id).first()
    return AppointmentOut(
        id=a.id,
        doctor_id=a.doctor_id,
        doctor_name=doctor.name if doctor else None,
        doctor_specialty=doctor.specialty if doctor else None,
        hospital_name=hospital.name if hospital else None,
        user_id=a.user_id,
        user_name=user.name if user else None,
        preferred_date=a.preferred_date,
        preferred_time=a.preferred_time,
        reason=a.reason,
        status=a.status,
        note=a.note,
        created_at=a.created_at,
    )


@router.post(
    "/appointments",
    response_model=AppointmentOut,
    status_code=201,
    dependencies=[Depends(rate_limit("appointment_request", 10, 3600))],
)
def create_appointment(
    payload: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doctor = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    if payload.preferred_date:
        try:
            datetime.strptime(payload.preferred_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=400, detail="preferred_date must be YYYY-MM-DD"
            )
    # One pending request per patient per doctor — no duplicate spam.
    existing = (
        db.query(AppointmentRequest)
        .filter(
            AppointmentRequest.doctor_id == payload.doctor_id,
            AppointmentRequest.user_id == current_user.id,
            AppointmentRequest.status == "pending",
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="You already have a pending appointment request with this doctor",
        )
    row = AppointmentRequest(
        doctor_id=payload.doctor_id,
        user_id=current_user.id,
        preferred_date=payload.preferred_date,
        preferred_time=payload.preferred_time,
        reason=payload.reason,
        status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(
        db, current_user.id, "appointment_requested", "appointment_request",
        row.id, {"doctor_id": payload.doctor_id},
    )
    db.commit()
    return _appointment_out(db, row)


@router.get("/appointments/mine", response_model=list[AppointmentOut])
def my_appointments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AppointmentRequest)
        .filter(AppointmentRequest.user_id == current_user.id)
        .order_by(AppointmentRequest.created_at.desc())
        .all()
    )
    return [_appointment_out(db, r) for r in rows]


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(AppointmentRequest).filter(AppointmentRequest.id == appointment_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Appointment request not found")
    if row.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="This appointment request is not yours")
    if row.status not in ("pending", "confirmed"):
        raise HTTPException(status_code=400, detail=f"Request is {row.status}")
    row.status = "cancelled"
    db.commit()
    db.refresh(row)
    return _appointment_out(db, row)


def _is_staff_of_hospital(db: Session, user_id: int, hospital_id: int | None) -> bool:
    if hospital_id is None:
        return False
    return (
        db.query(HospitalStaff)
        .filter(
            HospitalStaff.hospital_id == hospital_id,
            HospitalStaff.user_id == user_id,
        )
        .first()
        is not None
    )


@router.post("/appointments/{appointment_id}/decide", response_model=AppointmentOut)
def decide_appointment(
    appointment_id: int,
    payload: AppointmentDecide,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(AppointmentRequest).filter(AppointmentRequest.id == appointment_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Appointment request not found")
    doctor = db.query(Doctor).filter(Doctor.id == row.doctor_id).first()
    hospital_id = doctor.hospital_id if doctor else None
    if not current_user.is_admin and not _is_staff_of_hospital(db, current_user.id, hospital_id):
        raise HTTPException(
            status_code=403,
            detail="Only an admin or staff of the doctor's hospital can decide",
        )
    if row.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is {row.status}")
    row.status = payload.decision
    row.note = payload.note
    row.decided_by = current_user.id
    db.commit()
    db.refresh(row)
    notify(
        db, row.user_id, "appointment_update",
        f"Your appointment request was {payload.decision}",
        (f"Dr. {doctor.name}: " if doctor else "")
        + (payload.note or "An admin reviewed your appointment request."),
        link="/appointments",
    )
    log_audit(
        db, current_user.id, f"appointment_{payload.decision}",
        "appointment_request", row.id, {},
    )
    db.commit()
    return _appointment_out(db, row)


# ---------------------------------------------------------------------------
# Pharmacy + medicine info (directory only — no stock, no prices, no sale)
# ---------------------------------------------------------------------------


@router.get("/pharmacies", response_model=list[PharmacyOut])
def list_pharmacies(
    city: str | None = None,
    q: str | None = None,
    is_24h: bool | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Pharmacy)
    if city:
        query = query.filter(Pharmacy.city.ilike(f"%{city}%"))
    if q:
        query = query.filter(Pharmacy.name.ilike(f"%{q}%"))
    if is_24h is not None:
        query = query.filter(Pharmacy.is_24h.is_(is_24h))
    return [PharmacyOut.model_validate(p) for p in query.order_by(Pharmacy.name.asc()).all()]


@router.post("/pharmacies", response_model=PharmacyOut, status_code=201)
def create_pharmacy(
    payload: PharmacyCreate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    row = Pharmacy(
        name=payload.name, city=payload.city, address=payload.address,
        phone=payload.phone, hours=payload.hours, is_24h=payload.is_24h,
        services=payload.services or [], is_verified=payload.is_verified,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "pharmacy_created", "pharmacy", row.id, {"name": row.name})
    db.commit()
    return PharmacyOut.model_validate(row)


@router.get("/medicines", response_model=list[MedicineInfoOut])
def list_medicines(
    q: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(MedicineInfo)
    if q:
        query = query.filter(MedicineInfo.name.ilike(f"%{q}%"))
    if category:
        query = query.filter(MedicineInfo.category.ilike(f"%{category}%"))
    return [
        MedicineInfoOut.model_validate(m)
        for m in query.order_by(MedicineInfo.name.asc()).all()
    ]


# ---------------------------------------------------------------------------
# Diagnostic labs + ambulance / transport (directories only)
# ---------------------------------------------------------------------------


@router.get("/labs", response_model=list[LabOut])
def list_labs(
    city: str | None = None,
    test: str | None = None,
    home_sampling: bool | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Lab)
    if city:
        query = query.filter(Lab.city.ilike(f"%{city}%"))
    if home_sampling is not None:
        query = query.filter(Lab.home_sampling.is_(home_sampling))
    rows = query.order_by(Lab.name.asc()).all()
    if test:
        # tests is a JSON list — filter in Python (SQLite JSON LIKE is
        # unreliable across backends).
        needle = test.strip().lower()
        rows = [
            r for r in rows
            if any(needle in str(t).lower() for t in (r.tests or []))
        ]
    return [LabOut.model_validate(r) for r in rows]


@router.post("/labs", response_model=LabOut, status_code=201)
def create_lab(
    payload: LabCreate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    row = Lab(
        name=payload.name, city=payload.city, address=payload.address,
        phone=payload.phone, hours=payload.hours,
        home_sampling=payload.home_sampling, tests=payload.tests or [],
        is_verified=payload.is_verified, is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "lab_created", "lab", row.id, {"name": row.name})
    db.commit()
    return LabOut.model_validate(row)


@router.get("/ambulance", response_model=list[AmbulanceOut])
def list_ambulance(
    city: str | None = None,
    provider_type: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(AmbulanceProvider)
    if city:
        query = query.filter(AmbulanceProvider.city.ilike(f"%{city}%"))
    if provider_type:
        query = query.filter(AmbulanceProvider.provider_type == provider_type)
    return [
        AmbulanceOut.model_validate(r)
        for r in query.order_by(AmbulanceProvider.name.asc()).all()
    ]


@router.post("/ambulance", response_model=AmbulanceOut, status_code=201)
def create_ambulance(
    payload: AmbulanceCreate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    row = AmbulanceProvider(
        name=payload.name, city=payload.city, phone=payload.phone,
        areas=payload.areas or [], provider_type=payload.provider_type,
        is_verified=payload.is_verified, is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "ambulance_created", "ambulance_provider", row.id, {"name": row.name})
    db.commit()
    return AmbulanceOut.model_validate(row)


# ---------------------------------------------------------------------------
# Vitals + reminders (user-entered only; never interpreted as a diagnosis)
# ---------------------------------------------------------------------------


def _member_name(db: Session, member_id: int | None) -> str | None:
    if member_id is None:
        return None
    m = db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
    return m.name if m else None


def _own_member_or_404(db: Session, user_id: int, member_id: int | None) -> None:
    """A member_id must belong to the caller's own family."""
    if member_id is None:
        return
    m = db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
    if m is None:
        raise HTTPException(status_code=404, detail="Family member not found")
    if m.user_id != user_id:
        raise HTTPException(status_code=403, detail="This family member is not yours")


def _vital_out(db: Session, v: VitalReading) -> VitalOut:
    return VitalOut(
        id=v.id, user_id=v.user_id, member_id=v.member_id,
        member_name=_member_name(db, v.member_id), kind=v.kind,
        systolic=v.systolic, diastolic=v.diastolic, value=v.value,
        unit=v.unit, recorded_at=v.recorded_at, notes=v.notes,
        created_at=v.created_at,
    )


@router.get("/vitals", response_model=list[VitalOut])
def list_vitals(
    member_id: int | None = None,
    kind: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _own_member_or_404(db, current_user.id, member_id)
    query = db.query(VitalReading).filter(VitalReading.user_id == current_user.id)
    if member_id is not None:
        query = query.filter(VitalReading.member_id == member_id)
    else:
        # No member filter: the holder's own readings only (member readings
        # stay under their member, so a list never mixes people silently).
        query = query.filter(VitalReading.member_id.is_(None))
    if kind:
        query = query.filter(VitalReading.kind == kind)
    rows = query.order_by(VitalReading.recorded_at.desc()).all()
    return [_vital_out(db, r) for r in rows]


@router.post("/vitals", response_model=VitalOut, status_code=201)
def add_vital(
    payload: VitalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _own_member_or_404(db, current_user.id, payload.member_id)
    if payload.kind == "bp":
        if payload.systolic is None or payload.diastolic is None:
            raise HTTPException(
                status_code=400,
                detail="Blood pressure needs both systolic and diastolic values",
            )
    else:
        if payload.value is None:
            raise HTTPException(
                status_code=400, detail="A value is required for this reading"
            )
    row = VitalReading(
        user_id=current_user.id,
        member_id=payload.member_id,
        kind=payload.kind,
        systolic=payload.systolic,
        diastolic=payload.diastolic,
        value=payload.value,
        unit=payload.unit,
        recorded_at=payload.recorded_at or _now(),
        notes=payload.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _vital_out(db, row)


@router.delete("/vitals/{vital_id}", status_code=204)
def delete_vital(
    vital_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(VitalReading).filter(VitalReading.id == vital_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Reading not found")
    if row.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="This reading is not yours")
    db.delete(row)
    db.commit()
    return None


def _reminder_out(db: Session, r: HealthReminder) -> ReminderOut:
    return ReminderOut(
        id=r.id, user_id=r.user_id, member_id=r.member_id,
        member_name=_member_name(db, r.member_id), kind=r.kind,
        title=r.title, remind_at=r.remind_at, repeat=r.repeat,
        is_done=r.is_done, created_at=r.created_at,
    )


@router.get("/reminders", response_model=list[ReminderOut])
def list_reminders(
    member_id: int | None = None,
    upcoming: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _own_member_or_404(db, current_user.id, member_id)
    query = db.query(HealthReminder).filter(HealthReminder.user_id == current_user.id)
    if member_id is not None:
        query = query.filter(HealthReminder.member_id == member_id)
    if upcoming:
        query = query.filter(HealthReminder.is_done.is_(False))
    rows = query.order_by(HealthReminder.remind_at.asc()).all()
    return [_reminder_out(db, r) for r in rows]


@router.post("/reminders", response_model=ReminderOut, status_code=201)
def add_reminder(
    payload: ReminderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _own_member_or_404(db, current_user.id, payload.member_id)
    row = HealthReminder(
        user_id=current_user.id,
        member_id=payload.member_id,
        kind=payload.kind,
        title=payload.title,
        remind_at=payload.remind_at,
        repeat=payload.repeat,
        is_done=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _reminder_out(db, row)


@router.post("/reminders/{reminder_id}/done", response_model=ReminderOut)
def mark_reminder_done(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(HealthReminder).filter(HealthReminder.id == reminder_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    if row.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="This reminder is not yours")
    row.is_done = True
    db.commit()
    db.refresh(row)
    return _reminder_out(db, row)


@router.delete("/reminders/{reminder_id}", status_code=204)
def delete_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(HealthReminder).filter(HealthReminder.id == reminder_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    if row.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="This reminder is not yours")
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Family health profiles (consent-gated, owner-only)
# ---------------------------------------------------------------------------


@router.get("/family", response_model=list[FamilyMemberOut])
def list_family(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FamilyMember)
        .filter(FamilyMember.user_id == current_user.id)
        .order_by(FamilyMember.created_at.asc())
        .all()
    )
    return [FamilyMemberOut.model_validate(r) for r in rows]


@router.post("/family", response_model=FamilyMemberOut, status_code=201)
def add_family_member(
    payload: FamilyMemberCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Same consent discipline as the emergency profile: no consent, no row.
    if not payload.consent_given:
        raise HTTPException(
            status_code=400,
            detail="The family member must consent to their data being stored",
        )
    count = (
        db.query(FamilyMember)
        .filter(FamilyMember.user_id == current_user.id)
        .count()
    )
    if count >= 10:
        raise HTTPException(status_code=400, detail="Maximum 10 family members")
    row = FamilyMember(
        user_id=current_user.id,
        name=payload.name,
        relation=payload.relation,
        birth_year=payload.birth_year,
        blood_group=payload.blood_group,
        notes=payload.notes,
        consent_given=True,
        consent_at=_now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "family_member_added", "family_member", row.id, {"name": row.name})
    db.commit()
    return FamilyMemberOut.model_validate(row)


def _own_family_or_404(db: Session, user_id: int, member_id: int) -> FamilyMember:
    m = db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
    if m is None:
        raise HTTPException(status_code=404, detail="Family member not found")
    if m.user_id != user_id:
        raise HTTPException(status_code=403, detail="This family member is not yours")
    return m


@router.put("/family/{member_id}", response_model=FamilyMemberOut)
def update_family_member(
    member_id: int,
    payload: FamilyMemberCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _own_family_or_404(db, current_user.id, member_id)
    row.name = payload.name
    row.relation = payload.relation
    row.birth_year = payload.birth_year
    row.blood_group = payload.blood_group
    row.notes = payload.notes
    db.commit()
    db.refresh(row)
    return FamilyMemberOut.model_validate(row)


@router.delete("/family/{member_id}", status_code=204)
def delete_family_member(
    member_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _own_family_or_404(db, current_user.id, member_id)
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Health education library (general information, never medical advice)
# ---------------------------------------------------------------------------


@router.get("/education", response_model=list[EducationArticleOut])
def list_education(
    category: str | None = None,
    q: str | None = None,
    language: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(EducationArticle)
    if category:
        query = query.filter(EducationArticle.category == category)
    if language:
        query = query.filter(EducationArticle.language == language)
    if q:
        query = query.filter(EducationArticle.title.ilike(f"%{q}%"))
    rows = query.order_by(EducationArticle.created_at.desc()).all()
    # List view: body omitted (it can be long); the detail endpoint has it.
    return [
        EducationArticleOut(
            id=r.id, title=r.title, category=r.category, summary=r.summary,
            body=None, language=r.language, reviewed=r.reviewed,
            is_demo=r.is_demo, created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/education/{article_id}", response_model=EducationArticleOut)
def get_education(article_id: int, db: Session = Depends(get_db)):
    r = db.query(EducationArticle).filter(EducationArticle.id == article_id).first()
    if r is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return EducationArticleOut.model_validate(r)


@router.post("/education", response_model=EducationArticleOut, status_code=201)
def create_education(
    payload: EducationArticleCreate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    row = EducationArticle(
        title=payload.title, category=payload.category,
        summary=payload.summary, body=payload.body,
        language=payload.language, reviewed=False, is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(db, current_user.id, "education_created", "education_article", row.id, {"title": row.title})
    db.commit()
    return EducationArticleOut.model_validate(row)


# ---------------------------------------------------------------------------
# Community help requests (moderated, no private info, contact via the app)
# ---------------------------------------------------------------------------


def _help_out(db: Session, h: HelpRequest) -> HelpRequestOut:
    user = db.query(User).filter(User.id == h.user_id).first()
    return HelpRequestOut(
        id=h.id, user_id=h.user_id, user_name=user.name if user else None,
        title=h.title, kind=h.kind, city=h.city, details=h.details,
        status=h.status, is_demo=h.is_demo, created_at=h.created_at,
    )


@router.get("/help-requests", response_model=list[HelpRequestOut])
def list_help_requests(
    kind: str | None = None,
    city: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(HelpRequest)
    if kind:
        query = query.filter(HelpRequest.kind == kind)
    if city:
        query = query.filter(HelpRequest.city.ilike(f"%{city}%"))
    if status:
        query = query.filter(HelpRequest.status == status)
    rows = query.order_by(HelpRequest.created_at.desc()).all()
    return [_help_out(db, r) for r in rows]


@router.post(
    "/help-requests",
    response_model=HelpRequestOut,
    status_code=201,
    dependencies=[Depends(rate_limit("help_request", 10, 3600))],
)
def create_help_request(
    payload: HelpRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if _has_phone(payload.title) or _has_phone(payload.details):
        raise HTTPException(
            status_code=400,
            detail="Do not share phone numbers in a help request — contact goes through the app",
        )
    row = HelpRequest(
        user_id=current_user.id,
        title=payload.title,
        kind=payload.kind,
        city=payload.city,
        details=payload.details,
        status="open",
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _help_out(db, row)


def _own_help_or_404(db: Session, user: User, help_id: int) -> HelpRequest:
    row = db.query(HelpRequest).filter(HelpRequest.id == help_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Help request not found")
    if row.user_id != user.id and not user.is_admin:
        raise HTTPException(
            status_code=403, detail="This help request is not yours"
        )
    return row


@router.post("/help-requests/{help_id}/fulfill", response_model=HelpRequestOut)
def fulfill_help_request(
    help_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _own_help_or_404(db, current_user, help_id)
    if row.status != "open":
        raise HTTPException(status_code=400, detail=f"Help request is {row.status}")
    row.status = "fulfilled"
    db.commit()
    db.refresh(row)
    return _help_out(db, row)


@router.post("/help-requests/{help_id}/cancel", response_model=HelpRequestOut)
def cancel_help_request(
    help_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _own_help_or_404(db, current_user, help_id)
    if row.status != "open":
        raise HTTPException(status_code=400, detail=f"Help request is {row.status}")
    row.status = "cancelled"
    db.commit()
    db.refresh(row)
    return _help_out(db, row)


# ---------------------------------------------------------------------------
# Caregivers (elderly / disability assistance; no phone numbers in listings)
# ---------------------------------------------------------------------------


@router.get("/caregivers", response_model=list[CaregiverOut])
def list_caregivers(
    city: str | None = None,
    skill: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Caregiver)
    if city:
        query = query.filter(Caregiver.city.ilike(f"%{city}%"))
    rows = query.order_by(Caregiver.name.asc()).all()
    if skill:
        needle = skill.strip().lower()
        rows = [
            r for r in rows
            if any(needle in str(s).lower() for s in (r.skills or []))
        ]
    return [CaregiverOut.model_validate(r) for r in rows]


@router.post("/caregivers", response_model=CaregiverOut, status_code=201)
def create_caregiver(
    payload: CaregiverCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Caregiver)
        .filter(Caregiver.user_id == current_user.id)
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="You already have a caregiver listing"
        )
    row = Caregiver(
        user_id=current_user.id,
        name=payload.name,
        city=payload.city,
        skills=payload.skills or [],
        availability=payload.availability,
        is_verified=False,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return CaregiverOut.model_validate(row)


@router.delete("/caregivers/{caregiver_id}", status_code=204)
def delete_caregiver(
    caregiver_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Caregiver).filter(Caregiver.id == caregiver_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Caregiver listing not found")
    if row.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="This listing is not yours")
    db.delete(row)
    db.commit()
    return None
