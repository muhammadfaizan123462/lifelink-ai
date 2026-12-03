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
    # available / reserved / donated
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
