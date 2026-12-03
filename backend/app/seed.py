"""Seed demo data for LifeLink AI (Peshawar-based, ALL fictional, DEMO-labelled).

Idempotent: seed_demo_data(db) does nothing if users already exist.
All seeded records are fictional and flagged is_demo=True where the model
has that field. Password for every demo account: Demo1234!
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import get_password_hash
from app.models import (
    AmbulanceProvider,
    BloodDonationRequest,
    BloodDonorProfile,
    BloodDonorResponse,
    BloodInventory,
    BloodRequestStatusHistory,
    Caregiver,
    Community,
    CommunityComment,
    CommunityGroup,
    CommunityMembership,
    CommunityPost,
    CommunityReport,
    Doctor,
    EducationArticle,
    EmergencyAssistanceRequest,
    FamilyMember,
    GroupMembership,
    HelpRequest,
    Hospital,
    HospitalDepartment,
    HospitalStaff,
    Lab,
    MedicalSupplyInventory,
    MarketplaceItem,
    MarketplaceRequest,
    MedicineInfo,
    OrganConsent,
    Pharmacy,
    User,
    UserProfile,
    VitalReading,
    VolunteerCampaign,
    VolunteerRegistration,
)

DEMO_PASSWORD = "Demo1234!"

# Authorized transplant institutions — DEMO referral list only (no matching).
ORGAN_INSTITUTIONS = [
    {"name": "SIUT Karachi (demo referral)", "city": "Karachi",
     "note": "Referral only — contact the institution directly for real organ donation."},
    {"name": "Shaukat Khanum (demo referral)", "city": "Lahore",
     "note": "Referral only — contact the institution directly for real organ donation."},
    {"name": "PKLI Lahore (demo referral)", "city": "Lahore",
     "note": "Referral only — contact the institution directly for real organ donation."},
]

DEMO_ACCOUNTS = [
    # (email, name, role, city, phone, is_admin, is_verified)
    ("admin@lifelink.demo", "Admin", "admin", "Peshawar", "0300-0000001", True, True),
    ("mod@lifelink.demo", "Moderator", "moderator", "Peshawar", "0300-0000002", False, True),
    ("staff@lrh.demo", "LRH Staff Member", "hospital_staff", "Peshawar", "0300-0000003", False, True),
    ("staff@kth.demo", "KTH Staff Member", "hospital_staff", "Peshawar", "0300-0000008", False, True),
    ("staff@hmc.demo", "HMC Staff Member", "hospital_staff", "Peshawar", "0300-0000009", False, True),
    ("donor1@lifelink.demo", "Ahmed Khan", "donor", "Peshawar", "0300-0000004", False, True),
    ("donor2@lifelink.demo", "Fatima Bibi", "donor", "Peshawar", "0300-0000005", False, True),
    ("patient@lifelink.demo", "Bilal Ahmed", "patient", "Peshawar", "0300-0000006", False, False),
    ("org@lifelink.demo", "Hope Welfare Org", "organization", "Peshawar", "0300-0000007", False, True),
]

EXTRA_DONORS = [
    # (email, name, blood_group, city, lat, lng, availability)
    ("donor3@lifelink.demo", "Usman Ali", "B+", "Peshawar", 34.0100, 71.5800, "available"),
    ("donor4@lifelink.demo", "Ayesha Gul", "AB-", "Mardan", 34.2000, 72.0500, "available"),
    ("donor5@lifelink.demo", "Khan Muhammad", "O-", "Nowshera", 34.0100, 71.9800, "unavailable"),
    ("donor6@lifelink.demo", "Sana Jan", "A+", "Peshawar", 34.0200, 71.5400, "available"),
    ("donor7@lifelink.demo", "Tariq Aziz", "B-", "Peshawar", 34.0050, 71.5600, "available"),
    ("donor8@lifelink.demo", "Maryam Shah", "AB+", "Mardan", 34.1900, 72.0400, "unavailable"),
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


# ---------------------------------------------------------------------------
# Communities (Dec 2026 restructure)
# ---------------------------------------------------------------------------
# (name, slug, kind, city, description). Two national communities (blood /
# organ) plus one "both" community per city. kind "both" means the city
# community carries both blood and organ posts.
COMMUNITY_SPECS = [
    ("Blood Donation", "blood-donation", "blood", None,
     "Blood donation posts, requests and donors from across Pakistan."),
    ("Organ Donation", "organ-donation", "organ", None,
     "Organ donation education, support and verified transplant information."),
    ("Peshawar Community", "peshawar", "both", "Peshawar",
     "Blood and organ donation posts for Peshawar."),
    ("Karachi Community", "karachi", "both", "Karachi",
     "Blood and organ donation posts for Karachi."),
    ("Lahore Community", "lahore", "both", "Lahore",
     "Blood and organ donation posts for Lahore."),
    ("Islamabad Community", "islamabad", "both", "Islamabad",
     "Blood and organ donation posts for Islamabad."),
    ("Rawalpindi Community", "rawalpindi", "both", "Rawalpindi",
     "Blood and organ donation posts for Rawalpindi."),
    ("Quetta Community", "quetta", "both", "Quetta",
     "Blood and organ donation posts for Quetta."),
    ("Multan Community", "multan", "both", "Multan",
     "Blood and organ donation posts for Multan."),
    ("Faisalabad Community", "faisalabad", "both", "Faisalabad",
     "Blood and organ donation posts for Faisalabad."),
]


def _default_community_slug(category: str) -> str:
    """Default community for a post category (SAME mapping as
    routers/community.py `_default_community_for_category`):
    blood_donation -> Blood Donation; organ_donation_education -> Organ
    Donation; EVERY other category -> Peshawar Community. The general
    posts are Peshawar-local, so Peshawar is the honest default."""
    if category == "blood_donation":
        return "blood-donation"
    if category == "organ_donation_education":
        return "organ-donation"
    return "peshawar"


def _community_id(db: Session, slug: str) -> int | None:
    community = db.query(Community).filter(Community.slug == slug).first()
    return community.id if community else None


def _join_community(db: Session, community_id: int, user_id: int) -> None:
    existing = (
        db.query(CommunityMembership)
        .filter(
            CommunityMembership.community_id == community_id,
            CommunityMembership.user_id == user_id,
        )
        .first()
    )
    if existing is None:
        db.add(CommunityMembership(community_id=community_id, user_id=user_id))


def _join_group(db: Session, group_id: int, user_id: int) -> None:
    existing = (
        db.query(GroupMembership)
        .filter(
            GroupMembership.group_id == group_id,
            GroupMembership.user_id == user_id,
        )
        .first()
    )
    if existing is None:
        db.add(GroupMembership(group_id=group_id, user_id=user_id))


def seed_communities(db: Session) -> dict:
    """Create the 10 communities, backfill post community_ids, and seed
    sample groups + sample posts. Idempotent — safe to call on every
    startup. Called at the TOP of seed_demo_data (before the early return)
    so databases seeded before this restructure get communities too, and
    again at the end of the fresh-DB seed so the sample groups/posts (which
    need the demo users) are created there as well."""
    # --- Communities ------------------------------------------------------
    for name, slug, kind, city, description in COMMUNITY_SPECS:
        if db.query(Community).filter(Community.slug == slug).first() is None:
            db.add(Community(
                name=name, slug=slug, kind=kind, city=city,
                description=description, created_by=None, is_demo=True))
    db.flush()

    # --- Backfill: posts created before the restructure have NULL
    # community_id. Map by category (same mapping as post creation).
    for post in db.query(CommunityPost).filter(
            CommunityPost.community_id.is_(None)).all():
        post.community_id = _community_id(db, _default_community_slug(post.category))
    db.flush()

    # --- Sample groups + posts (need the demo users; skip if they do not
    # exist yet — the second call at the end of the fresh seed handles it).
    donor1 = db.query(User).filter(User.email == "donor1@lifelink.demo").first()
    donor3 = db.query(User).filter(User.email == "donor3@lifelink.demo").first()
    patient = db.query(User).filter(User.email == "patient@lifelink.demo").first()
    org = db.query(User).filter(User.email == "org@lifelink.demo").first()
    if donor1 and donor3 and patient and org:
        blood_id = _community_id(db, "blood-donation")
        organ_id = _community_id(db, "organ-donation")
        karachi_id = _community_id(db, "karachi")
        group_specs = [
            # (name, community_id, creator, description)
            ("O+ donors Peshawar", blood_id, donor1,
             "O positive blood donors based in Peshawar."),
            ("Kidney transplant support", organ_id, patient,
             "Support and shared experience for kidney transplant patients and families."),
            ("Blood donors Karachi", karachi_id, donor3,
             "Blood donors based in Karachi."),
            ("Organ donor families", organ_id, org,
             "Families of organ donors — support, questions and shared stories."),
        ]
        groups = {}
        for name, community_id, creator, description in group_specs:
            group = (
                db.query(CommunityGroup)
                .filter(
                    CommunityGroup.community_id == community_id,
                    CommunityGroup.name == name,
                )
                .first()
            )
            if group is None:
                group = CommunityGroup(
                    community_id=community_id, name=name,
                    description=description, created_by=creator.id, is_demo=True)
                db.add(group)
                db.flush()
            groups[name] = group
            # Seed memberships for creators (community + group).
            _join_community(db, community_id, creator.id)
            _join_group(db, group.id, creator.id)
        db.flush()

        # --- 3 new sample posts (clearly sample data) --------------------
        sample_posts = [
            {
                "author": org, "category": "organ_donation_education",
                "community_slug": "organ-donation", "group": None,
                "title": "Deceased organ pledging — what the law actually says",
                "body": (
                    "Under the Transplantation of Human Organs and Tissues Act "
                    "2010, any person aged 18 or older may pledge their organs "
                    "after death, in writing, verified by the Evaluation "
                    "Committee. The pledge is free — as sadqa — and can be "
                    "revoked at any time. On death, a close relative must "
                    "inform the Evaluation Committee. In practice deceased "
                    "donation almost never happens in Pakistan, because "
                    "families do not consent. Talk to your family first — a "
                    "pledge only works if they know and agree. (Sample post)"),
            },
            {
                "author": donor3, "category": "blood_donation",
                "community_slug": "karachi", "group": None,
                "title": "Karachi blood donors — O+ available this week",
                "body": (
                    "I am an O+ donor based in Karachi and available to donate "
                    "this week. If a hospital in Karachi needs O+, message me "
                    "through the app. (Sample post)"),
            },
            {
                "author": donor1, "category": "blood_donation",
                "community_slug": "blood-donation",
                "group": groups.get("O+ donors Peshawar"),
                "title": "O+ donors Peshawar — group check-in",
                "body": (
                    "Welcome to the O+ donors Peshawar group. Share here when "
                    "you are available to donate in Peshawar so hospitals and "
                    "patients can find you quickly. (Sample post)"),
            },
        ]
        for spec in sample_posts:
            existing = (
                db.query(CommunityPost)
                .filter(CommunityPost.title == spec["title"])
                .first()
            )
            if existing is None:
                db.add(CommunityPost(
                    author_id=spec["author"].id,
                    category=spec["category"],
                    title=spec["title"],
                    body=spec["body"],
                    community_id=_community_id(db, spec["community_slug"]),
                    group_id=spec["group"].id if spec["group"] else None,
                    status="published", is_demo=True))
    db.commit()
    return {
        "communities": db.query(Community).count(),
        "groups": db.query(CommunityGroup).count(),
    }


def _add_demo_rows(db: Session, model, key: str, rows: list) -> None:
    """Add demo rows whose key value is not already present (idempotent)."""
    for row in rows:
        value = getattr(row, key)
        if db.query(model).filter(getattr(model, key) == value).first() is None:
            db.add(row)


def seed_phase2_demo_data(db: Session) -> None:
    """Seed the Phase 2 ecosystem demo data (doctors, pharmacies, medicines,
    labs, ambulance providers, education articles, caregivers, help requests
    and the blood-drive campaign), plus the wheelchair-access backfill for
    the two step-free hospitals.

    Idempotent: every row is added only if no row with the same name/title
    (or user, for caregivers) exists yet. Runs BEFORE the early return in
    seed_demo_data (like seed_communities), so a database seeded before
    Phase 2 still gets the new directories on the next startup. On a fresh
    DB the first call fills the user-independent tables; the second call at
    the end of seed_demo_data fills the rows that need the demo users.
    """
    lrh = db.query(Hospital).filter(Hospital.slug == "lady-reading-hospital").first()
    kth = db.query(Hospital).filter(Hospital.slug == "khyber-teaching-hospital").first()
    hmc = db.query(Hospital).filter(Hospital.slug == "hayatabad-medical-complex").first()
    # Wheelchair backfill: the two hospitals that have step-free access.
    for _h in (lrh, kth):
        if _h is not None and not _h.wheelchair_accessible:
            _h.wheelchair_accessible = True
    # Demo-hospital service sync (additive): the seed specs gained Maternity
    # / ICU after the first seed, and seed never updates existing rows, so
    # a database seeded earlier would answer the service finder with stale
    # lists. Append any missing spec services/departments; never remove
    # anything an admin may have added.
    _demo_specs = {
        "lady-reading-hospital": {
            "services": ["Emergency Care", "Blood Bank", "Surgery", "Dialysis",
                         "Radiology", "Laboratory", "Maternity", "ICU"],
            "departments": ["Emergency", "Surgery", "Medicine", "Paediatrics",
                            "Gynaecology", "Orthopaedics", "Blood Bank"],
        },
        "khyber-teaching-hospital": {
            "services": ["Emergency Care", "Blood Bank", "Cardiology",
                         "Dialysis", "Laboratory", "Maternity", "ICU"],
            "departments": ["Emergency", "Medicine", "Surgery", "Cardiology",
                            "Nephrology", "Blood Bank"],
        },
        "hayatabad-medical-complex": {
            "services": ["Emergency Care", "Outpatient Clinics", "Laboratory"],
            "departments": ["Emergency", "Medicine", "Surgery", "Paediatrics"],
        },
    }
    for _slug, _spec in _demo_specs.items():
        _h = db.query(Hospital).filter(Hospital.slug == _slug).first()
        if _h is None:
            continue
        for _field in ("services", "departments"):
            _current = list(getattr(_h, _field) or [])
            for _item in _spec[_field]:
                if _item not in _current:
                    _current.append(_item)
            setattr(_h, _field, _current)

    # --- Phase 2: healthcare ecosystem directories (all fictional demo) --
    if lrh is not None and kth is not None and hmc is not None:
        # Doctors (fictional names — the directory is admin-curated demo data).
        doctors = [
            Doctor(name="Dr. Ayesha Khan", specialty="Cardiology",
                   qualifications="MBBS, FCPS (Cardiology)", hospital_id=lrh.id,
                   city="Peshawar", phone="091-9211430", days="Mon, Wed, Fri",
                   hours="10:00 AM - 1:00 PM", is_verified=True, is_demo=True),
            Doctor(name="Dr. Bilal Afridi", specialty="Paediatrics",
                   qualifications="MBBS, DCH", hospital_id=lrh.id,
                   city="Peshawar", phone="091-9211430", days="Mon - Sat",
                   hours="9:00 AM - 2:00 PM", is_verified=True, is_demo=True),
            Doctor(name="Dr. Sana Gul", specialty="Gynaecology",
                   qualifications="MBBS, FCPS (Gynaecology)", hospital_id=kth.id,
                   city="Peshawar", phone="091-9224200", days="Tue, Thu, Sat",
                   hours="11:00 AM - 3:00 PM", is_verified=True, is_demo=True),
            Doctor(name="Dr. Usman Tariq", specialty="Medicine",
                   qualifications="MBBS, FCPS (Medicine)", hospital_id=kth.id,
                   city="Peshawar", phone="091-9224200", days="Mon - Fri",
                   hours="9:00 AM - 1:00 PM", is_verified=False, is_demo=True),
            Doctor(name="Dr. Maria Siddiqui", specialty="Nephrology",
                   qualifications="MBBS, FCPS (Nephrology)", hospital_id=kth.id,
                   city="Peshawar", phone="091-9224200", days="Wed, Sat",
                   hours="10:00 AM - 12:00 PM", is_verified=True, is_demo=True),
            Doctor(name="Dr. Kamran Shah", specialty="Surgery",
                   qualifications="MBBS, MS (Surgery)", hospital_id=hmc.id,
                   city="Peshawar", phone="091-9217140", days="Mon, Thu",
                   hours="2:00 PM - 5:00 PM", is_verified=False, is_demo=True),
        ]
        _add_demo_rows(db, Doctor, "name", doctors)

    pharmacies = [
        Pharmacy(name="City Care Pharmacy", city="Peshawar",
                 address="University Road, Peshawar", phone="091-5840001",
                 hours="9:00 AM - 11:00 PM", is_24h=False,
                 services=["Home delivery", "Blood pressure check"],
                 is_verified=True, is_demo=True),
        Pharmacy(name="Sehat Pharmacy", city="Peshawar",
                 address="Saddar, Peshawar", phone="091-5270002",
                 hours="Open 24 hours", is_24h=True,
                 services=["Home delivery"], is_verified=True, is_demo=True),
        Pharmacy(name="Hayatabad Medical Store", city="Peshawar",
                 address="Phase 4, Hayatabad, Peshawar", phone="091-5810003",
                 hours="9:00 AM - 10:00 PM", is_24h=False,
                 services=[], is_verified=False, is_demo=True),
        Pharmacy(name="Green Crescent Pharmacy", city="Peshawar",
                 address="Charsadda Road, Peshawar", phone="091-2600004",
                 hours="8:00 AM - 12:00 AM", is_24h=False,
                 services=["Home delivery"], is_verified=True, is_demo=True),
    ]
    _add_demo_rows(db, Pharmacy, "name", pharmacies)

    # Medicine information — educational only, NEVER a dosage.
    medicines = [
        MedicineInfo(name="Paracetamol", category="pain relief",
                     use_text="Used for fever and mild to moderate pain.",
                     important_notes="Never exceed the dose a doctor or pharmacist tells you. "
                     "Do not use it together with other paracetamol products.",
                     is_demo=True),
        MedicineInfo(name="ORS (Oral Rehydration Salts)", category="dehydration",
                     use_text="Replaces the water and salts lost in diarrhoea or vomiting.",
                     important_notes="Mix exactly as the packet says. Seek care quickly if "
                     "diarrhoea continues or there is blood.",
                     is_demo=True),
        MedicineInfo(name="Metformin", category="diabetes",
                     use_text="Helps control blood sugar in type 2 diabetes, together with diet and exercise.",
                     important_notes="Only on a doctor's prescription. Tell your doctor about kidney problems.",
                     is_demo=True),
        MedicineInfo(name="Amlodipine", category="blood pressure",
                     use_text="Helps lower high blood pressure.",
                     important_notes="Only on a doctor's prescription. Do not stop it suddenly.",
                     is_demo=True),
        MedicineInfo(name="Insulin", category="diabetes",
                     use_text="Replaces the insulin the body does not make enough of.",
                     important_notes="Only on a doctor's prescription. Doses are set by a doctor — never guess.",
                     is_demo=True),
        MedicineInfo(name="Amoxicillin", category="antibiotic",
                     use_text="Treats certain bacterial infections.",
                     important_notes="Only on a doctor's prescription. Finish the full course; never share antibiotics.",
                     is_demo=True),
        MedicineInfo(name="Omeprazole", category="stomach",
                     use_text="Reduces stomach acid; used for acidity and ulcers.",
                     important_notes="Only on a doctor's advice. Long-term use needs a doctor's review.",
                     is_demo=True),
        MedicineInfo(name="Salbutamol inhaler", category="asthma",
                     use_text="Opens the airways during asthma symptoms.",
                     important_notes="Only on a doctor's prescription. Keep the inhaler with you; "
                     "seek urgent care if breathing worsens.",
                     is_demo=True),
    ]
    _add_demo_rows(db, MedicineInfo, "name", medicines)

    labs = [
        Lab(name="Peshawar Diagnostic Lab", city="Peshawar",
            address="University Road, Peshawar", phone="091-5841001",
            hours="8:00 AM - 9:00 PM", home_sampling=True,
            tests=["CBC", "Blood sugar", "Lipid profile", "Liver function",
                   "Kidney function", "Thyroid"],
            is_verified=True, is_demo=True),
        Lab(name="Sehat Test Lab", city="Peshawar",
            address="Saddar, Peshawar", phone="091-5271002",
            hours="8:00 AM - 8:00 PM", home_sampling=False,
            tests=["CBC", "Blood sugar", "Hepatitis B/C", "Urine test"],
            is_verified=True, is_demo=True),
        Lab(name="Hayatabad Lab & Diagnostics", city="Peshawar",
            address="Phase 4, Hayatabad, Peshawar", phone="091-5811003",
            hours="9:00 AM - 6:00 PM", home_sampling=True,
            tests=["CBC", "Blood sugar", "Lipid profile"],
            is_verified=False, is_demo=True),
    ]
    _add_demo_rows(db, Lab, "name", labs)

    ambulance = [
        AmbulanceProvider(name="Rescue 1122", city="Peshawar", phone="1122",
                          areas=["Peshawar"], provider_type="ambulance",
                          is_verified=True, is_demo=True),
        AmbulanceProvider(name="Edhi Ambulance", city="Peshawar", phone="115",
                          areas=["Peshawar", "Charsadda", "Nowshera"],
                          provider_type="ambulance", is_verified=True,
                          is_demo=True),
        AmbulanceProvider(name="Sehat Transport Service", city="Peshawar",
                          phone="091-5842001", areas=["Peshawar"],
                          provider_type="wheelchair_transport",
                          is_verified=False, is_demo=True),
    ]
    _add_demo_rows(db, AmbulanceProvider, "name", ambulance)

    # Health education library — general information in Urdu (agent-written,
    # NOT clinician-reviewed; every article carries the disclaimer on the
    # page). No dosage, no treatment plan, no diagnosis.
    articles = [
        EducationArticle(
            title="ذیابیطس کیا ہے اور اس سے کیسے بچا جائے؟",
            category="diabetes", language="ur",
            summary="ذیابیطس (شوگر) کی بنیادی معلومات، علامات اور بچاؤ کے طریقے۔",
            body="ذیابیطس ایک ایسی حالت ہے جس میں خون میں شوگر کی مقدار زیادہ رہتی ہے۔ "
            "اس کی عام علامات میں بار بار پیشاب آنا، زیادہ پیاس لگنا، تھکاوٹ اور وزن کم ہونا شامل ہیں۔ "
            "بچاؤ کے لیے متوازن غذا کھائیں، روزانہ چہل قدمی کریں اور وزن قابو میں رکھیں۔ "
            "اگر آپ کو یہ علامات ہوں تو ڈاکٹر سے شوگر کا ٹیسٹ کروائیں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="بلڈ پریشر: خاموش بیماری کو سمجھیں",
            category="blood_pressure", language="ur",
            summary="ہائی بلڈ پریشر کی علامات، خطرات اور روزمرہ احتیاط۔",
            body="ہائی بلڈ پریشر کو خاموش بیماری کہا جاتا ہے کیونکہ اس کی اکثر کوئی علامت نہیں ہوتی۔ "
            "یہ دل، گردوں اور دماغ کو نقصان پہنچا سکتا ہے۔ "
            "نمک کم کھائیں، سگریٹ نوشی چھوڑیں، روزانہ چہل قدمی کریں اور اپنا بلڈ پریشر باقاعدگی سے ناپیں۔ "
            "دوا صرف ڈاکٹر کی ہدایت پر لیں اور اچانک بند نہ کریں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="دل کی صحت کی حفاظت کیسے کریں؟",
            category="heart", language="ur",
            summary="دل کی بیماری کے خطرے کو کم کرنے کے آسان طریقے۔",
            body="دل کی بیماری پاکستان میں موت کی بڑی وجوہات میں سے ایک ہے۔ "
            "سگریٹ نوشی چھوڑنا، متوازن غذا، روزانہ ورزش اور وزن قابو میں رکھنا دل کی حفاظت کرتا ہے۔ "
            "سینے میں درد، سانس پھولنا یا بے ہوشی ہو تو فوراً 1122 پر کال کریں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="گردوں کی حفاظت: پانی، نمک اور دوا",
            category="kidney", language="ur",
            summary="گردے کی بیماری سے بچاؤ اور اس کی ابتدائی علامات۔",
            body="گردے خون کو صاف کرتے ہیں اور جسم میں پانی اور نمک کا توازن رکھتے ہیں۔ "
            "ذیابیطس اور ہائی بلڈ پریشر گردوں کو نقصان پہنچانے کی بڑی وجوہات ہیں۔ "
            "مناسب مقدار میں پانی پئیں، نمک کم کھائیں اور بغیر ڈاکٹر کی ہدایت کے درد کی دوائیں بار بار نہ لیں۔ "
            "پیشاب میں جھاگ یا سوجن ہو تو ڈاکٹر سے رجوع کریں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="جگر کی صحت اور ہیپاٹائٹس سے بچاؤ",
            category="liver", language="ur",
            summary="جگر کی بیماری اور ہیپاٹائٹس بی و سی سے بچاؤ۔",
            body="ہیپاٹائٹس بی اور سی جگر کو نقصان پہنچاتے ہیں اور اکثر بغیر علامت کے رہتے ہیں۔ "
            "ہیپاٹائٹس بی کی ویکسین لگوائیں، سرنج یا استرا کسی سے شیئر نہ کریں اور خون کی منتقلی صرف محفوظ ذرائع سے کروائیں۔ "
            "شراب اور بغیر ہدایت کے دوائیں جگر کو نقصان پہنچاتی ہیں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="صحت مند غذا: پلیٹ کا سادہ اصول",
            category="nutrition", language="ur",
            summary="روزمرہ کھانے میں توازن کیسے رکھیں۔",
            body="صحت مند پلیٹ کا آدھا حصہ سبزیوں اور پھلوں کا ہو، ایک چوتھائی دال، انڈا، گوشت یا دالیں، اور ایک چوتھائی روٹی یا چاول۔ "
            "چینی والے مشروبات اور تلی ہوئی چیزیں کم کھائیں۔ "
            "بچوں کو گھر کا کھانا دیں اور پانی زیادہ پلائیں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="ماں اور بچے کی صحت: ویکسین اور دیکھ بھال",
            category="maternal_child", language="ur",
            summary="بچوں کی ویکسین، حمل کی دیکھ بھال اور ابتدائی علامات۔",
            body="بچے کی ویکسین وقت پر لگوانا اسے کئی بیماریوں سے بچاتا ہے۔ "
            "پاکستان میں بچوں کو پیدائش سے لے کر پانچ سال تک مخصوص ویکسین لگائی جاتی ہیں — اپنا ویکسین کارڈ سنبھال کر رکھیں۔ "
            "حمل کے دوران ڈاکٹر سے باقاعدہ چیک اپ کروائیں اور آئرن کی گولیاں ڈاکٹر کی ہدایت پر لیں۔ "
            "بچے کو تیز بخار، سانس میں دشواری یا پانی کی کمی ہو تو فوراً ڈاکٹر سے رجوع کریں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
        EducationArticle(
            title="بچاؤ بہتر ہے علاج سے: سالانہ چیک اپ",
            category="preventive", language="ur",
            summary="باقاعدہ چیک اپ اور صحت مند عادات کی اہمیت۔",
            body="بہت سی بیماریاں شروع میں بغیر علامت کے ہوتی ہیں، اس لیے سال میں ایک بار بنیادی چیک اپ کروانا فائدہ مند ہے۔ "
            "بلڈ پریشر، شوگر اور وزن باقاعدگی سے ناپیں۔ "
            "سگریٹ نوشی چھوڑیں، روزانہ تیس منٹ چہل قدمی کریں اور نیند پوری کریں۔ "
            "یہ مضمون صرف عام معلومات ہے، تشخیص یا علاج نہیں۔",
            reviewed=False, is_demo=True),
    ]
    _add_demo_rows(db, EducationArticle, "title", articles)


    org = db.query(User).filter(User.email == "org@lifelink.demo").first()
    donor1 = db.query(User).filter(User.email == "donor1@lifelink.demo").first()
    donor2 = db.query(User).filter(User.email == "donor2@lifelink.demo").first()
    patient = db.query(User).filter(User.email == "patient@lifelink.demo").first()

    if donor1 is not None and donor2 is not None and patient is not None:
        # Caregivers (elderly / disability assistance; contact via the app only).
        caregivers = [
            Caregiver(user_id=donor2.id, name="Fatima Bibi", city="Peshawar",
                      skills=["Elderly care", "Hospital visits"],
                      availability="Weekdays, morning", is_verified=True,
                      is_demo=True),
            Caregiver(user_id=donor1.id, name="Ahmed Khan", city="Peshawar",
                      skills=["Wheelchair help", "Transport to hospital"],
                      availability="Weekends", is_verified=False, is_demo=True),
        ]
        _add_demo_rows(db, Caregiver, "user_id", caregivers)

        # Community help requests (moderated; no phone numbers in the text).
        help_requests = [
            HelpRequest(user_id=patient.id,
                        title="Hospital jaane ke liye transport chahiye",
                        kind="transport", city="Peshawar",
                        details="Need a ride to Lady Reading Hospital for a follow-up visit next week.",
                        status="open", is_demo=True),
            HelpRequest(user_id=donor2.id,
                        title="Wheelchair chahiye aik din ke liye",
                        kind="wheelchair", city="Peshawar",
                        details="Needed for an elderly family member's hospital visit.",
                        status="fulfilled", is_demo=True),
        ]
        _add_demo_rows(db, HelpRequest, "title", help_requests)

    # Blood-drive campaign for the drive calendar (needs the org user).
    if org is not None and db.query(VolunteerCampaign).filter(
        VolunteerCampaign.title == "Blood Donation Drive — Hayatabad"
    ).first() is None:
        db.add(VolunteerCampaign(
            org_id=org.id, title="Blood Donation Drive — Hayatabad",
            description="One-day blood donation drive at Hayatabad Medical Complex. "
                        "Volunteers help with registration and donor care.",
            category="blood_drive", city="Peshawar",
            start_date=_now() + timedelta(days=10),
            end_date=_now() + timedelta(days=10),
            volunteers_needed=25, status="active", is_demo=True))
    db.commit()

def seed_demo_data(db: Session) -> dict:
    """Seed all demo data. Idempotent — returns early if users already exist."""
    # Communities first: an already-seeded database (users exist) still
    # needs the new community tables, the post backfill and the sample
    # groups/posts, so this runs before the early return below.
    seed_communities(db)
    seed_phase2_demo_data(db)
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
                         "Radiology", "Laboratory", "Maternity", "ICU"],
            "has_blood_bank": True, "wheelchair_accessible": True,
        },
        {
            "name": "Khyber Teaching Hospital", "slug": "khyber-teaching-hospital",
            "verified": True, "address": "University Road, Peshawar",
            "city": "Peshawar", "lat": 34.0151, "lng": 71.5249,
            "phone": "091-9224200", "emergency_phone": "091-9224201",
            "departments": ["Emergency", "Medicine", "Surgery", "Cardiology",
                            "Nephrology", "Blood Bank"],
            "services": ["Emergency Care", "Blood Bank", "Cardiology",
                         "Dialysis", "Laboratory", "Maternity", "ICU"],
            "has_blood_bank": True, "wheelchair_accessible": True,
        },
        {
            "name": "Hayatabad Medical Complex", "slug": "hayatabad-medical-complex",
            "verified": False, "address": "Phase 4, Hayatabad, Peshawar",
            "city": "Peshawar", "lat": 33.9980, "lng": 71.4450,
            "phone": "091-9217140", "emergency_phone": None,
            "departments": ["Emergency", "Medicine", "Surgery", "Paediatrics"],
            "services": ["Emergency Care", "Outpatient Clinics", "Laboratory"],
            "has_blood_bank": False, "wheelchair_accessible": False,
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
            wheelchair_accessible=spec.get("wheelchair_accessible", False),
            hours="24 hours", last_updated_at=_now(), is_demo=True,
        )
        db.add(h)
        db.flush()
        hospitals[spec["slug"]] = h
        for dept in spec["departments"]:
            db.add(HospitalDepartment(
                hospital_id=h.id, name=dept,
                description=f"{dept} department at {spec['name']}."))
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
        (donor1, "Ahmed Khan", "O+", "Peshawar", 34.0085, 71.5790, "available"),
        (donor2, "Fatima Bibi", "A-", "Peshawar", 34.0120, 71.5600, "available"),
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
    # Phase 1 lifecycle: req1 has an accepted donor -> "contacted"; req2
    # only notified a donor -> "matching"; req3 is fulfilled. expires_at is
    # the required-by time (see routers/blood.py).
    req1 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="PAT-001",
        blood_group="O+", units=2, hospital_id=lrh.id,
        hospital_name="Lady Reading Hospital", department="Emergency",
        city="Peshawar", lat=34.0080, lng=71.5780,
        required_at=_now() + timedelta(hours=6), urgency="critical",
        contact_person="Bilal Ahmed", contact_phone="0300-0000006",
        status="contacted", expires_at=_now() + timedelta(hours=6), is_demo=True)
    req2 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="PAT-002",
        blood_group="A-", units=1, hospital_id=kth.id,
        hospital_name="Khyber Teaching Hospital", department="Surgery",
        city="Peshawar", lat=34.0151, lng=71.5249,
        required_at=_now() + timedelta(days=1), urgency="high",
        contact_person="Bilal Ahmed", contact_phone="0300-0000006",
        status="matching", expires_at=_now() + timedelta(days=1), is_demo=True)
    req3 = BloodDonationRequest(
        requester_id=patient.id, patient_ref="PAT-003",
        blood_group="B+", units=1, hospital_id=lrh.id,
        hospital_name="Lady Reading Hospital", department="Medicine",
        city="Peshawar", lat=34.0080, lng=71.5780,
        required_at=_days_ago(2), urgency="medium",
        contact_person="Bilal Ahmed", contact_phone="0300-0000006",
        status="fulfilled", is_demo=True)
    db.add_all([req1, req2, req3])
    db.flush()
    db.add_all([
        BloodDonorResponse(request_id=req1.id, donor_id=donor1.id,
                           status="accepted", responded_at=_days_ago(0),
                           notes="Can donate this evening."),
        BloodDonorResponse(request_id=req2.id, donor_id=donor2.id,
                           status="notified"),
        BloodDonorResponse(request_id=req3.id, donor_id=users["donor3@lifelink.demo"].id,
                           status="completed", responded_at=_days_ago(2),
                           notes="Donation completed."),
    ])
    db.add_all([
        BloodRequestStatusHistory(request_id=req3.id, old_status=None,
                                  new_status="pending", changed_by=patient.id,
                                  changed_at=_days_ago(3)),
        BloodRequestStatusHistory(request_id=req3.id, old_status="pending",
                                  new_status="matching", changed_by=patient.id,
                                  changed_at=_days_ago(2)),
        BloodRequestStatusHistory(request_id=req3.id, old_status="matching",
                                  new_status="contacted", changed_by=patient.id,
                                  changed_at=_days_ago(2)),
        BloodRequestStatusHistory(request_id=req3.id, old_status="contacted",
                                  new_status="fulfilled", changed_by=staff_user.id,
                                  changed_at=_days_ago(2)),
        BloodRequestStatusHistory(request_id=req1.id, old_status=None,
                                  new_status="pending", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
        BloodRequestStatusHistory(request_id=req1.id, old_status="pending",
                                  new_status="matching", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
        BloodRequestStatusHistory(request_id=req1.id, old_status="matching",
                                  new_status="contacted", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
        BloodRequestStatusHistory(request_id=req2.id, old_status=None,
                                  new_status="pending", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
        BloodRequestStatusHistory(request_id=req2.id, old_status="pending",
                                  new_status="matching", changed_by=patient.id,
                                  changed_at=_days_ago(0)),
    ])

    # --- Marketplace -------------------------------------------------------
    # All 5 seeded items are "available": the public listing filters
    # status=available, so a "donated" item here would be invisible in the
    # listing while the admin stats count (all items) still shows 5.
    # The completed-handover flow is still covered by Journey C, which
    # creates its own item and drives it to "donated" through the API.
    wheelchair = MarketplaceItem(
        donor_id=donor1.id, title="Manual Wheelchair",
        category="wheelchair",
        description="Gently used manual wheelchair, good condition. Free donation.",
        condition="good", city="Peshawar", lat=34.0085, lng=71.5790,
        status="available", is_demo=True)
    concentrator = MarketplaceItem(
        donor_id=donor2.id, title="Oxygen Concentrator",
        category="oxygen",
        description="Working oxygen concentrator, 5L. Free donation.",
        condition="good", city="Peshawar", lat=34.0120, lng=71.5600,
        status="available", is_demo=True)
    crutches = MarketplaceItem(
        donor_id=users["donor3@lifelink.demo"].id, title="Crutches — pair",
        category="equipment",
        description="Adjustable crutches, hardly used.",
        condition="like new", city="Peshawar", lat=34.0100, lng=71.5800,
        status="available", is_demo=True)
    bed = MarketplaceItem(
        donor_id=org.id, title="Hospital Bed", category="equipment",
        description="Manual hospital bed with side rails.",
        condition="good", city="Peshawar", lat=34.0080, lng=71.5780,
        status="available", is_demo=True)
    incubator = MarketplaceItem(
        donor_id=org.id, title="Baby Incubator", category="equipment",
        description="Infant incubator, serviced 2026.",
        condition="good", city="Peshawar", lat=34.0080, lng=71.5780,
        status="available", is_demo=True)
    db.add_all([wheelchair, concentrator, crutches, bed, incubator])
    db.flush()
    # Pending request example: patient asked for the oxygen concentrator.
    db.add(MarketplaceRequest(
        item_id=concentrator.id, requester_id=patient.id,
        message="Need an oxygen concentrator for home use.",
        status="pending"))

    # --- Community ---------------------------------------------------------
    # Posts are created with their community_id already assigned, using the
    # same category mapping as the backfill (blood_donation -> Blood
    # Donation; organ_donation_education -> Organ Donation; everything else
    # -> Peshawar Community, because the general posts are Peshawar-local).
    posts = [
        CommunityPost(
            author_id=org.id, category="blood_donation",
            title="Urgent: O+ blood needed at Lady Reading",
            body="A patient at Lady Reading Hospital urgently needs O+ blood. "
                 "If you can donate, please respond to the blood request in the app.",
            community_id=_community_id(db, "blood-donation"),
            status="published", is_verified_campaign=False, is_demo=True),
        CommunityPost(
            author_id=org.id, category="general_donations",
            title="Winter clothes drive for flood-affected families",
            body="Hope Welfare Org is collecting winter clothes and blankets for "
                 "flood-affected families in Nowshera. Drop-off at our Peshawar office.",
            community_id=_community_id(db, "peshawar"),
            status="published", is_verified_campaign=True, is_demo=True),
        CommunityPost(
            author_id=donor1.id, category="healthcare_awareness",
            title="Why I donate blood every 3 months",
            body="Donating blood is safe, takes about 15 minutes, and can save up to "
                 "three lives. Here is what the process looks like.",
            community_id=_community_id(db, "peshawar"),
            status="published", is_demo=True),
        CommunityPost(
            author_id=patient.id, category="patient_support",
            title="Looking for advice after knee surgery",
            body="My father had knee surgery last week. Any tips for home care and "
                 "physiotherapy in Peshawar?",
            community_id=_community_id(db, "peshawar"),
            status="published", is_demo=True),
        CommunityPost(
            author_id=donor2.id, category="medical_assistance",
            title="Free health camp this weekend in Hayatabad",
            body="A free health camp with basic check-ups will run this weekend in "
                 "Hayatabad Phase 2. All welcome.",
            community_id=_community_id(db, "peshawar"),
            status="published", is_demo=True),
        CommunityPost(
            author_id=donor1.id, category="ai_health_education",
            title="This doctor guarantees a cure for diabetes!",
            body="I found a doctor who guarantees a cure for diabetes with his special "
                 "treatment. Message me for details.",
            community_id=_community_id(db, "peshawar"),
            status="under_review", is_demo=True),
    ]
    db.add_all(posts)
    db.flush()
    db.add_all([
        CommunityComment(post_id=posts[0].id, author_id=donor2.id,
                         body="I am A-, not a match, but sharing this widely."),
        CommunityComment(post_id=posts[1].id, author_id=patient.id,
                         body="I will drop off blankets tomorrow. Thank you for organising this."),
        CommunityComment(post_id=posts[2].id, author_id=org.id,
                         body="Thank you for sharing your story!"),
    ])
    # One reported post (moderation demo): the medical-claim post.
    db.add(CommunityReport(
        post_id=posts[5].id, reporter_id=mod.id,
        reason="Medical claim",
        details="Post claims a guaranteed cure for diabetes.",
        status="open"))

    # --- Volunteer campaigns ----------------------------------------------
    camp1 = VolunteerCampaign(
        org_id=org.id, title="Blood Donation Drive — Peshawar",
        description="One-day blood donation drive at Lady Reading Hospital. "
                    "Volunteers help with registration and donor care.",
        category="blood_donation", city="Peshawar",
        start_date=_now() + timedelta(days=7),
        end_date=_now() + timedelta(days=7),
        volunteers_needed=20, status="active", is_demo=True)
    camp2 = VolunteerCampaign(
        org_id=org.id, title="Hospital Volunteer Day",
        description="Volunteers guide patients and families at Khyber Teaching "
                    "Hospital for a day.",
        category="volunteer_activities", city="Peshawar",
        start_date=_now() + timedelta(days=14),
        end_date=_now() + timedelta(days=14),
        volunteers_needed=15, status="active", is_demo=True)
    db.add_all([camp1, camp2])
    db.flush()
    # Phase 2: blood drive (category "blood_drive") for the drive calendar.
    camp3 = VolunteerCampaign(
        org_id=org.id, title="Blood Donation Drive — Hayatabad",
        description="One-day blood donation drive at Hayatabad Medical Complex. "
                    "Volunteers help with registration and donor care.",
        category="blood_drive", city="Peshawar",
        start_date=_now() + timedelta(days=10),
        end_date=_now() + timedelta(days=10),
        volunteers_needed=25, status="active", is_demo=True)
    db.add(camp3)
    db.flush()
    db.add(VolunteerRegistration(
        campaign_id=camp1.id, user_id=donor1.id, status="confirmed"))

    # --- Organ consent ------------------------------------------------------
    db.add(OrganConsent(
        user_id=patient.id, consent_status="interested",
        consent_recorded_at=_now(),
        referred_institution="SIUT Karachi (demo referral)",
        notes="Interested in learning more about organ donation.",
        is_demo=True))

    # --- Emergency request --------------------------------------------------
    db.add(EmergencyAssistanceRequest(
        requester_id=patient.id, emergency_type="Road accident — blood needed",
        patient_location="University Road, Peshawar",
        lat=34.0151, lng=71.5249, hospital_id=kth.id,
        hospital_name="Khyber Teaching Hospital", blood_group="O+", units=2,
        supply_needed="O+ blood, stretcher",
        contact_person="Bilal Ahmed", contact_phone="0300-0000006",
        urgency="critical", status="open",
        instructions="LifeLink AI is not an emergency service — call 1122 for real emergencies.",
        is_demo=True))

    # Second call of the Phase 2 seed: the top-of-function call ran
    # before the demo users existed, so the user-dependent rows were
    # skipped there. Now the users exist. (Idempotent.)
    seed_phase2_demo_data(db)

    # Second call: the top-of-function call ran before the demo users
    # existed, so the sample groups/posts were skipped there. Now the users
    # exist, so this call creates them (idempotent — the communities and
    # the backfill are no-ops on the second run).
    seed_communities(db)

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
        "communities": db.query(Community).count(),
        "community_groups": db.query(CommunityGroup).count(),
    }
