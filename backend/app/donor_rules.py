"""Donor eligibility rules (Phase 1).

One place decides whether a donor can be matched / notified / shown:
- the donor's own availability toggle must be "available",
- they must consent to requests,
- and the safe interval since their last donation must have passed.

The safe interval is 90 days (3 months) — the same rule the app's own
donor eligibility checklist publishes ("At least 3 months since your
last whole-blood donation"). It is a guide, not medical clearance; the
hospital blood bank makes the final decision.
"""
from datetime import datetime, timedelta, timezone

SAFE_DONATION_INTERVAL_DAYS = 90


def _naive_utc(when: datetime | None) -> datetime | None:
    if when is None:
        return None
    if when.tzinfo is not None:
        return when.astimezone(timezone.utc).replace(tzinfo=None)
    return when


def available_from(profile) -> datetime | None:
    """When this donor may donate again, or None if already eligible
    on the interval rule (no recorded donation). Naive UTC."""
    last = _naive_utc(getattr(profile, "last_donation_date", None))
    if last is None:
        return None
    return last + timedelta(days=SAFE_DONATION_INTERVAL_DAYS)


def is_eligible(profile, now: datetime | None = None) -> bool:
    """True when the donor may be matched, notified, or listed."""
    if profile is None:
        return False
    if not getattr(profile, "is_active", True):
        return False
    if getattr(profile, "availability_status", "available") != "available":
        return False
    if not getattr(profile, "consent_to_requests", True):
        return False
    soonest = available_from(profile)
    if soonest is None:
        return True
    ref = _naive_utc(now) or datetime.now(timezone.utc).replace(tzinfo=None)
    return ref >= soonest


def waiting_reason(profile, now: datetime | None = None) -> str | None:
    """Human-readable reason the donor is currently hidden, or None."""
    if profile is None:
        return "no donor profile"
    if not getattr(profile, "is_active", True):
        return "profile inactive"
    if getattr(profile, "availability_status", "available") != "available":
        return "marked unavailable"
    if not getattr(profile, "consent_to_requests", True):
        return "no consent to requests"
    soonest = available_from(profile)
    if soonest is not None:
        ref = _naive_utc(now) or datetime.now(timezone.utc).replace(tzinfo=None)
        if ref < soonest:
            return f"last donation too recent (eligible from {soonest.date().isoformat()})"
    return None


# ---------------------------------------------------------------------------
# Donor recognition (Phase 3) — thank-you badges from the lifetime count
# of logged donations. Badges are markers of thanks, never targets: the
# thresholds are low and flat (1 / 3 / 5 / 10), and nothing here — in the
# API or the UI — ever encourages donating before the 90-day safe
# interval. A donor with 0 logged donations has no badges.
# ---------------------------------------------------------------------------
BADGE_THRESHOLDS = (
    (1, "first_donation"),
    (3, "regular_donor"),
    (5, "lifesaver"),
    (10, "champion"),
)


def badges_for_count(count: int) -> list[str]:
    """Badge ids earned at this lifetime donation count."""
    return [badge for threshold, badge in BADGE_THRESHOLDS if count >= threshold]


def donor_badges(db, donor_user_id: int) -> dict:
    """Donation count + badges for one donor (by user id), plus the
    eligibility state from the same rules the search uses."""
    from app.models import BloodDonorProfile, DonationLog

    count = (
        db.query(DonationLog)
        .filter(DonationLog.donor_id == donor_user_id)
        .count()
    )
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == donor_user_id)
        .first()
    )
    return {
        "donation_count": count,
        "badges": badges_for_count(count),
        "eligible": bool(profile and is_eligible(profile)),
        "available_from": available_from(profile) if profile else None,
    }
