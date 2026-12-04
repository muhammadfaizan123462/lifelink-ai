"""Notifications (in-app): list, mark read, mark all read.

The WebSocket at /ws/notifications pushes live; these REST endpoints back
the frontend Notifications page.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Notification, NotificationPreference, User
from app.schemas import (
    NotificationPreferencesOut,
    NotificationPreferencesUpdate,
)
router = APIRouter(prefix="/notifications", tags=["notifications"])


def _out(n: Notification) -> dict:
    return {
        "id": n.id,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


@router.get("", response_model=list[dict])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )
    return [_out(n) for n in rows]


@router.post("/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read.is_(False),
    ).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id,
    ).first()
    if n is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"ok": True, "id": n.id}


# ------------------------------------------------------- preferences (Phase 1)
def _prefs_out(p: NotificationPreference) -> NotificationPreferencesOut:
    return NotificationPreferencesOut(
        user_id=p.user_id,
        blood_requests=p.blood_requests,
        donor_invitations=p.donor_invitations,
        verification_updates=p.verification_updates,
        community=p.community,
        reminders=p.reminders,
        web_push=bool(getattr(p, "web_push", False)),
    )


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The caller's notification preferences (created with defaults on
    first read)."""
    prefs = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user.id)
        .first()
    )
    if prefs is None:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return _prefs_out(prefs)


@router.put("/preferences", response_model=NotificationPreferencesOut)
def update_preferences(
    payload: NotificationPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user.id)
        .first()
    )
    if prefs is None:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
    for field in (
        "blood_requests",
        "donor_invitations",
        "verification_updates",
        "community",
        "reminders",
        "web_push",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(prefs, field, value)
    db.commit()
    db.refresh(prefs)
    return _prefs_out(prefs)
