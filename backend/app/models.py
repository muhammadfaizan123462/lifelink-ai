"""All SQLAlchemy models for LifeLink AI.

Works on both SQLite and PostgreSQL: only String/Integer/Float/Boolean/
DateTime/Text/JSON column types are used (no Postgres-only types).

Every table: id Integer PK, created_at DateTime default utcnow, updated_at
DateTime default/onupdate where sensible.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Base tables
# ---------------------------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="donor")
    city = Column(String(100), nullable=True)
    phone = Column(String(50), nullable=True)
    is_admin = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    is_suspended = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    profile = relationship("UserProfile", back_populates="user", uselist=False)
    donor_profile = relationship("BloodDonorProfile", back_populates="user", uselist=False)
    organ_consent = relationship("OrganConsent", back_populates="user", uselist=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    bio = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    phone = Column(String(50), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="profile")


class OrganConsent(Base):
    """Organ donor consent — a SEPARATE table from User (by design)."""

    __tablename__ = "organ_consents"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    consent_status = Column(String(50), nullable=False, default="interested")
    # interested / registered / withdrawn
    # donation_intent: "free" (free donation) or "sadqa" (charity). The
    # only lawful forms of organ donation in Pakistan are free / sadqa —
    # no money is ever involved, and the app never handles any money.
    donation_intent = Column(String(20), nullable=True)
    consent_recorded_at = Column(DateTime, default=_utcnow)
    referred_institution = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="organ_consent")


class MarketplaceItem(Base):
    __tablename__ = "marketplace_items"

    id = Column(Integer, primary_key=True)
    donor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    condition = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    status = Column(String(50), nullable=False, default="available")
    # available / reserved / donated / expired / removed
    # Phase 2 safeguards: listings expire 30 days after creation (lazy
    # sweep on list); "removed" is an admin moderation state. Medicines
    # and prescription items are never allowed (blocked on create).
    expires_at = Column(DateTime, nullable=True)
    image_url = Column(String(500), nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    donor = relationship("User", foreign_keys=[donor_id])


class MarketplaceRequest(Base):
    __tablename__ = "marketplace_requests"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("marketplace_items.id", ondelete="CASCADE"), nullable=False)
    requester_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    message = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending")
    # pending / accepted / declined / completed
    handover_status = Column(String(100), nullable=True)
    handover_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    item = relationship("MarketplaceItem")
    requester = relationship("User", foreign_keys=[requester_id])


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True)
    context_type = Column(String(100), nullable=True)
    context_id = Column(Integer, nullable=True)
    is_blocked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    participants = relationship("ConversationParticipant", back_populates="conversation")
    messages = relationship("Message", back_populates="conversation")


class ConversationParticipant(Base):
    __tablename__ = "conversation_participants"

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    conversation = relationship("Conversation", back_populates="participants")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("conversation_id", "user_id", name="uq_conv_participant"),
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    body = Column(Text, nullable=False)
    attachment_url = Column(String(500), nullable=True)
    attachment_type = Column(String(50), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)

    conversation = relationship("Conversation", back_populates="messages")
    sender = relationship("User")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=True)
    link = Column(String(500), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User")


class HealthScreening(Base):
    __tablename__ = "health_screenings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    screener_id = Column(String(100), nullable=False)
    answers = Column(JSON, nullable=True)
    result_band = Column(String(50), nullable=True)
    result_text = Column(Text, nullable=True)
    doctor_review_requested = Column(Boolean, default=False)
    doctor_review_status = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(255), nullable=False)
    entity_type = Column(String(100), nullable=True)
    entity_id = Column(Integer, nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    actor = relationship("User")


# ---------------------------------------------------------------------------
# Phase 1 (Dec 2026) — trust & blood loop: verification requests, trust
# reports, notification preferences, emergency contacts + profile.
# ---------------------------------------------------------------------------


class VerificationRequest(Base):
    """A user asks an admin to verify them (donor / hospital / org).

    Submitting a request does NOT make anyone verified — only an admin
    decision does. Demo data is never auto-verified.
    """

    __tablename__ = "verification_requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind = Column(String(50), nullable=False)
    # donor / hospital / organization
    subject_id = Column(Integer, nullable=True)
    # donor profile id, hospital id, or user id depending on kind
    document_url = Column(String(500), nullable=True)
    note = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending")
    # pending / approved / rejected
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class TrustReport(Base):
    """A user flags a blood request, donor, emergency request or user as
    spam / fake / abusive. Reviewed by admins in the moderation queue.
    Separate from CommunityReport (which is only for posts/comments).
    """

    __tablename__ = "trust_reports"

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    target_type = Column(String(50), nullable=False)
    # blood_request / blood_donor / emergency_request / user
    target_id = Column(Integer, nullable=False)
    reason = Column(String(255), nullable=False)
    details = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="open")
    # open / reviewed / actioned / dismissed
    resolved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolution_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    reporter = relationship("User", foreign_keys=[reporter_id])
    resolver = relationship("User", foreign_keys=[resolved_by])


class NotificationPreference(Base):
    """Per-user notification preferences (all on by default)."""

    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    blood_requests = Column(Boolean, default=True)
    donor_invitations = Column(Boolean, default=True)
    verification_updates = Column(Boolean, default=True)
    community = Column(Boolean, default=True)
    reminders = Column(Boolean, default=True)
    # Phase 3: web push (browser notifications) for reminders. Off by
    # default; the user enables it from Notifications, and only works once
    # the server has VAPID keys configured (see app/push.py).
    web_push = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class EmergencyContact(Base):
    """One of the user's own trusted contacts (max 3 per user). Used only
    to build WhatsApp/SMS share links from the Emergency form — the app
    never messages them itself."""

    __tablename__ = "emergency_contacts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)
    phone = Column(String(50), nullable=False)
    relation = Column(String(100), nullable=True)
    is_whatsapp = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class EmergencyProfile(Base):
    """The user's own saved emergency profile (one per user, optional,
    user-controlled). Shown only to the user themselves and — with the
    consent below — to staff handling their emergency request. This is
    NOT a medical record and NOT a diagnosis; it is information the user
    typed in themselves."""

    __tablename__ = "emergency_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    full_name = Column(String(200), nullable=True)
    blood_group = Column(String(5), nullable=True)
    allergies = Column(Text, nullable=True)
    medications = Column(Text, nullable=True)
    preferred_hospital = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    consent_given = Column(Boolean, default=False)
    consent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


# ---------------------------------------------------------------------------
# Module 7 tables
# ---------------------------------------------------------------------------

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


class BloodDonorProfile(Base):
    __tablename__ = "blood_donor_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    full_name = Column(String(200), nullable=False)
    blood_group = Column(String(5), nullable=False)
    city = Column(String(100), nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    contact_preference = Column(String(50), default="app")
    # app / phone / email
    availability_status = Column(String(50), default="available")
    # available / unavailable
    last_donation_date = Column(DateTime, nullable=True)
    consent_to_requests = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="donor_profile")

    __table_args__ = (Index("ix_donor_blood_city", "blood_group", "city"),)


class BloodDonationRequest(Base):
    __tablename__ = "blood_donation_requests"

    id = Column(Integer, primary_key=True)
    requester_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    patient_ref = Column(String(255), nullable=True)
    blood_group = Column(String(5), nullable=False)
    units = Column(Integer, nullable=False, default=1)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    hospital_name = Column(String(255), nullable=True)
    department = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    required_at = Column(DateTime, nullable=True)
    urgency = Column(String(50), nullable=False, default="medium")
    # low / medium / high / critical
    contact_person = Column(String(200), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    document_url = Column(String(500), nullable=True)
    status = Column(String(50), nullable=False, default="pending", index=True)
    # Phase 1 lifecycle: pending -> matching -> contacted -> fulfilled
    # (or cancelled / expired). Legacy values "open" (was: just created)
    # and "matched" (was: a donor accepted) are migrated to "pending" and
    # "contacted" by migrations v1_phase1.
    # expires_at: the request auto-expires after this time unless the
    # requester confirms it is still needed. reminder_sent_at: when the
    # "still needed?" reminder notification was last sent (once per cycle).
    expires_at = Column(DateTime, nullable=True)
    reminder_sent_at = Column(DateTime, nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    requester = relationship("User", foreign_keys=[requester_id])
    hospital = relationship("Hospital", foreign_keys=[hospital_id])
    responses = relationship("BloodDonorResponse", back_populates="request")
    history = relationship("BloodRequestStatusHistory", back_populates="request")


class BloodDonorResponse(Base):
    __tablename__ = "blood_donor_responses"

    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey("blood_donation_requests.id", ondelete="CASCADE"), nullable=False)
    donor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(50), nullable=False, default="notified")
    # notified / accepted / declined / completed
    responded_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    request = relationship("BloodDonationRequest", back_populates="responses")
    donor = relationship("User")


class BloodRequestStatusHistory(Base):
    __tablename__ = "blood_request_status_history"

    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey("blood_donation_requests.id", ondelete="CASCADE"), nullable=False)
    old_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    changed_at = Column(DateTime, default=_utcnow)
    created_at = Column(DateTime, default=_utcnow)

    request = relationship("BloodDonationRequest", back_populates="history")
    changer = relationship("User", foreign_keys=[changed_by])


class Hospital(Base):
    __tablename__ = "hospitals"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), nullable=False, unique=True)
    is_verified = Column(Boolean, default=False)
    verification_status = Column(String(50), default="pending")
    # pending / verified / rejected
    address = Column(String(500), nullable=True)
    city = Column(String(100), nullable=True, index=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    phone = Column(String(50), nullable=True)
    emergency_phone = Column(String(50), nullable=True)
    departments = Column(JSON, default=list)
    services = Column(JSON, default=list)
    has_blood_bank = Column(Boolean, default=False)
    hours = Column(String(255), nullable=True)
    # Phase 2: step-free / wheelchair access (admin-entered, shown with a
    # "last updated" timestamp — never presented as live or guaranteed).
    wheelchair_accessible = Column(Boolean, default=False)
    last_updated_at = Column(DateTime, nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    staff = relationship("HospitalStaff", back_populates="hospital")
    inventory = relationship("BloodInventory", back_populates="hospital")
    supplies = relationship("MedicalSupplyInventory", back_populates="hospital")


class HospitalDepartment(Base):
    __tablename__ = "hospital_departments"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital")


class HospitalStaff(Base):
    __tablename__ = "hospital_staff"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_in_hospital = Column(String(255), nullable=True)
    is_authorized = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital", back_populates="staff")
    user = relationship("User")


class HospitalVerificationDocument(Base):
    __tablename__ = "hospital_verification_documents"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    doc_type = Column(String(100), nullable=False)
    file_url = Column(String(500), nullable=True)
    status = Column(String(50), default="pending")
    # pending / approved / rejected
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital")
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class BloodBankProfile(Base):
    __tablename__ = "blood_bank_profiles"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(50), nullable=True)
    hours = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital")


class BloodInventory(Base):
    __tablename__ = "blood_inventory"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    blood_group = Column(String(5), nullable=False)
    units_available = Column(Integer, default=0)
    status = Column(String(50), nullable=False, default="unconfirmed")
    # available / unavailable / unconfirmed
    verified_at = Column(DateTime, nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital", back_populates="inventory")
    updater = relationship("User", foreign_keys=[updated_by])


class MedicalSupplyInventory(Base):
    __tablename__ = "medical_supply_inventory"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    item_name = Column(String(255), nullable=False)
    category = Column(String(50), nullable=False)
    # equipment / wheelchair / oxygen / supplies / medicine
    quantity = Column(Integer, default=0)
    status = Column(String(50), nullable=False, default="unconfirmed")
    # available / unavailable / unconfirmed
    verified_at = Column(DateTime, nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital", back_populates="supplies")
    updater = relationship("User", foreign_keys=[updated_by])


class InventoryUpdateLog(Base):
    __tablename__ = "inventory_update_logs"

    id = Column(Integer, primary_key=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(Integer, nullable=True)
    old_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    hospital = relationship("Hospital")
    updater = relationship("User", foreign_keys=[updated_by])


class HospitalReferral(Base):
    __tablename__ = "hospital_referrals"

    id = Column(Integer, primary_key=True)
    from_user = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    reason = Column(Text, nullable=True)
    status = Column(String(50), default="open")
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", foreign_keys=[from_user])
    hospital = relationship("Hospital")


class EmergencyAssistanceRequest(Base):
    __tablename__ = "emergency_assistance_requests"

    id = Column(Integer, primary_key=True)
    requester_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    emergency_type = Column(String(255), nullable=False)
    patient_location = Column(String(500), nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    hospital_name = Column(String(255), nullable=True)
    blood_group = Column(String(5), nullable=True)
    units = Column(Integer, nullable=True)
    supply_needed = Column(String(255), nullable=True)
    contact_person = Column(String(200), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    urgency = Column(String(50), default="high")
    status = Column(String(50), nullable=False, default="open", index=True)
    # open / dispatched / resolved / cancelled
    instructions = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    requester = relationship("User", foreign_keys=[requester_id])
    hospital = relationship("Hospital", foreign_keys=[hospital_id])


class Community(Base):
    """A community users join: blood, organ, or a city community (both)."""

    __tablename__ = "communities"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False, unique=True)
    slug = Column(String(200), nullable=False, unique=True)
    kind = Column(String(20), nullable=False, default="both")
    # blood / organ / both
    city = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    creator = relationship("User", foreign_keys=[created_by])
    groups = relationship("CommunityGroup", back_populates="community")


class CommunityGroup(Base):
    """A group inside a community (e.g. "O+ donors Peshawar")."""

    __tablename__ = "community_groups"

    id = Column(Integer, primary_key=True)
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    community = relationship("Community", back_populates="groups")
    creator = relationship("User", foreign_keys=[created_by])


class CommunityMembership(Base):
    __tablename__ = "community_memberships"

    id = Column(Integer, primary_key=True)
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    community = relationship("Community")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("community_id", "user_id", name="uq_community_member"),
    )


class GroupMembership(Base):
    __tablename__ = "group_memberships"

    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("community_groups.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    group = relationship("CommunityGroup")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_member"),
    )


class CommunityPost(Base):
    __tablename__ = "community_posts"

    id = Column(Integer, primary_key=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(100), nullable=False)
    # blood_donation / general_donations / medical_assistance /
    # organ_donation_education / healthcare_awareness / patient_support /
    # volunteer_activities / hospital_announcements / ai_health_education
    title = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    image_url = Column(String(500), nullable=True)
    campaign_id = Column(Integer, ForeignKey("volunteer_campaigns.id", ondelete="SET NULL"), nullable=True)
    # Community restructure (Dec 2026): every post belongs to a community,
    # and optionally to a group inside it. Nullable so legacy rows stay
    # valid; the seed backfills them and create_post always assigns one.
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="SET NULL"), nullable=True)
    group_id = Column(Integer, ForeignKey("community_groups.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(50), nullable=False, default="published")
    # published / under_review / removed
    is_verified_campaign = Column(Boolean, default=False)
    likes_count = Column(Integer, default=0)
    shares_count = Column(Integer, default=0)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    author = relationship("User", foreign_keys=[author_id])
    comments = relationship("CommunityComment", back_populates="post")
    community = relationship("Community")
    group = relationship("CommunityGroup")

    __table_args__ = (Index("ix_post_category_created", "category", "created_at"),)


class CommunityPostMedia(Base):
    __tablename__ = "community_post_media"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False)
    media_url = Column(String(500), nullable=False)
    media_type = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    post = relationship("CommunityPost")


class CommunityComment(Base):
    __tablename__ = "community_comments"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    parent_id = Column(Integer, ForeignKey("community_comments.id", ondelete="SET NULL"), nullable=True)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    post = relationship("CommunityPost", back_populates="comments")
    author = relationship("User", foreign_keys=[author_id])


class CommunityReaction(Base):
    __tablename__ = "community_reactions"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reaction_type = Column(String(50), nullable=False)
    # like / share / save (share counted via shares_count on post)
    created_at = Column(DateTime, default=_utcnow)

    post = relationship("CommunityPost")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("post_id", "user_id", "reaction_type", name="uq_post_reaction"),
    )


class CommunityFollow(Base):
    __tablename__ = "community_follows"

    id = Column(Integer, primary_key=True)
    follower_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    followee_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    followee_org_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    follower = relationship("User", foreign_keys=[follower_id])


class CommunitySavedPost(Base):
    __tablename__ = "community_saved_posts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User")
    post = relationship("CommunityPost")

    __table_args__ = (
        UniqueConstraint("user_id", "post_id", name="uq_saved_post"),
    )


class CommunityReport(Base):
    __tablename__ = "community_reports"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="SET NULL"), nullable=True)
    comment_id = Column(Integer, ForeignKey("community_comments.id", ondelete="SET NULL"), nullable=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason = Column(String(255), nullable=False)
    details = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="open")
    # open / reviewed / actioned / dismissed
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    post = relationship("CommunityPost")
    reporter = relationship("User", foreign_keys=[reporter_id])


class ModerationAction(Base):
    __tablename__ = "moderation_actions"

    id = Column(Integer, primary_key=True)
    moderator_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    target_type = Column(String(100), nullable=False)
    target_id = Column(Integer, nullable=True)
    action = Column(String(100), nullable=False)
    # remove_post / warn_user / suspend_user / approve_post / dismiss_report
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    moderator = relationship("User", foreign_keys=[moderator_id])


class VolunteerCampaign(Base):
    __tablename__ = "volunteer_campaigns"

    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    volunteers_needed = Column(Integer, default=0)
    status = Column(String(50), nullable=False, default="active")
    # active / closed
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    org = relationship("User", foreign_keys=[org_id])
    registrations = relationship("VolunteerRegistration", back_populates="campaign")


# ---------------------------------------------------------------------------
# Phase 2 (Dec 2026) — healthcare ecosystem: doctors + appointments,
# pharmacy / lab / ambulance directories, vitals + reminders, family
# profiles, education library, help requests, caregivers.
#
# Guardrails (same as Phase 1): no diagnosis / treatment / dosage anywhere;
# no live bed / ICU / blood-stock / ambulance-availability claims; no organ
# matching or prices; no public phone numbers for donors or caregivers
# (contact goes through the app); every directory entry is admin-curated
# or user-entered and labelled demo where it is demo data.
# ---------------------------------------------------------------------------


class Doctor(Base):
    """A doctor in the directory. Admin-curated (admin creates them);
    verification means an admin checked the profile, NOT a PMDC check —
    the app never claims official registration verification."""

    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    specialty = Column(String(100), nullable=False, index=True)
    # e.g. Cardiology, Paediatrics, Gynaecology, Medicine, Surgery, Nephrology
    qualifications = Column(String(255), nullable=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    city = Column(String(100), nullable=False, default="Peshawar", index=True)
    phone = Column(String(50), nullable=True)
    # Clinic phone only — shown so patients can call the clinic, never a
    # personal number.
    days = Column(String(255), nullable=True)
    # e.g. "Mon, Wed, Fri"
    hours = Column(String(255), nullable=True)
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    hospital = relationship("Hospital")


class AppointmentRequest(Base):
    """A patient ASKS for an appointment — this is a request, not a booking.
    No slot is ever guaranteed; an admin (or hospital staff) confirms or
    declines, and the requester is notified."""

    __tablename__ = "appointment_requests"

    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    preferred_date = Column(String(20), nullable=True)
    # YYYY-MM-DD, kept as text so no timezone is implied
    preferred_time = Column(String(20), nullable=True)
    # e.g. "10:00 AM"
    reason = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending", index=True)
    # pending / confirmed / declined / cancelled / completed
    note = Column(Text, nullable=True)
    # note from whoever decided (admin / staff)
    decided_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    doctor = relationship("Doctor")
    user = relationship("User", foreign_keys=[user_id])
    decider = relationship("User", foreign_keys=[decided_by])


class Pharmacy(Base):
    """Admin-curated pharmacy directory. No stock claims, no prices, no
    online sale — a directory with contact info and hours only."""

    __tablename__ = "pharmacies"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False, default="Peshawar", index=True)
    address = Column(String(500), nullable=True)
    phone = Column(String(50), nullable=True)
    hours = Column(String(255), nullable=True)
    is_24h = Column(Boolean, default=False)
    services = Column(JSON, default=list)
    # e.g. ["Home delivery", "Blood pressure check"]
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class MedicineInfo(Base):
    """Educational medicine information — what a medicine is FOR, in plain
    language. NEVER a dosage, never a recommendation, never a substitute
    for a doctor or pharmacist. Admin-curated."""

    __tablename__ = "medicine_info"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False, index=True)
    category = Column(String(100), nullable=True)
    # e.g. pain relief, diabetes, blood pressure
    use_text = Column(Text, nullable=False)
    # plain-language purpose, e.g. "Used for fever and mild pain."
    important_notes = Column(Text, nullable=True)
    # e.g. "Do not take without a doctor's advice if you are pregnant."
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class Lab(Base):
    """Admin-curated diagnostic lab directory. Test lists are informational
    (which tests a lab offers); the app never interprets results and never
    auto-diagnoses from uploaded reports."""

    __tablename__ = "labs"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False, default="Peshawar", index=True)
    address = Column(String(500), nullable=True)
    phone = Column(String(50), nullable=True)
    hours = Column(String(255), nullable=True)
    home_sampling = Column(Boolean, default=False)
    tests = Column(JSON, default=list)
    # e.g. ["CBC", "Blood sugar", "Lipid profile"]
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class AmbulanceProvider(Base):
    """Ambulance / patient-transport directory. Static contact numbers only.
    The app NEVER shows a vehicle as available and NEVER promises a
    response time — for an emergency, call 1122 / 115 first."""

    __tablename__ = "ambulance_providers"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False, default="Peshawar", index=True)
    phone = Column(String(50), nullable=False)
    areas = Column(JSON, default=list)
    # areas served, e.g. ["Peshawar", "Charsadda"]
    provider_type = Column(String(50), nullable=False, default="ambulance")
    # ambulance / wheelchair_transport
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class VitalReading(Base):
    """A user-entered vital sign (blood pressure, sugar, weight). The user
    types their own readings; the app stores them and draws a trend — it
    never interprets them as a diagnosis."""

    __tablename__ = "vital_readings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    # null = the account holder themself; set = a family member
    kind = Column(String(50), nullable=False, index=True)
    # bp / sugar / weight
    systolic = Column(Integer, nullable=True)
    diastolic = Column(Integer, nullable=True)
    # blood pressure only
    value = Column(Float, nullable=True)
    # sugar (mg/dL) or weight (kg)
    unit = Column(String(20), nullable=True)
    recorded_at = Column(DateTime, nullable=False, default=_utcnow)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User")
    member = relationship("FamilyMember")


class HealthReminder(Base):
    """A user-set reminder: medicine, appointment, vaccination or checkup.
    The app only reminds — it never tells the user what medicine to take
    or what dose."""

    __tablename__ = "health_reminders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    kind = Column(String(50), nullable=False, default="medication")
    # medication / appointment / vaccination / checkup
    title = Column(String(255), nullable=False)
    remind_at = Column(DateTime, nullable=False)
    repeat = Column(String(20), nullable=False, default="once")
    # once / daily / weekly
    is_done = Column(Boolean, default=False)
    # Phase 3: when a web push was last sent for this reminder, so the
    # dispatch sweep never spams the same reminder twice in one day.
    last_pushed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")
    member = relationship("FamilyMember")


class FamilyMember(Base):
    """A family health profile, added by the account holder WITH the
    member's consent (consent_given must be true). Their vitals and
    reminders live under this profile; only the account holder sees them."""

    __tablename__ = "family_members"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)
    relation = Column(String(100), nullable=True)
    # mother / father / spouse / child / sibling / other
    birth_year = Column(Integer, nullable=True)
    blood_group = Column(String(5), nullable=True)
    notes = Column(Text, nullable=True)
    consent_given = Column(Boolean, default=False)
    consent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class EducationArticle(Base):
    """Health education library — general information in plain Urdu-first
    language. NOT medical advice; every article carries the disclaimer.
    Admin-curated; nothing here is presented as reviewed by a clinician
    unless an admin marks it so (the seed articles are unreviewed general
    information)."""

    __tablename__ = "education_articles"

    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)
    category = Column(String(100), nullable=False, index=True)
    # diabetes / blood_pressure / heart / kidney / liver / nutrition /
    # maternal_child / preventive / first_aid
    summary = Column(Text, nullable=True)
    body = Column(Text, nullable=False)
    language = Column(String(10), nullable=False, default="ur")
    # ur / en
    reviewed = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class HelpRequest(Base):
    """A community help request (transport to hospital, a wheelchair for a
    day, someone to accompany an elderly patient, help finding a lab...).
    Moderated like posts; NEVER exposes vulnerable people's private info —
    no phone numbers, contact goes through the app."""

    __tablename__ = "help_requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    kind = Column(String(50), nullable=False, default="other")
    # transport / wheelchair / accompany / lab / other
    city = Column(String(100), nullable=True)
    details = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="open", index=True)
    # open / fulfilled / cancelled
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class Caregiver(Base):
    """A caregiver listing (elderly / disability assistance). A user offers
    caregiving help; the listing shows skills and city only — NO phone
    number (contact through the app). Admin-verified badge is manual."""

    __tablename__ = "caregivers"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)
    city = Column(String(100), nullable=False, default="Peshawar")
    skills = Column(JSON, default=list)
    # e.g. ["Elderly care", "Wheelchair help", "Hospital visits"]
    availability = Column(String(255), nullable=True)
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class VolunteerRegistration(Base):
    __tablename__ = "volunteer_registrations"

    id = Column(Integer, primary_key=True)
    campaign_id = Column(Integer, ForeignKey("volunteer_campaigns.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), nullable=False, default="registered")
    # registered / confirmed / cancelled
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    campaign = relationship("VolunteerCampaign", back_populates="registrations")
    user = relationship("User")


# ---------------------------------------------------------------------------
# Phase 3 (Dec 2026) — intelligence: AI navigation assistant (rule-based,
# never clinical), web push subscriptions, donation log (donor recognition).
# ---------------------------------------------------------------------------


class AssistantMessage(Base):
    """One turn of the AI navigation assistant, stored per user so they can
    re-read past answers. The assistant is rule-based (keyword intents over
    the app's own verified content) — it never gives clinical answers, and
    red-flag messages are answered with an escalation card only."""

    __tablename__ = "assistant_messages"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)  # user / assistant
    body = Column(Text, nullable=False)
    intent = Column(String(100), nullable=True)  # assistant turns only
    red_flag = Column(Boolean, default=False)
    lang = Column(String(20), nullable=True)  # detected reply language
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User")


class PushSubscription(Base):
    """A browser Web Push subscription (one row per browser/device). The
    endpoint + keys come from the browser's Push API and are only usable
    with this server's VAPID keys — they are not secrets, but they are
    per-user data and are never exposed to other users."""

    __tablename__ = "push_subscriptions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    endpoint = Column(Text, nullable=False)
    p256dh = Column(String(255), nullable=False)
    auth = Column(String(255), nullable=False)
    user_agent = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User")


class DonationLog(Base):
    """One logged blood donation (Phase 1's log-donation only stored the
    latest date on the donor profile, so a count was impossible). One row
    per donation; the profile's last_donation_date is still updated too.
    Badges are computed from the count — thank-you markers, never targets:
    nothing here pressures anyone to donate before the 90-day safe
    interval (see donor_rules.SAFE_DONATION_INTERVAL_DAYS)."""

    __tablename__ = "donation_logs"

    id = Column(Integer, primary_key=True)
    donor_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    donation_date = Column(DateTime, nullable=False, default=_utcnow)
    created_at = Column(DateTime, default=_utcnow)

    donor = relationship("User")
