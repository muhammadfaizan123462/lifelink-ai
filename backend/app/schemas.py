"""Pydantic v2 request/response models for the LifeLink AI API.

Field names follow CONTRACT.md exactly. Response models are deliberately
tolerant (optional fields default to None) so a missing optional column on
an ORM object never breaks serialisation.
"""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ROLES = ("donor", "patient", "hospital_staff", "organization", "moderator", "admin")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
URGENCIES = ("low", "medium", "high", "critical")

Role = Literal["donor", "patient", "hospital_staff", "organization", "moderator", "admin"]
BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
Urgency = Literal["low", "medium", "high", "critical"]


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth
class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role
    city: Optional[str] = None
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(_Out):
    id: int
    name: str
    email: Optional[str] = None
    role: str
    city: Optional[str] = None
    phone: Optional[str] = None
    is_admin: bool = False
    is_verified: bool = False
    created_at: Optional[datetime] = None


class PublicUserOut(_Out):
    """Public-safe profile: name / role / city / verified ONLY."""

    id: int
    name: str
    role: str
    city: Optional[str] = None
    verified: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------- blood
class DonorProfileCreate(BaseModel):
    full_name: Optional[str] = None
    blood_group: BloodGroup
    city: str = Field(min_length=1)
    lat: Optional[float] = None
    lng: Optional[float] = None
    contact_preference: Literal["app", "phone", "email"] = "app"
    availability_status: Literal["available", "unavailable"] = "available"
    last_donation_date: Optional[datetime] = None
    consent_to_requests: bool = True


class DonorProfileOut(_Out):
    id: int
    user_id: int
    full_name: Optional[str] = None
    blood_group: str
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    availability_status: str = "available"
    last_donation_date: Optional[datetime] = None
    consent_to_requests: bool = True
    # When the donor may donate again under the 90-day rule (None when
    # already eligible). Computed by the API, never stored.
    available_from: Optional[datetime] = None


class PublicDonorOut(BaseModel):
    """Public donor search result — NO contact info of any kind."""

    id: int
    name: str
    blood_group: str
    city: Optional[str] = None
    availability_status: str = "available"
    distance_km: Optional[float] = None
    # Donors inside the 90-day waiting period are hidden from search, so
    # this is normally None here; it is populated for the donor's own
    # profile and for admin views.
    available_from: Optional[datetime] = None
    # Phase 3 — donor recognition: lifetime logged donations + thank-you
    # badges (computed from DonationLog). Badges are markers of thanks,
    # never targets: nothing here encourages donating before the 90-day
    # safe interval.
    donation_count: int = 0
    badges: list[str] = []


class BloodRequestCreate(BaseModel):
    patient_ref: str = Field(min_length=1, max_length=120)
    blood_group: BloodGroup
    units: int = Field(ge=1, le=20)
    hospital_id: Optional[int] = None
    hospital_name: Optional[str] = None
    department: Optional[str] = None
    city: str = Field(min_length=1)
    lat: Optional[float] = None
    lng: Optional[float] = None
    required_at: datetime
    urgency: Urgency = "medium"
    contact_person: str = Field(min_length=1)
    contact_phone: str = Field(min_length=1)
    document_url: Optional[str] = None


class BloodRequestOut(_Out):
    id: int
    requester_id: int
    patient_ref: Optional[str] = None
    blood_group: str
    units: int
    hospital_id: Optional[int] = None
    hospital_name: Optional[str] = None
    department: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    required_at: Optional[datetime] = None
    urgency: str
    contact_person: Optional[str] = None
    # Private: populated only for the requester, staff/admin, or a donor
    # who accepted this request. Otherwise None.
    contact_phone: Optional[str] = None
    document_url: Optional[str] = None
    status: str
    # Phase 1: auto-expiry. None on legacy rows until the migration runs.
    expires_at: Optional[datetime] = None
    reminder_sent_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class BloodResponseListOut(_Out):
    """One donor's response to a request, with the donor's display name.

    Returned only to the requester / staff / admin (or the responding
    donor themself) — never in public listings.
    """

    id: int
    request_id: int
    donor_id: Optional[int] = None
    donor_name: Optional[str] = None
    status: str
    responded_at: Optional[datetime] = None
    notes: Optional[str] = None


class BloodRespondRequest(BaseModel):
    # accepted / declined answer the invitation; completed marks a donation
    # the donor already accepted (sets their last-donation date).
    status: Literal["accepted", "declined", "completed"]
    notes: Optional[str] = None


class BloodDonorResponseOut(_Out):
    id: int
    request_id: int
    donor_id: int
    status: str
    responded_at: Optional[datetime] = None
    notes: Optional[str] = None


class BloodCloseRequest(BaseModel):
    status: Literal["fulfilled", "cancelled"]


class BloodHistoryOut(_Out):
    id: int
    request_id: int
    old_status: Optional[str] = None
    new_status: Optional[str] = None
    changed_by: Optional[int] = None
    changed_at: Optional[datetime] = None


# ---------------------------------------------------------------- hospitals
class HospitalCreate(BaseModel):
    name: str = Field(min_length=1)
    address: Optional[str] = None
    city: str = Field(min_length=1)
    lat: Optional[float] = None
    lng: Optional[float] = None
    phone: Optional[str] = None
    emergency_phone: Optional[str] = None
    departments: list[str] = []
    services: list[str] = []
    has_blood_bank: bool = False
    hours: Optional[str] = None


class HospitalUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    phone: Optional[str] = None
    emergency_phone: Optional[str] = None
    departments: Optional[list[str]] = None
    services: Optional[list[str]] = None
    has_blood_bank: Optional[bool] = None
    hours: Optional[str] = None


class HospitalOut(_Out):
    id: int
    name: str
    slug: Optional[str] = None
    is_verified: bool = False
    verification_status: str = "pending"
    address: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    phone: Optional[str] = None
    emergency_phone: Optional[str] = None
    departments: list[Any] = []
    services: list[Any] = []
    has_blood_bank: bool = False
    hours: Optional[str] = None
    # Phase 2: step-free / wheelchair access (admin-entered).
    wheelchair_accessible: bool = False
    is_demo: bool = False


class HospitalVerifyRequest(BaseModel):
    verification_status: Literal["verified", "rejected"] = "verified"
    doc_type: Optional[str] = "verification"
    notes: Optional[str] = None


class BloodInventoryItem(BaseModel):
    blood_group: BloodGroup
    units_available: int = Field(ge=0)
    status: Optional[Literal["available", "unavailable", "unconfirmed"]] = None


class SupplyInventoryItem(BaseModel):
    item_name: str = Field(min_length=1)
    category: Literal["equipment", "wheelchair", "oxygen", "supplies", "medicine"]
    quantity: int = Field(ge=0)
    status: Optional[Literal["available", "unavailable", "unconfirmed"]] = None


class InventoryUpdateRequest(BaseModel):
    blood: list[BloodInventoryItem] = []
    supplies: list[SupplyInventoryItem] = []


class BloodInventoryOut(_Out):
    id: int
    hospital_id: int
    blood_group: str
    units_available: int
    status: str
    verified_at: Optional[datetime] = None


class SupplyInventoryOut(_Out):
    id: int
    hospital_id: int
    item_name: str
    category: str
    quantity: int
    status: str
    verified_at: Optional[datetime] = None


class InventoryOut(BaseModel):
    hospital_id: int
    blood: list[BloodInventoryOut] = []
    supplies: list[SupplyInventoryOut] = []


class HospitalStaffAdd(BaseModel):
    user_id: int
    role_in_hospital: str = Field(min_length=1)


class HospitalStaffOut(_Out):
    id: int
    hospital_id: int
    user_id: int
    user_name: Optional[str] = None
    role_in_hospital: Optional[str] = None
    is_authorized: bool = False


class EmergencyCreate(BaseModel):
    emergency_type: str = Field(min_length=1)
    patient_location: str = Field(min_length=1)
    lat: Optional[float] = None
    lng: Optional[float] = None
    hospital_id: Optional[int] = None
    hospital_name: Optional[str] = None
    blood_group: Optional[BloodGroup] = None
    units: Optional[int] = Field(default=None, ge=1)
    supply_needed: Optional[str] = None
    contact_person: str = Field(min_length=1)
    contact_phone: str = Field(min_length=1)
    urgency: Urgency = "high"
    instructions: Optional[str] = None


class EmergencyStatusUpdate(BaseModel):
    status: Literal["open", "dispatched", "resolved", "cancelled"]


class EmergencyOut(_Out):
    id: int
    requester_id: int
    emergency_type: str
    patient_location: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    hospital_id: Optional[int] = None
    hospital_name: Optional[str] = None
    blood_group: Optional[str] = None
    units: Optional[int] = None
    supply_needed: Optional[str] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    urgency: str
    status: str
    instructions: Optional[str] = None
    created_at: Optional[datetime] = None
    notice: str = (
        "LifeLink AI is not an emergency service. For life-threatening "
        "emergencies call local emergency services (1122 in Pakistan) immediately."
    )


# ---------------------------------------------------------------- community
POST_CATEGORIES = (
    "blood_donation",
    "general_donations",
    "medical_assistance",
    "organ_donation_education",
    "healthcare_awareness",
    "patient_support",
    "volunteer_activities",
    "hospital_announcements",
    "ai_health_education",
)
PostCategory = Literal[
    "blood_donation",
    "general_donations",
    "medical_assistance",
    "organ_donation_education",
    "healthcare_awareness",
    "patient_support",
    "volunteer_activities",
    "hospital_announcements",
    "ai_health_education",
]


class CommentCreate(BaseModel):
    body: str = Field(min_length=1)
    parent_id: Optional[int] = None


class CommentOut(_Out):
    id: int
    post_id: int
    author_id: int
    author_name: Optional[str] = None
    parent_id: Optional[int] = None
    body: str
    created_at: Optional[datetime] = None


class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)
    category: PostCategory
    image_url: Optional[str] = None
    campaign_id: Optional[int] = None
    community_id: Optional[int] = None
    group_id: Optional[int] = None


class CommunityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: Literal["blood", "organ", "both"] = "both"
    city: Optional[str] = None
    description: Optional[str] = None


class CommunityOut(_Out):
    id: int
    name: str
    slug: str
    kind: str
    city: Optional[str] = None
    description: Optional[str] = None
    member_count: int = 0
    group_count: int = 0
    # Populated only when the caller is signed in; False for anonymous reads.
    is_member: bool = False
    is_demo: bool = False


class CommunityGroupCreate(BaseModel):
    community_id: int
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None


class GroupOut(_Out):
    id: int
    community_id: int
    community_name: Optional[str] = None
    name: str
    description: Optional[str] = None
    member_count: int = 0
    is_member: bool = False
    is_demo: bool = False


class CommunityDetailOut(CommunityOut):
    groups: list[GroupOut] = []
    is_member: bool = False


class PostOut(_Out):
    id: int
    author_id: int
    author_name: Optional[str] = None
    # Phase 2: admin-granted "verified volunteer" badge on the author.
    author_is_verified: bool = False
    category: str
    title: str
    body: str
    image_url: Optional[str] = None
    campaign_id: Optional[int] = None
    community_id: Optional[int] = None
    community_name: Optional[str] = None
    community_kind: Optional[str] = None
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    status: str
    is_verified_campaign: bool = False
    likes_count: int = 0
    comments_count: int = 0
    shares_count: int = 0
    created_at: Optional[datetime] = None
    review_note: Optional[str] = None
    # Populated only by GET /community/posts/{id} (the detail page renders
    # this list); the feed list endpoint leaves it None to stay light.
    comments: Optional[list[CommentOut]] = None


class ReportCreate(BaseModel):
    reason: str = Field(min_length=1)
    details: Optional[str] = None


class CampaignCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    category: str = Field(min_length=1)
    city: str = Field(min_length=1)
    start_date: datetime
    end_date: datetime
    volunteers_needed: int = Field(ge=1)


class CampaignOut(_Out):
    id: int
    org_id: int
    org_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    city: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    volunteers_needed: int = 0
    volunteers_registered: int = 0
    status: str = "active"
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------- chat
class ConversationCreate(BaseModel):
    participant_id: int
    context_type: Optional[str] = None
    context_id: Optional[int] = None


class ConversationOut(_Out):
    id: int
    participants: list[PublicUserOut] = []
    context_type: Optional[str] = None
    context_id: Optional[int] = None
    last_message: Optional[str] = None
    unread_count: int = 0
    created_at: Optional[datetime] = None


class MessageCreate(BaseModel):
    body: str = Field(min_length=1)
    attachment_url: Optional[str] = None
    attachment_type: Optional[Literal["image", "pdf"]] = None

    @field_validator("attachment_type", mode="before")
    @classmethod
    def _infer_type(cls, v, info):
        if v:
            return v
        url = (info.data or {}).get("attachment_url") or ""
        low = url.lower()
        if low.endswith(".pdf"):
            return "pdf"
        if any(low.endswith(e) for e in (".jpg", ".jpeg", ".png", ".gif", ".webp")):
            return "image"
        return v


class MessageOut(_Out):
    id: int
    conversation_id: int
    sender_id: int
    sender_name: Optional[str] = None
    body: str
    attachment_url: Optional[str] = None
    attachment_type: Optional[str] = None
    is_read: bool = False
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------- matching
class MatchItemOut(BaseModel):
    kind: str
    id: int
    title: str
    city: Optional[str] = None
    distance_km: Optional[float] = None
    match_reasons: list[str] = []
    extra: dict[str, Any] = {}


class OrganReferralOut(BaseModel):
    institutions: list[dict[str, str]]
    guidance: str
    note: str = (
        "LifeLink AI does not match organ donors with recipients. "
        "Organ donation in Pakistan is arranged only through authorised "
        "transplant institutions."
    )


# ---------------------------------------------------------------- admin
class ResolveReportRequest(BaseModel):
    action: Literal["dismiss", "review", "action"]
    notes: Optional[str] = None


class AdminVerificationOut(BaseModel):
    kind: Literal["hospital", "organization", "donor"]
    id: int
    name: str
    status: str
    city: Optional[str] = None
    created_at: Optional[datetime] = None


class AuditLogOut(_Out):
    id: int
    actor_id: Optional[int] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    details: Optional[dict[str, Any]] = None
    created_at: Optional[datetime] = None


class AdminStatsOut(BaseModel):
    users: int = 0
    donors: int = 0
    hospitals: int = 0
    open_blood_requests: int = 0
    posts: int = 0
    open_reports: int = 0
    screenings: int = 0
    marketplace_items: int = 0
    conversations: int = 0
    organ_consents: int = 0


# ---------------------------------------------------------------- health lab
class ScreenRequest(BaseModel):
    answers: dict[str, Any]


class ScreenerOut(BaseModel):
    id: str
    name: str
    description: str
    questions_count: int
    questions: list[dict[str, Any]] = []
    disclaimer: str = "Preliminary result only — not a diagnosis"


class ScreenResultOut(BaseModel):
    screening_id: int
    screener_id: str
    band: Literal["low", "moderate", "high"]
    result_text: str
    recommendations: list[str] = []
    disclaimer: str = "Preliminary result only — not a diagnosis"
    doctor_review_available: bool = True
    doctor_review_requested: bool = False


class HealthScreeningOut(_Out):
    id: int
    user_id: int
    screener_id: str
    answers: Optional[dict[str, Any]] = None
    result_band: Optional[str] = None
    result_text: Optional[str] = None
    doctor_review_requested: bool = False
    doctor_review_status: Optional[str] = None
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------- marketplace
class MarketplaceItemCreate(BaseModel):
    title: str = Field(min_length=1)
    category: str = Field(min_length=1)
    description: Optional[str] = None
    condition: Optional[str] = None
    city: str = Field(min_length=1)
    lat: Optional[float] = None
    lng: Optional[float] = None
    image_url: Optional[str] = None


class MarketplaceItemOut(_Out):
    id: int
    donor_id: int
    donor_name: Optional[str] = None
    title: str
    category: Optional[str] = None
    description: Optional[str] = None
    condition: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    status: str
    image_url: Optional[str] = None
    # Phase 2 safeguards: listings expire 30 days after creation.
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class MarketplaceRequestCreate(BaseModel):
    message: Optional[str] = None


class MarketplaceRequestOut(_Out):
    id: int
    item_id: int
    item_title: Optional[str] = None
    requester_id: int
    requester_name: Optional[str] = None
    donor_id: Optional[int] = None
    message: Optional[str] = None
    status: str
    handover_status: Optional[str] = None
    handover_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------- organ
class OrganRegisterRequest(BaseModel):
    consent_status: Literal["interested", "registered"] = "interested"
    # "free" = free donation, "sadqa" = donation as charity. These are the
    # only lawful forms — no money is ever involved.
    donation_intent: Optional[Literal["free", "sadqa"]] = None
    institution: Optional[str] = None
    notes: Optional[str] = None


class OrganConsentOut(_Out):
    id: int
    user_id: int
    consent_status: str
    donation_intent: Optional[str] = None
    consent_recorded_at: Optional[datetime] = None
    referred_institution: Optional[str] = None
    notes: Optional[str] = None


# ---------------------------------------------------------------- disease predict (ML)
class DiseasePredictRequest(BaseModel):
    inputs: dict[str, Any]


class TopFeatureOut(BaseModel):
    key: str
    label: str
    value: float
    contribution: float


class DiseasePredictOut(BaseModel):
    disease_id: str
    name: str
    probability: float
    predicted_class: str
    risk_band: Literal["low", "moderate", "high"]
    top_features: list[TopFeatureOut] = []
    test_accuracy: Optional[float] = None
    balanced_accuracy: Optional[float] = None
    dataset_source: Optional[str] = None
    disclaimer: str = "Preliminary result only — not a diagnosis"


class DiseaseModelOut(BaseModel):
    disease_id: str
    name: str
    description: str
    type: Literal["ml", "rule_based", "symptom_model"]
    test_accuracy: Optional[float] = None
    balanced_accuracy: Optional[float] = None
    dataset_source: Optional[str] = None
    features: Optional[list[dict[str, Any]]] = None
    screener_id: Optional[str] = None
    symptoms: Optional[list[str]] = None
    notes: Optional[str] = None


class SymptomPredictRequest(BaseModel):
    symptoms: list[str]


class SymptomPredictOut(BaseModel):
    symptoms_used: list[str] = []
    ranked: list[dict[str, Any]] = []
    test_accuracy: Optional[float] = None
    balanced_accuracy: Optional[float] = None
    dataset_source: Optional[str] = None
    model_type: Optional[str] = None
    disclaimer: str = "Preliminary result only — not a diagnosis"
    data_note: Optional[str] = None


# ---------------------------------------------------------------- Phase 1
# Trust + blood loop (Dec 2026): verification requests, trust reports,
# notification preferences, emergency contacts + emergency profile,
# donor availability / log donation.
class DonorAvailabilityUpdate(BaseModel):
    availability_status: Literal["available", "unavailable"]
    last_donation_date: Optional[datetime] = None


class LogDonationRequest(BaseModel):
    # Defaults to today when omitted. Must not be in the future.
    donation_date: Optional[datetime] = None


class TrustReportCreate(BaseModel):
    target_type: Literal["blood_request", "blood_donor", "emergency_request", "user", "marketplace_item"]
    target_id: int
    reason: str = Field(min_length=1, max_length=255)
    details: Optional[str] = Field(default=None, max_length=2000)


class TrustReportOut(_Out):
    id: int
    reporter_id: Optional[int] = None
    reporter_name: Optional[str] = None
    target_type: str
    target_id: int
    target_label: Optional[str] = None
    reason: str
    details: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None


class TrustReportResolveRequest(BaseModel):
    action: Literal["dismiss", "review", "action"]
    notes: Optional[str] = None


class VerificationRequestCreate(BaseModel):
    kind: Literal["donor", "hospital", "organization", "volunteer"]
    # hospital id when kind == "hospital"; ignored otherwise (donor/org/
    # volunteer always refer to the caller themself).
    subject_id: Optional[int] = None
    document_url: Optional[str] = None
    note: Optional[str] = Field(default=None, max_length=1000)


class VerificationRequestOut(_Out):
    id: int
    user_id: int
    user_name: Optional[str] = None
    kind: str
    subject_id: Optional[int] = None
    subject_label: Optional[str] = None
    document_url: Optional[str] = None
    note: Optional[str] = None
    status: str
    review_note: Optional[str] = None
    created_at: Optional[datetime] = None


class VerificationRequestReview(BaseModel):
    decision: Literal["approve", "reject"]
    review_note: Optional[str] = Field(default=None, max_length=1000)


class NotificationPreferencesOut(_Out):
    user_id: int
    blood_requests: bool = True
    donor_invitations: bool = True
    verification_updates: bool = True
    community: bool = True
    reminders: bool = True
    # Phase 3: browser (web push) notifications for reminders.
    web_push: bool = False


class NotificationPreferencesUpdate(BaseModel):
    blood_requests: Optional[bool] = None
    donor_invitations: Optional[bool] = None
    verification_updates: Optional[bool] = None
    community: Optional[bool] = None
    reminders: Optional[bool] = None
    web_push: Optional[bool] = None


class EmergencyContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=7, max_length=30)
    relation: Optional[str] = Field(default=None, max_length=100)
    is_whatsapp: bool = True


class EmergencyContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, min_length=7, max_length=30)
    relation: Optional[str] = Field(default=None, max_length=100)
    is_whatsapp: Optional[bool] = None


class EmergencyContactOut(_Out):
    id: int
    user_id: int
    name: str
    phone: str
    relation: Optional[str] = None
    is_whatsapp: bool = True


class EmergencyProfileUpsert(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=200)
    blood_group: Optional[BloodGroup] = None
    allergies: Optional[str] = Field(default=None, max_length=2000)
    medications: Optional[str] = Field(default=None, max_length=2000)
    preferred_hospital: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = Field(default=None, max_length=2000)
    # The user must explicitly consent before the profile is stored.
    consent_given: bool = False


class EmergencyProfileOut(_Out):
    user_id: int
    full_name: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None
    preferred_hospital: Optional[str] = None
    notes: Optional[str] = None
    consent_given: bool = False
    consent_at: Optional[datetime] = None


# ---------------------------------------------------------------- Phase 2:
# healthcare ecosystem (doctors + appointments, directories, vitals,
# reminders, family profiles, education, help requests, caregivers).
SPECIALTIES = (
    "Cardiology", "Paediatrics", "Gynaecology", "Medicine", "Surgery",
    "Nephrology", "Orthopaedics", "Dermatology", "Ophthalmology", "ENT",
    "Psychiatry", "Dentistry",
)


class DoctorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    specialty: str = Field(min_length=1, max_length=100)
    qualifications: Optional[str] = Field(default=None, max_length=255)
    hospital_id: Optional[int] = None
    city: str = Field(default="Peshawar", max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    days: Optional[str] = Field(default=None, max_length=255)
    hours: Optional[str] = Field(default=None, max_length=255)
    # Admin-only endpoint: an admin may mark the entry verified on create.
    is_verified: bool = False


class DoctorOut(_Out):
    id: int
    name: str
    specialty: str
    qualifications: Optional[str] = None
    hospital_id: Optional[int] = None
    hospital_name: Optional[str] = None
    city: str
    phone: Optional[str] = None
    days: Optional[str] = None
    hours: Optional[str] = None
    is_verified: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


class AppointmentCreate(BaseModel):
    doctor_id: int
    preferred_date: Optional[str] = Field(default=None, max_length=20)
    preferred_time: Optional[str] = Field(default=None, max_length=20)
    reason: Optional[str] = Field(default=None, max_length=2000)


class AppointmentDecide(BaseModel):
    decision: Literal["confirmed", "declined"]
    note: Optional[str] = Field(default=None, max_length=2000)


class AppointmentOut(_Out):
    id: int
    doctor_id: int
    doctor_name: Optional[str] = None
    doctor_specialty: Optional[str] = None
    hospital_name: Optional[str] = None
    user_id: int
    user_name: Optional[str] = None
    preferred_date: Optional[str] = None
    preferred_time: Optional[str] = None
    reason: Optional[str] = None
    status: str
    note: Optional[str] = None
    created_at: Optional[datetime] = None


class PharmacyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    city: str = Field(default="Peshawar", max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    phone: Optional[str] = Field(default=None, max_length=50)
    hours: Optional[str] = Field(default=None, max_length=255)
    is_24h: bool = False
    services: list[str] = []
    is_verified: bool = False


class PharmacyOut(_Out):
    id: int
    name: str
    city: str
    address: Optional[str] = None
    phone: Optional[str] = None
    hours: Optional[str] = None
    is_24h: bool = False
    services: list[Any] = []
    is_verified: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


class MedicineInfoOut(_Out):
    id: int
    name: str
    category: Optional[str] = None
    use_text: str
    important_notes: Optional[str] = None
    is_demo: bool = False


class LabCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    city: str = Field(default="Peshawar", max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    phone: Optional[str] = Field(default=None, max_length=50)
    hours: Optional[str] = Field(default=None, max_length=255)
    home_sampling: bool = False
    tests: list[str] = []
    is_verified: bool = False


class LabOut(_Out):
    id: int
    name: str
    city: str
    address: Optional[str] = None
    phone: Optional[str] = None
    hours: Optional[str] = None
    home_sampling: bool = False
    tests: list[Any] = []
    is_verified: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


class AmbulanceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    city: str = Field(default="Peshawar", max_length=100)
    phone: str = Field(min_length=3, max_length=50)
    areas: list[str] = []
    provider_type: Literal["ambulance", "wheelchair_transport"] = "ambulance"
    is_verified: bool = False


class AmbulanceOut(_Out):
    id: int
    name: str
    city: str
    phone: str
    areas: list[Any] = []
    provider_type: str
    is_verified: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


class VitalCreate(BaseModel):
    kind: Literal["bp", "sugar", "weight"]
    member_id: Optional[int] = None
    systolic: Optional[int] = Field(default=None, ge=40, le=300)
    diastolic: Optional[int] = Field(default=None, ge=20, le=200)
    value: Optional[float] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, max_length=20)
    recorded_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class VitalOut(_Out):
    id: int
    user_id: int
    member_id: Optional[int] = None
    member_name: Optional[str] = None
    kind: str
    systolic: Optional[int] = None
    diastolic: Optional[int] = None
    value: Optional[float] = None
    unit: Optional[str] = None
    recorded_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None


class ReminderCreate(BaseModel):
    kind: Literal["medication", "appointment", "vaccination", "checkup"] = "medication"
    member_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=255)
    remind_at: datetime
    repeat: Literal["once", "daily", "weekly"] = "once"


class ReminderOut(_Out):
    id: int
    user_id: int
    member_id: Optional[int] = None
    member_name: Optional[str] = None
    kind: str
    title: str
    remind_at: datetime
    repeat: str
    is_done: bool = False
    created_at: Optional[datetime] = None


class FamilyMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    relation: Optional[str] = Field(default=None, max_length=100)
    birth_year: Optional[int] = Field(default=None, ge=1900, le=2100)
    blood_group: Optional[BloodGroup] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    # The member must consent to their data being stored by this account.
    consent_given: bool = False


class FamilyMemberOut(_Out):
    id: int
    user_id: int
    name: str
    relation: Optional[str] = None
    birth_year: Optional[int] = None
    blood_group: Optional[str] = None
    notes: Optional[str] = None
    consent_given: bool = False
    consent_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class EducationArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    category: str = Field(min_length=1, max_length=100)
    summary: Optional[str] = Field(default=None, max_length=2000)
    body: str = Field(min_length=1)
    language: Literal["ur", "en"] = "ur"


class EducationArticleOut(_Out):
    id: int
    title: str
    category: str
    summary: Optional[str] = None
    body: Optional[str] = None
    language: str
    reviewed: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


class HelpRequestCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    kind: Literal["transport", "wheelchair", "accompany", "lab", "other"] = "other"
    city: Optional[str] = Field(default=None, max_length=100)
    details: Optional[str] = Field(default=None, max_length=2000)


class HelpRequestOut(_Out):
    id: int
    user_id: int
    user_name: Optional[str] = None
    title: str
    kind: str
    city: Optional[str] = None
    details: Optional[str] = None
    status: str
    is_demo: bool = False
    created_at: Optional[datetime] = None


class CaregiverCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    city: str = Field(default="Peshawar", max_length=100)
    skills: list[str] = []
    availability: Optional[str] = Field(default=None, max_length=255)


class CaregiverOut(_Out):
    id: int
    user_id: int
    name: str
    city: str
    skills: list[Any] = []
    availability: Optional[str] = None
    is_verified: bool = False
    is_demo: bool = False
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------- Phase 3
# AI navigation assistant (rule-based), health timeline, admin analytics,
# web push, privacy centre, donor recognition.


class AssistantAsk(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    # The UI language the user is browsing in ('ur' / 'en' / 'ps' /
    # 'ur-roman'). The assistant also detects the message's own language
    # and answers in that when it is confident.
    lang: Optional[str] = Field(default=None, max_length=20)


class AssistantAnswer(BaseModel):
    answer: str
    intent: str
    lang: str
    # Where the answer came from: "kb" (rule-based knowledge base —
    # red-flag, clinical refusal, or a matched intent), "gemini" (the
    # LLM fallback answered), or "fallback" (Gemini was unavailable or
    # its reply failed the dose post-filter, so the KB fallback text
    # was returned instead).
    source: str = "kb"
    # True when the message matched a red-flag (urgent symptom) pattern:
    # the answer is ONLY the escalation card (call 1122 / 115 now).
    red_flag: bool = False
    # Suggested in-app pages for this intent, e.g. {"label": "...",
    # "to": "/doctors"}. Labels are returned in the answer language.
    links: list[dict] = []


class AssistantMessageOut(_Out):
    id: int
    role: str
    body: str
    intent: Optional[str] = None
    red_flag: bool = False
    lang: Optional[str] = None
    created_at: Optional[datetime] = None


class TimelineItemOut(BaseModel):
    kind: str
    # screening / vital / reminder / appointment / blood_request /
    # donation_response / donation
    date: Optional[datetime] = None
    title: str
    detail: Optional[str] = None
    status: Optional[str] = None
    link: Optional[str] = None
    member_name: Optional[str] = None


class AnalyticsOut(BaseModel):
    requests_by_city: list[dict] = []
    fulfilment: dict = {}
    monthly: list[dict] = []
    donors_by_group: list[dict] = []
    appointments_by_status: list[dict] = []
    reminders_due: int = 0
    push: dict = {}


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2000)
    p256dh: str = Field(min_length=1, max_length=500)
    auth: str = Field(min_length=1, max_length=500)


class PushStatusOut(BaseModel):
    vapid_configured: bool = False
    public_key: Optional[str] = None
    subscribed: bool = False
    subscriptions: int = 0


class DonorBadgesOut(BaseModel):
    donation_count: int = 0
    badges: list[str] = []
    eligible: bool = False
    available_from: Optional[datetime] = None
