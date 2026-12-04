"""Intelligence (Phase 3): AI navigation assistant, personal health
timeline, admin analytics, web push, privacy centre, donor recognition.

The assistant is RULE-BASED first (see app/assistant_kb.py): keyword
intents over the app's own verified content, red-flag escalation to
1122/115, and a hard refusal for anything clinical (diagnosis, medicine,
dose). Those two safety paths never call an LLM. Only when the KB has
no matching intent — the message would otherwise get the generic
fallback — does match_assistant() call Gemini (see app/llm.py) as a
last-resort navigation helper, with a dose post-filter and a safe
fallback on any failure. It never gives medical advice.
"""
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import push as push_mod
from app.llm import ask_gemini, contains_dose
from app.assistant_kb import (
    CLINICAL_ANSWERS,
    CLINICAL_KEYWORDS,
    FALLBACK_ANSWERS,
    FALLBACK_LINKS,
    INTENTS,
    PASHTO_LETTERS,
    PASHTO_WORDS,
    RED_FLAG_ANSWERS,
    RED_FLAGS,
    ROMAN_MARKERS,
)
from app.auth import get_current_user, verify_password
from app.database import get_db
from app.donor_rules import badges_for_count, donor_badges
from app.models import (
    AppointmentRequest,
    AssistantMessage,
    AuditLog,
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    Doctor,
    DonationLog,
    EmergencyProfile,
    FamilyMember,
    HealthReminder,
    HealthScreening,
    Hospital,
    Notification,
    NotificationPreference,
    OrganConsent,
    PushSubscription,
    User,
    VitalReading,
)
from app.notify import log_audit
from app.rate_limit import rate_limit
from app.routers.admin import mod_or_admin
from app.schemas import (
    AnalyticsOut,
    AssistantAnswer,
    AssistantAsk,
    AssistantMessageOut,
    DonorBadgesOut,
    PushStatusOut,
    PushSubscriptionIn,
    TimelineItemOut,
)

router = APIRouter(prefix="/intel", tags=["intelligence"])

# UI language -> knowledge-base language.
UI_TO_KB = {"ur": "ur", "en": "en", "ps": "ps", "ur-roman": "roman"}
KB_LANGS = ("en", "ur", "ps", "roman")


# ---------------------------------------------------------------------------
# Assistant — language detection + matching (pure functions, unit-testable)
# ---------------------------------------------------------------------------
def _normalise(text: str) -> str:
    """Lowercase + collapse whitespace/punctuation for matching. Arabic
    script has no case, so lower() only affects Latin text."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _has_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" for ch in text)


def detect_lang(message: str, ui_lang: str = "en") -> str:
    """Detect the message language: Pashto (Pashto-only letters), Urdu
    (Arabic script), Roman Urdu (Latin + Roman-Urdu marker words), else
    English. Falls back to the UI language when the message gives no
    signal (e.g. a bare number or a name)."""
    if any(ch in PASHTO_LETTERS for ch in message):
        return "ps"
    words = set(_normalise(message).split())
    if words & PASHTO_WORDS:
        return "ps"
    if _has_arabic(message):
        # Arabic script with no Pashto-only letters or words is ambiguous
        # (many Pashto words share Urdu spelling): trust the UI language
        # the user is already browsing in.
        ui_kb = UI_TO_KB.get(ui_lang, "en")
        if ui_kb == "ps":
            return "ps"
        return "ur"
    if words & set(ROMAN_MARKERS):
        return "roman"
    # Latin script with no Roman-Urdu markers: English, unless the UI is
    # Roman Urdu and the message is a bare greeting/number.
    ui_kb = UI_TO_KB.get(ui_lang, "en")
    if ui_kb == "roman" and not words:
        return "roman"
    return "en"


def _hits(normalised: str, phrases: list[str]) -> int:
    """Substring hits — except very short phrases (<=3 chars, e.g. "hi"),
    which must match as whole words, otherwise "hi" would match inside
    "chahiye" and "hey" inside "they". Phrases are normalised the same
    way as the message first: a KB phrase with punctuation (e.g. "can't
    breathe") would otherwise never match the normalised message, where
    the apostrophe has become a space."""
    padded = f" {normalised} "
    count = 0
    for p in phrases:
        p = _normalise(p)
        if len(p) <= 3:
            if f" {p} " in padded:
                count += 1
        elif p in normalised:
            count += 1
    return count


def match_assistant(message: str, ui_lang: str = "en") -> AssistantAnswer:
    """Match one message. Red flags first, then clinical refusal, then
    the best intent by keyword hits. Only when no KB intent matches
    does it call Gemini (app/llm.py) as a last resort; any Gemini
    failure — or a dose slipping into its reply — falls back to the
    honest KB fallback text. The safety paths never reach Gemini."""
    lang = detect_lang(message, ui_lang)
    norm = _normalise(message)

    # 1. Red flags — checked in every language, always win. Never Gemini.
    for kb_lang, phrases in RED_FLAGS.items():
        if _hits(norm, phrases) > 0:
            return AssistantAnswer(
                answer=RED_FLAG_ANSWERS[lang],
                intent="red_flag",
                lang=lang,
                source="kb",
                red_flag=True,
                links=[{"label": "Rescue 1122 — call now", "to": "/emergency"}],
            )

    # 2. Clinical requests — refused, never answered. Never Gemini.
    for kb_lang, phrases in CLINICAL_KEYWORDS.items():
        if _hits(norm, phrases) > 0:
            return AssistantAnswer(
                answer=CLINICAL_ANSWERS[lang],
                intent="clinical_refusal",
                lang=lang,
                source="kb",
                links=[
                    {"label": "Find a Doctor", "to": "/doctors"},
                    {"label": "First Aid Guides", "to": "/first-aid"},
                    {"label": "Emergency", "to": "/emergency"},
                ],
            )

    # 3. Best intent by keyword hits across all languages.
    best: dict | None = None
    best_score = 0
    for intent in INTENTS:
        score = sum(
            _hits(norm, phrases)
            for phrases in intent["keywords"].values()
        )
        if score > best_score:
            best_score = score
            best = intent
    if best is not None and best_score > 0:
        links = [
            {"label": labels[lang], "to": to} for labels, to in best["links"]
        ]
        return AssistantAnswer(
            answer=best["answers"][lang],
            intent=best["id"],
            lang=lang,
            source="kb",
            links=links,
        )

    # 4. No KB intent matched — ask Gemini as a last resort. It answers
    # navigation/app-help only (see the system prompt in app/llm.py).
    # Any failure (no key, timeout, error, empty/blocked reply) returns
    # None, and a reply that states a dose is discarded — both land on
    # the honest KB fallback text, never an exception. The call is also
    # wrapped so that even an unexpected error in the LLM path can
    # never bubble up to the endpoint as a 500.
    fallback_links = [
        {"label": labels[lang], "to": to} for labels, to in FALLBACK_LINKS
    ]
    try:
        gemini_text = ask_gemini(message, lang)
    except Exception:
        gemini_text = None
    if gemini_text and not contains_dose(gemini_text):
        return AssistantAnswer(
            answer=gemini_text,
            intent="llm",
            lang=lang,
            source="gemini",
            links=fallback_links,
        )
    return AssistantAnswer(
        answer=FALLBACK_ANSWERS[lang],
        intent="fallback",
        lang=lang,
        source="fallback",
        links=fallback_links,
    )


# ---------------------------------------------------------------------------
# Assistant endpoints
# ---------------------------------------------------------------------------
@router.post(
    "/assistant/ask",
    response_model=AssistantAnswer,
    dependencies=[Depends(rate_limit("assistant_ask", 20, 3600))],
)
def assistant_ask(
    payload: AssistantAsk,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask the navigation assistant. Login required; 20 asks/hour."""
    ui_lang = payload.lang or "ur"
    answer = match_assistant(payload.message, ui_lang)
    db.add(
        AssistantMessage(
            user_id=current_user.id,
            role="user",
            body=payload.message[:1000],
            lang=answer.lang,
        )
    )
    db.add(
        AssistantMessage(
            user_id=current_user.id,
            role="assistant",
            body=answer.answer,
            intent=answer.intent,
            red_flag=answer.red_flag,
            lang=answer.lang,
        )
    )
    # Keep only the latest 50 turns per user.
    old = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.user_id == current_user.id)
        .order_by(AssistantMessage.id.desc())
        .offset(50)
        .all()
    )
    for row in old:
        db.delete(row)
    db.commit()
    return answer


@router.get("/assistant/history", response_model=list[AssistantMessageOut])
def assistant_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The caller's last 30 assistant turns, oldest first."""
    rows = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.user_id == current_user.id)
        .order_by(AssistantMessage.id.desc())
        .limit(30)
        .all()
    )
    return list(reversed(rows))


# ---------------------------------------------------------------------------
# Personal health timeline — one chronological list of the user's own
# records: screenings, vitals, reminders, appointments, blood requests,
# donation responses and logged donations. Read-only; nothing here is
# interpreted or diagnosed.
# ---------------------------------------------------------------------------
def _member_name(db: Session, member_id: int | None) -> str | None:
    if not member_id:
        return None
    m = db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
    return m.name if m else None


@router.get("/timeline", response_model=list[TimelineItemOut])
def timeline(
    member_id: int | None = None,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The caller's health timeline, newest first. ?member_id= filters the
    vital/reminder rows to one family member (other rows are always the
    account holder's own)."""
    items: list[TimelineItemOut] = []
    uid = current_user.id

    for s in (
        db.query(HealthScreening)
        .filter(HealthScreening.user_id == uid)
        .order_by(HealthScreening.created_at.desc())
        .limit(100)
        .all()
    ):
        items.append(
            TimelineItemOut(
                kind="screening",
                date=s.created_at,
                title=s.screener_id.replace("_", " ").title(),
                detail=s.result_band,
                status=s.result_band,
                link="/my-health",
            )
        )

    vq = db.query(VitalReading).filter(VitalReading.user_id == uid)
    if member_id is not None:
        vq = vq.filter(VitalReading.member_id == member_id)
    for v in vq.order_by(VitalReading.recorded_at.desc()).limit(100).all():
        if v.kind == "bp" and v.systolic is not None and v.diastolic is not None:
            detail = f"{v.systolic}/{v.diastolic} mmHg"
        elif v.value is not None:
            detail = f"{v.value:g} {v.unit or ''}".strip()
        else:
            detail = None
        items.append(
            TimelineItemOut(
                kind="vital",
                date=v.recorded_at,
                title={"bp": "Blood pressure", "sugar": "Blood sugar", "weight": "Weight"}.get(v.kind, v.kind),
                detail=detail,
                link="/my-health",
                member_name=_member_name(db, v.member_id),
            )
        )

    rq = db.query(HealthReminder).filter(HealthReminder.user_id == uid)
    if member_id is not None:
        rq = rq.filter(HealthReminder.member_id == member_id)
    for r in rq.order_by(HealthReminder.remind_at.desc()).limit(100).all():
        items.append(
            TimelineItemOut(
                kind="reminder",
                date=r.remind_at,
                title=r.title,
                detail=r.kind,
                status="done" if r.is_done else "pending",
                link="/my-health",
                member_name=_member_name(db, r.member_id),
            )
        )

    for a in (
        db.query(AppointmentRequest)
        .filter(AppointmentRequest.user_id == uid)
        .order_by(AppointmentRequest.created_at.desc())
        .limit(100)
        .all()
    ):
        # preferred_date is stored as "YYYY-MM-DD" text (no timezone
        # implied); parse it for sorting, fall back to created_at.
        appt_date = a.created_at
        if a.preferred_date:
            try:
                appt_date = datetime.fromisoformat(a.preferred_date)
            except ValueError:
                appt_date = a.created_at
        doctor = db.query(Doctor).filter(Doctor.id == a.doctor_id).first()
        items.append(
            TimelineItemOut(
                kind="appointment",
                date=appt_date,
                title=f"Appointment — {doctor.name}" if doctor else "Appointment request",
                detail=a.status,
                status=a.status,
                link="/appointments",
            )
        )

    for br in (
        db.query(BloodDonationRequest)
        .filter(BloodDonationRequest.requester_id == uid)
        .order_by(BloodDonationRequest.created_at.desc())
        .limit(100)
        .all()
    ):
        items.append(
            TimelineItemOut(
                kind="blood_request",
                date=br.created_at,
                title=f"Blood request — {br.blood_group} × {br.units}",
                detail=br.hospital_name,
                status=br.status,
                link=f"/blood/requests/{br.id}",
            )
        )

    for resp in (
        db.query(BloodDonorResponse)
        .filter(BloodDonorResponse.donor_id == uid)
        .order_by(BloodDonorResponse.responded_at.desc())
        .limit(100)
        .all()
    ):
        items.append(
            TimelineItemOut(
                kind="donation_response",
                date=resp.responded_at,
                title=f"Donor response — request #{resp.request_id}",
                # detail stays None: the status is shown once via the status
                # field — putting resp.status here too rendered "accepted"
                # twice on the timeline card.
                detail=None,
                status=resp.status,
                link=f"/blood/requests/{resp.request_id}",
            )
        )

    for d in (
        db.query(DonationLog)
        .filter(DonationLog.donor_id == uid)
        .order_by(DonationLog.donation_date.desc())
        .limit(100)
        .all()
    ):
        items.append(
            TimelineItemOut(
                kind="donation",
                date=d.donation_date,
                title="Blood donation",
                detail="Thank you — logged by you",
                status="completed",
                link="/blood",
            )
        )

    items.sort(key=lambda i: (i.date is None, i.date), reverse=True)
    return items[: max(1, min(limit, 200))]


# ---------------------------------------------------------------------------
# Admin analytics — privacy-respecting counts only. No names, no medical
# details, no per-user rows. Admins/moderators only.
# ---------------------------------------------------------------------------
@router.get("/admin/analytics", response_model=AnalyticsOut)
def admin_analytics(
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    """Aggregate analytics: blood requests per city, time-to-fulfilment,
    monthly series, donors by blood group, appointments by status, due
    reminders, push subscriber count."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # Requests per city.
    by_city: dict[str, dict] = defaultdict(lambda: {"city": "", "total": 0, "fulfilled": 0, "active": 0})
    for r in db.query(BloodDonationRequest).all():
        row = by_city[r.city or "—"]
        row["city"] = r.city or "—"
        row["total"] += 1
        if r.status == "fulfilled":
            row["fulfilled"] += 1
        if r.status in ("pending", "matching", "contacted"):
            row["active"] += 1

    # Time-to-fulfilment: hours from request creation to the 'fulfilled'
    # history entry (median). Requests without a history row are skipped.
    hours: list[float] = []
    fulfilled_count = 0
    closed_count = 0
    for r in db.query(BloodDonationRequest).all():
        if r.status in ("fulfilled", "cancelled", "expired"):
            closed_count += 1
        if r.status != "fulfilled":
            continue
        fulfilled_count += 1
        from app.models import BloodRequestStatusHistory

        h = (
            db.query(BloodRequestStatusHistory)
            .filter(
                BloodRequestStatusHistory.request_id == r.id,
                BloodRequestStatusHistory.new_status == "fulfilled",
            )
            .order_by(BloodRequestStatusHistory.changed_at.asc())
            .first()
        )
        if h and h.changed_at and r.created_at:
            delta = (_naive(h.changed_at) - _naive(r.created_at)).total_seconds() / 3600
            if delta >= 0:
                hours.append(delta)

    # Monthly series (last 6 months, YYYY-MM): new requests, new users,
    # screenings.
    monthly: dict[str, dict] = {}
    for i in range(5, -1, -1):
        month = _month_key(now, i)
        monthly[month] = {"month": month, "requests": 0, "fulfilled": 0, "users": 0, "screenings": 0}
    for r in db.query(BloodDonationRequest).all():
        key = _month_key_from_dt(r.created_at)
        if key in monthly:
            monthly[key]["requests"] += 1
            if r.status == "fulfilled":
                monthly[key]["fulfilled"] += 1
    for u in db.query(User).all():
        key = _month_key_from_dt(u.created_at)
        if key in monthly:
            monthly[key]["users"] += 1
    for s in db.query(HealthScreening).all():
        key = _month_key_from_dt(s.created_at)
        if key in monthly:
            monthly[key]["screenings"] += 1

    donors_by_group = [
        {"blood_group": g, "count": c}
        for g, c in db.query(BloodDonorProfile.blood_group, func.count())
        .group_by(BloodDonorProfile.blood_group)
        .order_by(BloodDonorProfile.blood_group)
        .all()
    ]
    appointments_by_status = [
        {"status": s, "count": c}
        for s, c in db.query(AppointmentRequest.status, func.count())
        .group_by(AppointmentRequest.status)
        .all()
    ]
    reminders_due = (
        db.query(HealthReminder)
        .filter(HealthReminder.remind_at <= now, HealthReminder.is_done.is_(False))
        .count()
    )
    return AnalyticsOut(
        requests_by_city=sorted(by_city.values(), key=lambda x: -x["total"]),
        fulfilment={
            "total": sum(row["total"] for row in by_city.values()),
            "median_hours": round(median(hours), 1) if hours else None,
            "fulfilled": fulfilled_count,
            "closed": closed_count,
            "measured": len(hours),
        },
        monthly=[monthly[k] for k in sorted(monthly)],
        donors_by_group=donors_by_group,
        appointments_by_status=appointments_by_status,
        reminders_due=reminders_due,
        push={
            "subscribers": db.query(PushSubscription.user_id).distinct().count(),
            "subscriptions": db.query(PushSubscription).count(),
            # The admin page reads these two keys; they were missing, so
            # both rows rendered blank.
            "users_with_push": db.query(PushSubscription.user_id).distinct().count(),
            "web_push_enabled": db.query(NotificationPreference)
            .filter(NotificationPreference.web_push.is_(True))
            .count(),
            "vapid_configured": push_mod.vapid_configured(),
        },
    )


def _naive(when):
    if when is None:
        return None
    if getattr(when, "tzinfo", None) is not None:
        return when.astimezone(timezone.utc).replace(tzinfo=None)
    return when


def _month_key(now: datetime, months_ago: int) -> str:
    year, month = now.year, now.month
    for _ in range(months_ago):
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return f"{year:04d}-{month:02d}"


def _month_key_from_dt(when) -> str | None:
    if when is None:
        return None
    when = _naive(when)
    return f"{when.year:04d}-{when.month:02d}"


# ---------------------------------------------------------------------------
# Web push — subscriptions + status + test + due-reminder dispatch.
# ---------------------------------------------------------------------------
@router.get("/push/status", response_model=PushStatusOut)
def push_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Whether web push is configured on the server, and whether this user
    has any browser subscription. The public VAPID key is returned only
    when configured (the browser needs it to subscribe)."""
    count = (
        db.query(PushSubscription)
        .filter(PushSubscription.user_id == current_user.id)
        .count()
    )
    return PushStatusOut(
        vapid_configured=push_mod.vapid_configured(),
        public_key=push_mod.public_key(),
        subscribed=count > 0,
        subscriptions=count,
    )


@router.post("/push/subscribe", response_model=PushStatusOut)
def push_subscribe(
    payload: PushSubscriptionIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Store (or refresh) this browser's push subscription. Fails with 503
    when the server has no VAPID keys — the browser cannot subscribe
    without them, and the app says so instead of pretending."""
    if not push_mod.vapid_configured():
        raise HTTPException(
            status_code=503,
            detail="Web push is not set up on the server yet (no VAPID keys). "
            "In-app notifications still work.",
        )
    sub = (
        db.query(PushSubscription)
        .filter(
            PushSubscription.user_id == current_user.id,
            PushSubscription.endpoint == payload.endpoint,
        )
        .first()
    )
    if sub is None:
        sub = PushSubscription(
            user_id=current_user.id,
            endpoint=payload.endpoint,
            p256dh=payload.p256dh,
            auth=payload.auth,
        )
        db.add(sub)
    else:
        sub.p256dh = payload.p256dh
        sub.auth = payload.auth
    db.commit()
    return push_status(current_user, db)


@router.post("/push/unsubscribe", response_model=PushStatusOut)
def push_unsubscribe(
    payload: PushSubscriptionIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove this browser's push subscription."""
    sub = (
        db.query(PushSubscription)
        .filter(
            PushSubscription.user_id == current_user.id,
            PushSubscription.endpoint == payload.endpoint,
        )
        .first()
    )
    if sub is not None:
        db.delete(sub)
        db.commit()
    return push_status(current_user, db)


@router.post("/push/test")
def push_test(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a test push to the caller's own subscriptions. Returns the real
    delivery result (sent/failed/reason) — never a fake success."""
    from app.notify import notify

    result = push_mod.send_push_to_user(
        db,
        current_user.id,
        "LifeLink AI — test notification",
        "Web push is working. Reminders will arrive here too.",
        "/notifications",
    )
    notify(
        db,
        current_user.id,
        "reminders",
        "LifeLink AI — test notification",
        "Web push is working. Reminders will arrive here too.",
        "/notifications",
    )
    db.commit()
    return result


@router.post("/push/dispatch-due")
def push_dispatch_due(
    current_user: User = Depends(mod_or_admin),
    db: Session = Depends(get_db),
):
    """Send due reminders (remind_at passed, not done, not pushed in the
    last 24h) as web push + in-app notification. Admin/mod only — meant
    to be called on a schedule. Idempotent within 24h per reminder."""
    from app.notify import notify

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    day_ago = now - timedelta(hours=24)
    due = (
        db.query(HealthReminder)
        .filter(HealthReminder.remind_at <= now, HealthReminder.is_done.is_(False))
        .all()
    )
    sent = failed = skipped = 0
    for r in due:
        if r.last_pushed_at and _naive(r.last_pushed_at) > day_ago:
            skipped += 1
            continue
        # No preferences row yet = defaults (all on, web push off).
        prefs = (
            db.query(NotificationPreference)
            .filter(NotificationPreference.user_id == r.user_id)
            .first()
        )
        if prefs is not None and not prefs.reminders:
            skipped += 1
            continue
        title = "Reminder: " + r.title
        body = f"{r.kind} reminder — due {r.remind_at.strftime('%d %b %Y, %I:%M %p')}"
        result = {"sent": 0, "failed": 0, "reason": "no_subscriptions"}
        if prefs is not None and prefs.web_push:
            result = push_mod.send_push_to_user(db, r.user_id, title, body, "/my-health")
        notify(db, r.user_id, "reminders", title, body, "/my-health")
        r.last_pushed_at = now
        sent += result.get("sent", 0)
        failed += result.get("failed", 0)
    db.commit()
    return {"checked": len(due), "sent": sent, "failed": failed, "skipped": skipped}


# ---------------------------------------------------------------------------
# Privacy centre — export my data, consent history, delete my account.
# ---------------------------------------------------------------------------
@router.get("/privacy/export")
def privacy_export(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download everything the app holds about the caller, as JSON. No
    passwords or password hashes are ever included."""
    uid = current_user.id
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == uid)
        .first()
    )
    organ = (
        db.query(OrganConsent).filter(OrganConsent.user_id == uid).first()
    )
    emergency = (
        db.query(EmergencyProfile).filter(EmergencyProfile.user_id == uid).first()
    )
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role,
            "city": current_user.city,
            "phone": current_user.phone,
            "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        },
        "donor_profile": (
            {
                "blood_group": profile.blood_group,
                "city": profile.city,
                "availability_status": profile.availability_status,
                "last_donation_date": profile.last_donation_date.isoformat()
                if profile.last_donation_date
                else None,
            }
            if profile
            else None
        ),
        "donations": [
            {"donation_date": d.donation_date.isoformat() if d.donation_date else None}
            for d in db.query(DonationLog).filter(DonationLog.donor_id == uid).all()
        ],
        "blood_requests": [
            {
                "id": r.id,
                "patient_ref": r.patient_ref,
                "blood_group": r.blood_group,
                "units": r.units,
                "hospital_name": r.hospital_name,
                "city": r.city,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in db.query(BloodDonationRequest)
            .filter(BloodDonationRequest.requester_id == uid)
            .all()
        ],
        "screenings": [
            {
                "screener_id": s.screener_id,
                "result_band": s.result_band,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in db.query(HealthScreening).filter(HealthScreening.user_id == uid).all()
        ],
        "vitals": [
            {
                "kind": v.kind,
                "systolic": v.systolic,
                "diastolic": v.diastolic,
                "value": v.value,
                "unit": v.unit,
                "recorded_at": v.recorded_at.isoformat() if v.recorded_at else None,
            }
            for v in db.query(VitalReading).filter(VitalReading.user_id == uid).all()
        ],
        "reminders": [
            {"title": r.title, "kind": r.kind, "remind_at": r.remind_at.isoformat() if r.remind_at else None, "is_done": r.is_done}
            for r in db.query(HealthReminder).filter(HealthReminder.user_id == uid).all()
        ],
        "appointments": [
            {"doctor_id": a.doctor_id, "status": a.status, "preferred_date": a.preferred_date}
            for a in db.query(AppointmentRequest).filter(AppointmentRequest.user_id == uid).all()
        ],
        "family_members": [
            {"name": m.name, "relation": m.relation, "consent_given": m.consent_given}
            for m in db.query(FamilyMember).filter(FamilyMember.user_id == uid).all()
        ],
        "notifications": [
            {"type": n.type, "title": n.title, "created_at": n.created_at.isoformat() if n.created_at else None}
            for n in db.query(Notification).filter(Notification.user_id == uid).all()
        ],
        "assistant_messages": [
            {"role": m.role, "body": m.body, "created_at": m.created_at.isoformat() if m.created_at else None}
            for m in db.query(AssistantMessage).filter(AssistantMessage.user_id == uid).all()
        ],
        "organ_consent": (
            {"consent_status": organ.consent_status, "donation_intent": organ.donation_intent}
            if organ
            else None
        ),
        "emergency_profile": (
            {
                "blood_group": emergency.blood_group,
                "allergies": emergency.allergies,
                "medications": emergency.medications,
            }
            if emergency
            else None
        ),
    }


@router.get("/privacy/consents")
def privacy_consents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The caller's consent history: audit-log entries for their own
    consent-related actions, plus their organ and emergency-profile
    consent state."""
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.actor_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    organ = (
        db.query(OrganConsent).filter(OrganConsent.user_id == current_user.id).first()
    )
    emergency = (
        db.query(EmergencyProfile)
        .filter(EmergencyProfile.user_id == current_user.id)
        .first()
    )
    return {
        "audit": [
            {
                "action": r.action,
                "entity_type": r.entity_type,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "details": r.details,
            }
            for r in rows
        ],
        "organ_consent": (
            {"consent_status": organ.consent_status, "donation_intent": organ.donation_intent}
            if organ
            else None
        ),
        "emergency_profile": (
            {"consent_given": emergency.consent_given}
            if emergency and hasattr(emergency, "consent_given")
            else None
        ),
    }


@router.post("/privacy/delete")
def privacy_delete(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete my account (anonymise + deactivate). Requires the current
    password. Personal fields are overwritten, the donor profile is
    deactivated, push subscriptions and assistant history are removed.
    Records other people rely on (e.g. blood requests other donors
    responded to) keep their non-personal fields, with the requester
    name removed. This is irreversible."""
    password = payload.get("password") or ""
    if not password or not verify_password(password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    uid = current_user.id
    current_user.name = "Deleted user"
    current_user.email = f"deleted-{uid}@deleted.local"
    current_user.phone = None
    current_user.city = None
    # Suspended accounts cannot sign in again (login rejects is_suspended).
    current_user.is_suspended = True
    # Random unusable password (nobody can sign in as this account again).
    import secrets

    from app.auth import get_password_hash

    current_user.password_hash = get_password_hash(secrets.token_hex(32))
    profile = (
        db.query(BloodDonorProfile)
        .filter(BloodDonorProfile.user_id == uid)
        .first()
    )
    if profile is not None:
        profile.is_active = False
        profile.full_name = "Deleted user"
        profile.consent_to_requests = False
    db.query(PushSubscription).filter(PushSubscription.user_id == uid).delete()
    db.query(AssistantMessage).filter(AssistantMessage.user_id == uid).delete()
    log_audit(db, uid, "account_deleted", "user", uid, {})
    db.commit()
    return {"ok": True, "anonymized": True}


# ---------------------------------------------------------------------------
# Donor recognition — badges for the caller (also used on public donor rows
# via blood.py, which calls donor_badges() per donor).
# ---------------------------------------------------------------------------
@router.get("/donors/me/badges", response_model=DonorBadgesOut)
def my_donor_badges(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The caller's lifetime donation count, thank-you badges, and whether
    the 90-day safe interval has passed."""
    result = donor_badges(db, current_user.id)
    return DonorBadgesOut(
        donation_count=result["donation_count"],
        badges=result["badges"],
        eligible=result["eligible"],
        available_from=result["available_from"],
    )
