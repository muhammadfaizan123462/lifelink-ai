"""Shared helpers for Phase 1: notifications (preference-aware) and
audit logging.

Notification categories map to preference flags on
NotificationPreference; a notification whose category the user turned
off is never created. Unknown types default to the "blood_requests"
flag for request-type mail and to True for everything else.
"""
from sqlalchemy.orm import Session

from app.models import AuditLog, Notification, NotificationPreference

# notification type -> preference column
_TYPE_TO_PREF = {
    "blood_request": "donor_invitations",
    "blood_response": "blood_requests",
    "blood_request_update": "blood_requests",
    "blood_request_reminder": "reminders",
    "verification_update": "verification_updates",
    "community": "community",
    # Types NOT listed here are always delivered: account/trust notices
    # (trust_report, verification_request, report_update) are important
    # enough that a preference must not hide them from staff/reporters.
}


def _prefs_for(db: Session, user_id: int) -> NotificationPreference | None:
    return (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == user_id)
        .first()
    )


def wants_notification(db: Session, user_id: int, ntype: str) -> bool:
    """True when the user has not opted out of this notification kind."""
    pref_col = _TYPE_TO_PREF.get(ntype)
    if pref_col is None:
        return True
    prefs = _prefs_for(db, user_id)
    if prefs is None:
        return True  # all on by default
    return bool(getattr(prefs, pref_col, True))


def notify(
    db: Session,
    user_id: int,
    ntype: str,
    title: str,
    body: str | None = None,
    link: str | None = None,
) -> Notification | None:
    """Create a Notification row unless the user opted out of this kind.
    Returns the row, or None when suppressed by preferences."""
    if not wants_notification(db, user_id, ntype):
        return None
    row = Notification(
        user_id=user_id, type=ntype, title=title, body=body, link=link, is_read=False
    )
    db.add(row)
    return row


def log_audit(
    db: Session,
    actor_id: int | None,
    action: str,
    entity_type: str | None,
    entity_id: int | None,
    details: dict | None = None,
) -> AuditLog:
    row = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )
    db.add(row)
    return row
