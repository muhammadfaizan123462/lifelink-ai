"""Seed demo data for LifeLink AI (Peshawar-based, ALL fictional, DEMO-labelled).

Idempotent: seed_demo_data(db) does nothing if users already exist.
All seeded records are fictional and flagged is_demo=True where the model
has that field. Password for every demo account: Demo1234!
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import get_password_hash
from app.models import (
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    BloodInventory,
    BloodRequestStatusHistory,
    CommunityComment,
    CommunityPost,
    CommunityReport,
    EmergencyAssistanceRequest,
    Hospital,
    HospitalDepartment,
    HospitalStaff,
    MedicalSupplyInventory,
    MarketplaceItem,
    MarketplaceRequest,
    OrganConsent,
    User,
    UserProfile,
    VolunteerCampaign,
    VolunteerRegistration,
)

DEMO_PASSWORD = "Demo1234!"

# Authorized transplant institutions — DEMO referral list only (no matching).
ORGAN_INSTITUTIONS = [
    {"name": "SIUT Karachi (demo referral)", "city": "Karachi",
     "note": "Demo referral only — contact the institution directly for real organ donation."},
    {"name": "Shaukat Khanum (demo referral)", "city": "Lahore",
     "note": "Demo referral only — contact the institution directly for real organ donation."},
    {"name": "PKLI Lahore (demo referral)", "city": "Lahore",
     "note": "Demo referral only — contact the institution directly for real organ donation."},
]

DEMO_ACCOUNTS = [
    # (email, name, role, city, phone, is_admin, is_verified)
    ("admin@lifelink.demo", "Demo Admin", "admin", "Peshawar", "0300-0000001", True, True),
    ("mod@lifelink.demo", "Demo Moderator", "moderator", "Peshawar", "0300-0000002", False, True),
    ("staff@lrh.demo", "LRH Staff Member", "hospital_staff", "Peshawar", "0300-0000003", False, True),
    ("staff@kth.demo", "KTH Staff Member (DEMO)", "hospital_staff", "Peshawar", "0300-0000008", False, True),
    ("staff@hmc.demo", "HMC Staff Member (DEMO)", "hospital_staff", "Peshawar", "0300-0000009", False, True),
    ("donor1@lifelink.demo", "Ahmed Khan (DEMO)", "donor", "Peshawar", "0300-0000004", False, True),
    ("donor2@lifelink.demo", "Fatima Bibi (DEMO)", "donor", "Peshawar", "0300-0000005", False, True),
    ("patient@lifelink.demo", "Bilal Ahmed (DEMO)", "patient", "Peshawar", "0300-0000006", False, False),
    ("org@lifelink.demo", "Hope Welfare Org (DEMO)", "organization", "Peshawar", "0300-0000007", False, True),
]

EXTRA_DONORS = [
    # (email, name, blood_group, city, lat, lng, availability)
    ("donor3@lifelink.demo", "Usman Ali (DEMO)", "B+", "Peshawar", 34.0100, 71.5800, "available"),
    ("donor4@lifelink.demo", "Ayesha Gul (DEMO)", "AB-", "Mardan", 34.2000, 72.0500, "available"),
    ("donor5@lifelink.demo", "Khan Muhammad (DEMO)", "O-", "Nowshera", 34.0100, 71.9800, "unavailable"),
    ("donor6@lifelink.demo", "Sana Jan (DEMO)", "A+", "Peshawar", 34.0200, 71.5400, "available"),
    ("donor7@lifelink.demo", "Tariq Aziz (DEMO)", "B-", "Peshawar", 34.0050, 71.5600, "available"),
    ("donor8@lifelink.demo", "Maryam Shah (DEMO)", "AB+", "Mardan", 34.1900, 72.0400, "unavailable"),
]


def _now():
    return datetime.now(timezone.utc)


def _days_ago(days: int):
    return _now() - timedelta(days=days)


def _get_or_create_user(db: Session, email, name, role, city, phone,
                        is_admin=False, is_verified=False):
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    user = User(
        name=name, email=email, password_hash=get_password_hash(DEMO_PASSWORD),
        role=role, city=city, phone=phone, is_admin=is_admin,
        is_verified=is_verified, is_demo=True,
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, city=city, phone=phone, is_verified=is_verified))
    return user


def seed_demo_data(db: Session) -> dict:
    """Seed all demo data. Idempotent — returns early if users already exist."""
    if db.query(User).count() > 0:
        return {"seeded": False, "reason": "users already exist"}

    users = {}
    for email, name, role, city, phone, is_admin, is_verified in DEMO_ACCOUNTS:
        users[email] = _get_or_create_user(
            db, email, name, role, city, phone, is_admin, is_verified)

    admin = users["admin@lifelink.demo"]
    mod = users["mod@lifelink.demo"]
    staff_user = users["staff@lrh.demo"]
    kth_staff_user = users["staff@kth.demo"]
    hmc_staff_user = users["staff@hmc.demo"]
    donor1 = users["donor1@lifelink.demo"]
    donor2 = users["donor2@lifelink.demo"]
    patient = users["patient@lifelink.demo"]
    org = users["org@lifelink.demo"]

    # --- Hospitals -------------------------------------------------------
    hospital_specs = [
        {
            "name": "Lady Reading Hospital", "slug": "lady-reading-hospital",
            "verified": True, "address": "Grand Trunk Road, Peshawar",
            "city": "Peshawar", "lat": 34.0080, "lng": 71.5780,
            "phone": "091-9211430", "emergency_phone": "091-9211431",
            "departments": ["Emergency", "Surgery", "Medicine", "Paediatrics",
                            "Gynaecology", "Orthopaedics", "Blood Bank"],
            "services": ["Emergency Care", "Blood Bank", "Surgery", "Dialysis",
                         "Radiology", "Laboratory"],
            "has_blood_bank": True,
        },
        {
            "name": "Khyber Teaching Hospital", "slug": "khyber-teaching-hospital",
            "verified": True, "address": "University Road, Peshawar",
            "city": "Peshawar", "lat": 34.0151, "lng": 71.5249,
            "phone": "091-9224200", "emergency_phone": "091-9224201",
            "departments": ["Emergency", "Medicine", "Surgery", "Cardiology",
                            "Nephrology", "Blood Bank"],
            "services": ["Emergency Care", "Blood Bank", "Cardiology",
                         "Dialysis", "Laboratory"],
            "has_blood_bank": True,
        },
        {
            "name": "Hayatabad Medical Complex", "slug": "hayatabad-medical-complex",
            "verified": False, "address": "Phase 4, Hayatabad, Peshawar",
            "city": "Peshawar", "lat": 33.9980, "lng": 71.4450,
            "phone": "091-9217140", "emergency_phone": None,
            "departments": ["Emergency", "Medicine", "Surgery", "Paediatrics"],
            "services": ["Emergency Care", "Outpatient Clinics", "Laboratory"],
            "has_blood_bank": False,
        },
    ]
    hospitals = {}
    for spec in hospital_specs:
        h = Hospital(
            name=spec["name"], slug=spec["slug"],
            is_verified=spec["verified"],
            verification_status="verified" if spec["verified"] else "pending",
            address=spec["address"], city=spec["city"],
            lat=spec["lat"], lng=spec["lng"], phone=spec["phone"],
            emergency_phone=spec["emergency_phone"],
            departments=spec["departments"], services=spec["services"],
            has_blood_bank=spec["has_blood_bank"],
            hours="24 hours", last_updated_at=_now(), is_demo=True,
        )
        db.add(h)
        db.flush()
        hospitals[spec["slug"]] = h
        for dept in spec["departments"]:
            db.add(HospitalDepartment(
                hospital_id=h.id, name=dept,
                description=f"{dept} department at {spec['name']} (DEMO)."))
    lrh = hospitals["lady-reading-hospital"]
    kth = hospitals["khyber-teaching-hospital"]
    hmc = hospitals["hayatabad-medical-complex"]

    # At least one staff member per hospital, so no hospital dashboard
    # shows Staff (0). (Previously only LRH had a staff row.)
    db.add(HospitalStaff(hospital_id=lrh.id, user_id=staff_user.id,
                         role_in_hospital="Blood Bank Coordinator",
                         is_authorized=True))
    db.add(HospitalStaff(hospital_id=kth.id, user_id=kth_staff_user.id,
                         role_in_hospital="Blood Bank Coordinator",
                         is_authorized=True))
    db.add(HospitalStaff(hospital_id=hmc.id, user_id=hmc_staff_user.id,
                         role_in_hospital="Duty Medical Officer",
                         is_authorized=True))

    # --- Blood inventory: MIXED states, explicit verified_at -------------
    # (hospital, group, units, status, verified_at)
    inventory_rows = [
        (lrh, "O+", 12, "available", _days_ago(1)),
        (lrh, "O-", 4, "available", _days_ago(1)),
        (lrh, "A+", 8, "available", _days_ago(2)),
        (lrh, "A-", 0, "unavailable", _days_ago(1)),
        (lrh, "B+", 6, "available", _days_ago(3)),
        (lrh, "B-", 0, "unconfirmed", None),
        (lrh, "AB+", 2, "available", _days_ago(5)),
        (lrh, "AB-", 0, "unconfirmed", None),
        (kth, "O+", 5, "available", _days_ago(2)),
        (kth, "O-", 0, "unavailable", _days_ago(2)),
        (kth, "A+", 3, "available", _days_ago(4)),
        (kth, "A-", 1, "available", _days_ago(1)),
        (kth, "B+", 0, "unconfirmed", None),
        (kth, "B-", 2, "available", _days_ago(6)),
        (kth, "AB+", 0, "unavailable", _days_ago(3)),
        (kth, "AB-", 0, "unconfirmed", None),
        (hmc, "O+", 0, "unconfirmed", None),
        (hmc, "A+", 0, "unconfirmed", None),
        (hmc, "B+", 0, "unconfirmed", None),
    ]
    for hosp, group, units, status, verified_at in inventory_rows:
        db.add(BloodInventory(
            hospital_id=hosp.id, blood_group=group, units_available=units,
            status=status, verified_at=verified_at, updated_by=staff_user.id))

    # --- Medical supplies (wheelchairs, oxygen, etc.) --------------------
    supply_rows = [
        (lrh, "Wheelchair (manual)", "wheelchair", 6, "available", _days_ago(1)),
        (lrh, "Oxygen cylinder", "oxygen", 10, "available", _days_ago(1)),
        (lrh, "Oxygen concentrator", "oxygen", 2, "unavailable", _days_ago(2)),
        (lrh, "Crutches (pair)", "equipment", 15, "available", _days_ago(3)),
        (lrh, "Hospital bed", "equipment", 3, "available", _days_ago(4)),
        (kth, "Wheelchair (manual)", "wheelchair", 4, "available", _days_ago(2)),
        (kth, "Oxygen cylinder", "oxygen", 0, "unavailable", _days_ago(2)),
        (kth, "Surgical gloves (boxes)", "supplies", 40, "available", _days_ago(5)),
        (hmc, "Wheelchair (manual)", "wheelchair", 0, "unconfirmed", None),
        (hmc, "Oxygen cylinder", "oxygen", 0, "unconfirmed", None),
        (hmc, "Paracetamol tablets", "medicine", 0, "unconfirmed", None),
    ]
    for hosp, name, cat, qty, status, verified_at in supply_rows:
        db.add(MedicalSupplyInventory(
            hospital_id=hosp.id, item_name=name, category=cat, quantity=qty,
            status=status, verified_at=verified_at, updated_by=staff_user.id))

    # --- Donors: 8 across all blood groups -------------------------------
    donor_profiles = [
        (donor1, "Ahmed Khan (DEMO)", "O+", "Peshawar", 34.0085, 71.5790, "available"),
        (donor2, "Fatima Bibi (DEMO)", "A-", "Peshawar", 34.0120, 71.5600, "available"),
    ]
    for user, name, group, city, lat, lng, avail in donor_profiles:
        db.add(BloodDonorProfile(
            user_id=user.id, full_name=name, blood_group=group, city=city,
            lat=lat, lng=lng, contact_preference="app",
            availability_status=avail,
            last_donation_date=_days_ago(90) if avail == "available" else None,
            consent_to_requests=True, is_active=True, is_demo=True))
    for email, name, group, city, lat, lng, avail in EXTRA_DONORS:
        u = _get_or_create_user(db, email, name, "donor", city, "0300-0000100")
        users[email] = u
        db.add(BloodDonorProfile(
            user_id=u.id, full_name=name, blood_group=group, city=city,
            lat=lat, lng=lng, contact_preference="app",
            availability_status=avail,
            last_donation_date=_days_ago(120) if avail == "available" else None,
            consent_to_requests=True, is_active=True, is_demo=True))

    # --- Blood requests ----------------------------------------------------
    req1 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="Patient ref DEMO-001",
        blood_group="O+", units=2, hospital_id=lrh.id,
        hospital_name="Lady Reading Hospital", department="Emergency",
        city="Peshawar", lat=34.0080, lng=71.5780,
        required_at=_now() + timedelta(hours=6), urgency="critical",
        contact_person="Bilal Ahmed (DEMO)", contact_phone="0300-0000006",
        status="open", is_demo=True)
    req2 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="Patient ref DEMO-002",
        blood_group="A-", units=1, hospital_id=kth.id,
        hospital_name="Khyber Teaching Hospital", department="Surgery",
        city="Peshawar", lat=34.0151, lng=71.5249,
        required_at=_now() + timedelta(days=1), urgency="high",
        contact_person="Bilal Ahmed (DEMO)", contact_phone="0300-0000006",
        status="open", is_demo=True)
    req3 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="Patient ref DEMO-003",
        blood_group="B+", units=1, hospital_id=lrh.id,
        hospital_name="Lady Reading Hospital", department="Medicine",
        city="Peshawar", lat=34.0080, lng=71.5780,
        required_at=_days_ago(2), urgency="medium",
        contact_person="Bilal Ahmed (DEMO)", contact_phone="0300-0000006",
        status="fulfilled", is_demo=True)
    db.add_all([req1, req2, req3])
    db.flush()
    db.add_all([
        BloodDonorResponse(request_id=req1.id, donor_id=donor1.id,
                           status="accepted", responded_at=_days_ago(0),
                           notes="Can donate this evening (DEMO)."),
        BloodDonorResponse(request_id=req2.id, donor_id=donor2.id,
                           status="notified"),
        BloodDonorResponse(request_id=req3.id, donor_id=users["donor3@lifelink.demo"].id,
                           status="completed", responded_at=_days_ago(2),
                           notes="Donation completed (DEMO)."),
    ])
    db.add_all([
        BloodRequestStatusHistory(request_id=req3.id, old_status=None,
                                  new_status="open", changed_by=patient.id,
                                  changed_at=_days_ago(3)),
        BloodRequestStatusHistory(request_id=req3.id, old_status="open",
                                  new_status="matched", changed_by=patient.id,
                                  changed_at=_days_ago(2)),
        BloodRequestStatusHistory(request_id=req3.id, old_status="matched",
                                  new_status="fulfilled", changed_by=staff_user.id,
                                  changed_at=_days_ago(2)),
        BloodRequestStatusHistory(request_id=req1.id, old_status=None,
                                  new_status="open", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
    ])

    # --- Marketplace -------------------------------------------------------
    # All 5 seeded items are "available": the public listing filters
    # status=available, so a "donated" item here would be invisible in the
    # listing while the admin stats count (all items) still shows 5.
    # The completed-handover flow is still covered by Journey C, which
    # creates its own item and drives it to "donated" through the API.
    wheelchair = MarketplaceItem(
        donor_id=donor1.id, title="Manual Wheelchair (DEMO)",
        category="wheelchair",
        description="Gently used manual wheelchair, good condition. Free donation (DEMO).",
        condition="good", city="Peshawar", lat=34.0085, lng=71.5790,
        status="available", is_demo=True)
    concentrator = MarketplaceItem(
        donor_id=donor2.id, title="Oxygen Concentrator (DEMO)",
        category="oxygen",
        description="Working oxygen concentrator, 5L. Free donation (DEMO).",
        condition="good", city="Peshawar", lat=34.0120, lng=71.5600,
        status="available", is_demo=True)
    crutches = MarketplaceItem(
        donor_id=users["donor3@lifelink.demo"].id, title="Crutches — pair (DEMO)",
        category="equipment",
        description="Adjustable crutches, hardly used (DEMO).",
        condition="like new", city="Peshawar", lat=34.0100, lng=71.5800,
        status="available", is_demo=True)
    bed = MarketplaceItem(
        donor_id=org.id, title="Hospital Bed (DEMO)", category="equipment",
        description="Manual hospital bed with side rails (DEMO).",
        condition="good", city="Peshawar", lat=34.0080, lng=71.5780,
        status="available", is_demo=True)
    incubator = MarketplaceItem(
        donor_id=org.id, title="Baby Incubator (DEMO)", category="equipment",
        description="Infant incubator, serviced 2026 (DEMO).",
        condition="good", city="Peshawar", lat=34.0080, lng=71.5780,
        status="available", is_demo=True)
    db.add_all([wheelchair, concentrator, crutches, bed, incubator])
    db.flush()
    # Pending request example: patient asked for the oxygen concentrator.
    db.add(MarketplaceRequest(
        item_id=concentrator.id, requester_id=patient.id,
        message="Need an oxygen concentrator for home use (DEMO).",
        status="pending"))

    # --- Community ---------------------------------------------------------
    posts = [
        CommunityPost(
            author_id=org.id, category="blood_donation",
            title="Urgent: O+ blood needed at Lady Reading (DEMO)",
            body="A patient at Lady Reading Hospital urgently needs O+ blood. "
                 "If you can donate, please respond to the blood request in the app. (DEMO)",
            status="published", is_verified_campaign=False, is_demo=True),
        CommunityPost(
            author_id=org.id, category="general_donations",
            title="Winter clothes drive for flood-affected families (DEMO)",
            body="Hope Welfare Org is collecting winter clothes and blankets for "
                 "flood-affected families in Nowshera. Drop-off at our Peshawar office. (DEMO)",
            status="published", is_verified_campaign=True, is_demo=True),
        CommunityPost(
            author_id=donor1.id, category="healthcare_awareness",
            title="Why I donate blood every 3 months (DEMO)",
            body="Donating blood is safe, takes about 15 minutes, and can save up to "
                 "three lives. Here is what the process looks like. (DEMO)",
            status="published", is_demo=True),
        CommunityPost(
            author_id=patient.id, category="patient_support",
            title="Looking for advice after knee surgery (DEMO)",
            body="My father had knee surgery last week. Any tips for home care and "
                 "physiotherapy in Peshawar? (DEMO)",
            status="published", is_demo=True),
        CommunityPost(
            author_id=donor2.id, category="medical_assistance",
            title="Free health camp this weekend in Hayatabad (DEMO)",
            body="A free health camp with basic check-ups will run this weekend in "
                 "Hayatabad Phase 2. All welcome. (DEMO)",
            status="published", is_demo=True),
        CommunityPost(
            author_id=donor1.id, category="ai_health_education",
            title="This doctor guarantees a cure for diabetes! (DEMO)",
            body="I found a doctor who guarantees a cure for diabetes with his special "
                 "treatment. Message me for details. (DEMO)",
            status="under_review", is_demo=True),
    ]
    db.add_all(posts)
    db.flush()
    db.add_all([
        CommunityComment(post_id=posts[0].id, author_id=donor2.id,
                         body="I am A-, not a match, but sharing this widely. (DEMO)"),
        CommunityComment(post_id=posts[1].id, author_id=patient.id,
                         body="I will drop off blankets tomorrow. Thank you for organising this. (DEMO)"),
        CommunityComment(post_id=posts[2].id, author_id=org.id,
                         body="Thank you for sharing your story! (DEMO)"),
    ])
    # One reported post (moderation demo): the medical-claim post.
    db.add(CommunityReport(
        post_id=posts[5].id, reporter_id=mod.id,
        reason="Medical claim",
        details="Post claims a guaranteed cure for diabetes. (DEMO)",
        status="open"))

    # --- Volunteer campaigns ----------------------------------------------
    camp1 = VolunteerCampaign(
        org_id=org.id, title="Blood Donation Drive — Peshawar (DEMO)",
        description="One-day blood donation drive at Lady Reading Hospital. "
                    "Volunteers help with registration and donor care. (DEMO)",
        category="blood_donation", city="Peshawar",
        start_date=_now() + timedelta(days=7),
        end_date=_now() + timedelta(days=7),
        volunteers_needed=20, status="active", is_demo=True)
    camp2 = VolunteerCampaign(
        org_id=org.id, title="Hospital Volunteer Day (DEMO)",
        description="Volunteers guide patients and families at Khyber Teaching "
                    "Hospital for a day. (DEMO)",
        category="volunteer_activities", city="Peshawar",
        start_date=_now() + timedelta(days=14),
        end_date=_now() + timedelta(days=14),
        volunteers_needed=15, status="active", is_demo=True)
    db.add_all([camp1, camp2])
    db.flush()
    db.add(VolunteerRegistration(
        campaign_id=camp1.id, user_id=donor1.id, status="confirmed"))

    # --- Organ consent ------------------------------------------------------
    db.add(OrganConsent(
        user_id=patient.id, consent_status="interested",
        consent_recorded_at=_now(),
        referred_institution="SIUT Karachi (demo referral)",
        notes="Interested in learning more about organ donation (DEMO).",
        is_demo=True))

    # --- Emergency request --------------------------------------------------
    db.add(EmergencyAssistanceRequest(
        requester_id=patient.id, emergency_type="Road accident — blood needed",
        patient_location="University Road, Peshawar (DEMO)",
        lat=34.0151, lng=71.5249, hospital_id=kth.id,
        hospital_name="Khyber Teaching Hospital", blood_group="O+", units=2,
        supply_needed="O+ blood, stretcher",
        contact_person="Bilal Ahmed (DEMO)", contact_phone="0300-0000006",
        urgency="critical", status="open",
        instructions="LifeLink AI is not an emergency service — call 1122 for real emergencies. (DEMO)",
        is_demo=True))

    db.commit()
    return {
        "seeded": True,
        "users": db.query(User).count(),
        "hospitals": db.query(Hospital).count(),
        "donors": db.query(BloodDonorProfile).count(),
        "blood_requests": db.query(BloodDonationRequest).count(),
        "marketplace_items": db.query(MarketplaceItem).count(),
        "community_posts": db.query(CommunityPost).count(),
        "campaigns": db.query(VolunteerCampaign).count(),
    }
