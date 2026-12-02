"""Organ module (base): organ donor interest registration.

Consent lives in the SEPARATE OrganConsent table (never on User).
This module does NOT match donors with recipients — GET /organ/institutions
returns demo referral institutions only, and /api/match/organ likewise.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import OrganConsent, User
from app.organ_info import ORGAN_INFO
from app.schemas import OrganConsentOut, OrganRegisterRequest

router = APIRouter(prefix="/organ", tags=["organ"])

INSTITUTIONS = [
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


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.post("/register-interest", response_model=OrganConsentOut, status_code=201)
def register_interest(
    payload: OrganRegisterRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record (or update) the caller's organ donation interest."""
    consent = (
        db.query(OrganConsent)
        .filter(OrganConsent.user_id == current_user.id)
        .first()
    )
    if consent is None:
        consent = OrganConsent(user_id=current_user.id)
        db.add(consent)
    consent.consent_status = payload.consent_status
    consent.donation_intent = payload.donation_intent
    consent.referred_institution = payload.institution
    consent.notes = payload.notes
    consent.consent_recorded_at = _now()
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/my-consent", response_model=OrganConsentOut)
def my_consent(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = (
        db.query(OrganConsent)
        .filter(OrganConsent.user_id == current_user.id)
        .first()
    )
    if consent is None:
        raise HTTPException(status_code=404, detail="No organ consent record found")
    return consent


@router.post("/withdraw-consent", response_model=OrganConsentOut)
def withdraw_consent(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = (
        db.query(OrganConsent)
        .filter(OrganConsent.user_id == current_user.id)
        .first()
    )
    if consent is None:
        raise HTTPException(status_code=404, detail="No organ consent record found")
    consent.consent_status = "withdrawn"
    consent.consent_recorded_at = _now()
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/info", response_model=dict)
def organ_info():
    """Verified organ-donation information for Pakistan (checked 2026-12-03).

    Plain facts with sources — the law, the transplant centres, which
    organs are abroad-only, free/sadqa donation, and deceased pledging.
    Referral information only; no money is ever involved.
    """
    return ORGAN_INFO


@router.get("/institutions", response_model=dict)
def institutions():
    """Authorised transplant institutions (demo referral list only)."""
    return {
        "institutions": INSTITUTIONS,
        "note": (
            "Demo referral list. Organ donation in Pakistan is arranged only "
            "through authorised transplant institutions — contact them directly. "
            "LifeLink AI does not match organ donors with recipients."
        ),
    }
