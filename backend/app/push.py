"""Web Push delivery (Phase 3).

Browser push subscriptions are stored in push_subscriptions; delivery uses
pywebpush with the server's VAPID keys. The keys come ONLY from the
environment — nothing is committed to the repo:

    LIFELINK_VAPID_PUBLIC_KEY   (base64url public key; also sent to the
                                 browser so it can subscribe)
    LIFELINK_VAPID_PRIVATE_KEY  (never leaves the server)
    LIFELINK_VAPID_CONTACT      (e.g. mailto:admin@example.org)

Generate a pair with: python -m py_vapid --gen
(or: from py_vapid import Vapid; v = Vapid(); v.generate_keys()).

If the keys are not configured, every function here reports that honestly
(vapid_configured() is False, send_push returns sent=0 with
reason="vapid_not_configured") — the app never pretends a push was
delivered. In-app notifications (the existing /api/notifications flow)
always work; web push is an additional channel, not a replacement.
"""
import os

from sqlalchemy.orm import Session

from app.models import PushSubscription

PUBLIC_KEY = os.environ.get("LIFELINK_VAPID_PUBLIC_KEY", "").strip()
PRIVATE_KEY = os.environ.get("LIFELINK_VAPID_PRIVATE_KEY", "").strip()
CONTACT = os.environ.get("LIFELINK_VAPID_CONTACT", "mailto:admin@lifelink.demo")


def vapid_configured() -> bool:
    """True only when both VAPID keys are present."""
    return bool(PUBLIC_KEY and PRIVATE_KEY)


def public_key() -> str | None:
    return PUBLIC_KEY or None


def send_push_to_user(
    db: Session, user_id: int, title: str, body: str, link: str | None = None
) -> dict:
    """Send a push notification to every subscription of one user.

    Returns {"sent": n, "failed": m, "reason": ...}. Stale subscriptions
    (endpoint gone: 404/410 from the push service) are deleted so they
    stop being retried. If VAPID is not configured, nothing is attempted
    and reason is "vapid_not_configured".
    """
    if not vapid_configured():
        return {"sent": 0, "failed": 0, "reason": "vapid_not_configured"}
    from pywebpush import WebPushException, webpush

    subs = db.query(PushSubscription).filter(PushSubscription.user_id == user_id).all()
    if not subs:
        return {"sent": 0, "failed": 0, "reason": "no_subscriptions"}
    import json

    payload = json.dumps({"title": title, "body": body, "url": link or "/"})
    sent = 0
    failed = 0
    for sub in subs:
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=payload,
                vapid_private_key=PRIVATE_KEY,
                vapid_claims={"sub": CONTACT},
            )
            sent += 1
        except WebPushException as exc:
            failed += 1
            # 404/410 = the subscription is gone (browser uninstalled /
            # permission revoked): delete it so it is never retried.
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (404, 410):
                db.delete(sub)
        except Exception:
            failed += 1
    if failed:
        db.commit()
    return {"sent": sent, "failed": failed, "reason": "ok" if sent else "all_failed"}
