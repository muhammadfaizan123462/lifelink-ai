# LifeLink AI — Build Contract (single source of truth)

All workers MUST follow this file exactly. Do not invent different names, paths, or
field names. If a conflict arises, this file wins. Original code only — write it here,
never paste code from outside sources.

## Layout
```
~/workspace/lifelink/
  CONTRACT.md            (this file)
  README.md              (coordinator writes at the end)
  backend/
    requirements.txt
    run.py               (uvicorn entry: `python run.py`, port 8000, host 0.0.0.0)
    app/
      __init__.py
      main.py            (FastAPI app, mounts routers, serves frontend dist + /uploads, WS)
      database.py        (engine/session from DATABASE_URL env, default sqlite:///./lifelink.db;
                          get_db dependency; Base; init_db() = create_all)
      models.py          (ALL SQLAlchemy models — see Tables)
      schemas.py         (Pydantic v2 request/response models)
      auth.py            (JWT HS256 via python-jose; SECRET_KEY env or dev default;
                          pwd hashing via passlib bcrypt; get_current_user; require_role)
      seed.py            (seed_demo_data(db) — idempotent; DEMO-labelled fictional data)
      utils.py           (haversine distance, file upload validation, pagination helper)
      routers/
        __init__.py
        auth.py          (register/login/me)
        blood.py         (Module 1)
        hospitals.py     (Module 2)
        community.py     (Module 3)
        chat.py          (Module 4)
        matching.py      (Module 5)
        admin.py         (Module 6)
        health_lab.py    (base: 15 screeners)
        marketplace.py   (base: item donations)
        organ.py         (base: organ donor registration)
    tests/
      test_journeys.py   (Journeys A–F, API-level, pytest + TestClient)
  frontend/
    package.json, vite.config.ts, tsconfig.json, tailwind.config.js, postcss.config.js
    index.html, src/main.tsx, src/App.tsx, src/index.css
    src/api.ts           (fetch client, base '' same-origin, token from localStorage)
    src/auth.tsx         (AuthContext: login/register/logout/me)
    src/components/      (Layout, Nav, MapView, Badge, Modal, etc.)
    src/pages/           (16 pages — see Pages)
```

## Stack rules
- Python 3.12, FastAPI, SQLAlchemy 2.x, Pydantic v2. `pip install -r requirements.txt`
  into `backend/.venv`. requirements: fastapi, uvicorn[standard], sqlalchemy,
  pydantic, python-jose[cryptography], passlib[bcrypt], python-multipart,
  python-dotenv, httpx, pytest.
- DATABASE_URL env var switches DB. Default SQLite file `backend/lifelink.db`.
  All models must work on BOTH SQLite and PostgreSQL (no Postgres-only types;
  use String/Integer/Float/Boolean/DateTime/Text/JSON where JSON is needed).
- Node 24, Vite 5 + React 18 + TypeScript + react-router-dom 6 + Tailwind CSS 3.4
  (tailwind.config.js + postcss). `npm install && npm run build` must pass.
  Leaflet 1.9.4 used directly (imperative, in a useEffect wrapper) for maps —
  no API key, OpenStreetMap tiles.
- Frontend is served by FastAPI: after `npm run build`, copy `frontend/dist`
  into `backend/static/` (worker C does this once; main.py serves it) and API
  is mounted under `/api`. WebSocket at `/ws/notifications?token=JWT`.
- UI language: English. Every fictional/demo record is labelled DEMO in the UI.

## Auth & roles
- Roles: `donor`, `patient`, `hospital_staff`, `organization`, `moderator`, `admin`.
  A user has ONE primary role (plus `is_admin` flag for admin). Register accepts
  role; only `admin` can promote/demote and verify hospitals/organizations.
- JWT: `POST /api/auth/register` {name,email,password,role,city?,phone?} →
  201 user. `POST /api/auth/login` {email,password} → {access_token, token_type,
  user}. `GET /api/auth/me` → current user. Passwords bcrypt-hashed, never
  returned. `get_current_user` reads `Authorization: Bearer <token>`.
  `require_role(*roles)` dependency. All write endpoints need auth unless noted.
- Demo accounts (seeded, password `Demo1234!` for all):
  admin@lifelink.demo (admin), mod@lifelink.demo (moderator),
  staff@lrh.demo (hospital_staff, Lady Reading), donor1@lifelink.demo (donor, O+),
  donor2@lifelink.demo (donor, A-), patient@lifelink.demo (patient),
  org@lifelink.demo (organization, verified charity).

## Tables (models.py — exact class names)
Base: `User`, `UserProfile` (user_id FK, bio, city, phone, avatar_url, is_verified),
`OrganConsent` (user_id FK unique, consent_status: interested/registered/withdrawn,
consent_recorded_at, referred_institution, notes — SEPARATE table from User),
`MarketplaceItem` (donor_id FK, title, category, description, condition, city,
lat, lng, status: available/reserved/donated, image_url, created_at),
`MarketplaceRequest` (item_id FK, requester_id FK, message, status:
pending/accepted/declined/completed, handover_status, handover_at),
`Conversation`, `Message` (conversation_id FK, sender_id FK, body, attachment_url,
attachment_type, is_read, created_at), `ConversationParticipant`,
`Notification` (user_id FK, type, title, body, link, is_read, created_at),
`HealthScreening` (user_id FK, screener_id, answers JSON, result_band,
result_text, doctor_review_requested bool, doctor_review_status, created_at),
`AuditLog` (actor_id FK, action, entity_type, entity_id, details JSON, created_at).

Module 7 tables (exact names):
`BloodDonorProfile` (user_id FK unique, full_name, blood_group enum
A+/A-/B+/B-/AB+/AB-/O+/O-, city, lat, lng, contact_preference: app/phone/email,
availability_status: available/unavailable, last_donation_date nullable,
consent_to_requests bool, is_active),
`BloodDonationRequest` (requester_id FK, patient_ref (protected text, never full
name publicly), blood_group, units int, hospital_id FK nullable, hospital_name,
department, city, lat, lng, required_at datetime, urgency: low/medium/high/critical,
contact_person, contact_phone (private — only to matched donors), document_url
nullable, status: open/matched/fulfilled/cancelled, created_at),
`BloodDonorResponse` (request_id FK, donor_id FK, status: notified/accepted/declined/
completed, responded_at, notes),
`BloodRequestStatusHistory` (request_id FK, old_status, new_status, changed_by FK,
changed_at),
`Hospital` (name, slug unique, is_verified bool, verification_status:
pending/verified/rejected, address, city, lat, lng, phone, emergency_phone nullable,
departments JSON list, services JSON list, has_blood_bank bool, hours, last_updated_at,
is_demo bool=True for seeded),
`HospitalDepartment` (hospital_id FK, name, description),
`HospitalStaff` (hospital_id FK, user_id FK, role_in_hospital, is_authorized bool),
`HospitalVerificationDocument` (hospital_id FK, doc_type, file_url, status:
pending/approved/rejected, reviewed_by FK nullable, reviewed_at nullable),
`BloodBankProfile` (hospital_id FK unique, name, phone, hours, is_active),
`BloodInventory` (hospital_id FK, blood_group, units_available int, status:
available/unavailable/unconfirmed, verified_at datetime nullable, updated_by FK),
`MedicalSupplyInventory` (hospital_id FK, item_name, category: equipment/wheelchair/
oxygen/supplies/medicine, quantity int, status: available/unavailable/unconfirmed,
verified_at nullable, updated_by FK),
`InventoryUpdateLog` (hospital_id FK, updated_by FK, entity_type, entity_id,
old_value JSON, new_value JSON, created_at),
`HospitalReferral` (from_user FK, hospital_id FK, reason, status, created_at),
`EmergencyAssistanceRequest` (requester_id FK, emergency_type, patient_location,
lat, lng, hospital_id FK nullable, hospital_name, blood_group nullable, units
nullable, supply_needed, contact_person, contact_phone, urgency, status:
open/dispatched/resolved/cancelled, instructions, created_at),
`CommunityPost` (author_id FK, category enum: blood_donation/general_donations/
medical_assistance/organ_donation_education/healthcare_awareness/patient_support/
volunteer_activities/hospital_announcements/ai_health_education, title, body,
image_url nullable, campaign_id FK nullable, status: published/under_review/removed,
is_verified_campaign bool, created_at),
`CommunityPostMedia` (post_id FK, media_url, media_type),
`CommunityComment` (post_id FK, author_id FK, parent_id FK nullable (reply),
body, created_at),
`CommunityReaction` (post_id FK, user_id FK, reaction_type: like/share/save — use
`like` for like; share counted via shares_count on post),
`CommunityFollow` (follower_id FK, followee_user_id FK nullable, followee_org_id
FK nullable (User with role organization), created_at),
`CommunitySavedPost` (user_id FK, post_id FK, created_at),
`CommunityReport` (post_id FK nullable, comment_id FK nullable, reporter_id FK,
reason, details, status: open/reviewed/actioned/dismissed, created_at),
`ModerationAction` (moderator_id FK, target_type, target_id, action: remove_post/
warn_user/suspend_user/approve_post/dismiss_report, reason, created_at),
`VolunteerCampaign` (org_id FK (User), title, description, category, city,
start_date, end_date, volunteers_needed int, status: active/closed, created_at),
`VolunteerRegistration` (campaign_id FK, user_id FK, status: registered/confirmed/
cancelled, created_at).

Common: every table has `id` Integer PK, `created_at` DateTime default utcnow,
`updated_at` DateTime default/onupdate where sensible. FKs with ondelete SET NULL
or CASCADE as appropriate. Indexes on: blood_group+city, hospital city, post
category+created_at, request status, user email unique.

## API endpoints (routers/*.py — exact paths)
- auth.py: POST /api/auth/register, POST /api/auth/login, GET /api/auth/me,
  GET /api/users/{id} (public-safe profile: name, role, city, verified — NO phone/email).
- blood.py: POST /api/blood/donors (register/update own profile),
  GET /api/blood/donors?blood_group&city&lat&lng&radius_km (public list: name, group,
  city, distance, availability — NO contact info),
  POST /api/blood/requests, GET /api/blood/requests?blood_group&city&status&urgency,
  GET /api/blood/requests/{id}, POST /api/blood/requests/{id}/respond {status, notes},
  POST /api/blood/requests/{id}/close {status: fulfilled/cancelled},
  GET /api/blood/requests/{id}/history. Creating a request notifies matching donors
  (create Notification rows + WS broadcast).
- hospitals.py: GET /api/hospitals?city&verified&has_blood_bank, GET /api/hospitals/{id},
  POST /api/hospitals (admin or hospital_staff; creates pending verification),
  PUT /api/hospitals/{id} (owner staff/admin), POST /api/hospitals/{id}/verify
  (admin only), GET /api/hospitals/{id}/inventory, PUT /api/hospitals/{id}/inventory
  (staff/admin; blood + supplies; sets status + verified_at=now; writes InventoryUpdateLog),
  GET /api/hospitals/{id}/staff, POST /api/hospitals/{id}/staff (admin),
  GET /api/hospitals/{id}/requests (blood requests naming this hospital; staff/admin),
  POST /api/emergency (create emergency request), GET /api/emergency?status&city,
  GET /api/emergency/{id}, PUT /api/emergency/{id}/status (staff/admin).
  NOTE: never invent stock — seeded inventory has explicit verified_at + status;
  unconfirmed where not verified.
- community.py: GET /api/community/posts?category&trending, POST /api/community/posts
  (title, body, category, image_url optional), GET /api/community/posts/{id},
  POST /api/community/posts/{id}/like, POST /api/community/posts/{id}/comment
  {body, parent_id?}, POST /api/community/posts/{id}/share, POST
  /api/community/posts/{id}/save, POST /api/community/posts/{id}/report {reason},
  POST /api/community/posts/{id}/follow-author, GET /api/community/campaigns,
  POST /api/community/campaigns (organization), GET /api/community/campaigns/{id},
  POST /api/community/campaigns/{id}/register (volunteer), GET /api/community/trending.
  Medical-claim posts auto-flagged `under_review` when body contains claim keywords
  (doctor/cure/guarantee/treatment) — implement simple keyword list in router.
- chat.py: GET /api/chat/conversations, POST /api/chat/conversations {participant_id,
  context_type?, context_id?}, GET /api/chat/conversations/{id}/messages,
  POST /api/chat/conversations/{id}/messages {body, attachment_url?},
  POST /api/chat/conversations/{id}/read, POST /api/chat/conversations/{id}/report,
  POST /api/chat/conversations/{id}/block. Attachments: images/PDF only, max 10MB
  (enforced in utils). WS broadcast on new message.
- matching.py: GET /api/match/items?q&category&city (item donations with match
  explanation), GET /api/match/blood?blood_group&city&urgency (donors + banks with
  match explanation), GET /api/match/hospitals?service&city (verified first, newest
  verified_at first, with explanation), GET /api/match/organ (returns referral info
  ONLY: authorized institutions list + how to contact — no matching).
  Every result includes `match_reasons: [strings]`.
- admin.py (admin/moderator only): GET /api/admin/verifications?type&status,
  POST /api/admin/verifications/{kind}/{id}/approve|reject,
  GET /api/admin/reports (community reports + suspicious requests),
  POST /api/admin/reports/{id}/resolve {action, notes},
  GET /api/admin/users?search, POST /api/admin/users/{id}/suspend|unsuspend,
  GET /api/admin/audit-log, GET /api/admin/inventory-monitor (hospitals whose
  inventory is stale >7 days), GET /api/admin/stats (counts).
- health_lab.py: GET /api/health-lab/screeners (list of 15: id, name, description,
  questions count, disclaimer), GET /api/health-lab/screeners/{id},
  POST /api/health-lab/screen/{id} {answers} → {band: low/moderate/high,
  result_text, recommendations, disclaimer: "Preliminary result only — not a
  diagnosis", doctor_review_available: true}, POST /api/health-lab/screenings/{id}/
  request-review, GET /api/health-lab/my-screenings. Screeners (15, questionnaire/
  rule-based, NO fake ML claims, NO fake accuracy): diabetes_risk, hypertension_risk,
  heart_disease_risk, anemia_risk, asthma_copd, kidney_disease_risk, liver_disease_risk,
  thyroid_risk, depression_phq2, anxiety_gad2, tb_symptoms, hepatitis_risk, dengue_risk,
  malaria_risk, vitamin_d_deficiency. Scoring: weighted sum of answers → bands.
  Questions defined in `backend/app/screeners.py` as data (each: id, text, type
  yes_no/scale/choice, weight). Frontend renders from GET.
- marketplace.py: GET /api/marketplace/items?category&city&status,
  POST /api/marketplace/items, GET /api/marketplace/items/{id},
  POST /api/marketplace/items/{id}/request {message}, POST
  /api/marketplace/requests/{id}/accept|decline|complete (donor),
  GET /api/marketplace/my-requests.
- organ.py: POST /api/organ/register-interest {consent_status, institution},
  GET /api/organ/my-consent, POST /api/organ/withdraw-consent,
  GET /api/organ/institutions (authorized transplant institutions list — seeded,
  DEMO-labelled, e.g. "SIUT Karachi (demo referral)", "Shaukat Khanum (demo referral)",
  "PKLI Lahore (demo referral)").
- Uploads: POST /api/upload (auth; image/pdf only, ≤10MB) → {url: /uploads/<name>}.
  Files stored under backend/uploads/. Served statically.
- WS: /ws/notifications?token=JWT — server pushes JSON {type, title, body, link}
  on: blood request created (to matching donors), request response, new chat message,
  inventory updated, moderation action. Keep a simple in-memory connection registry
  in main.py (demo-grade; note the limit in README).
- GET /api/health → {ok: true, version, db: "sqlite"|"postgres"}.
- Errors: consistent {detail: "..."}; 401 unauthenticated, 403 wrong role,
  404 not found, 422 validation.

## Frontend pages (src/pages/, routes in App.tsx)
1. /blood — BloodDonationHome (hero, stats, quick actions, open urgent requests)
2. /blood/register — RegisterDonor (form per Module 1)
3. /blood/request — RequestBlood (form per Module 1)
4. /blood/find — FindDonors (search by group+city, map, distance, contact via request)
5. /blood/requests/:id — BloodRequestDetails (status timeline, responses, accept/decline)
6. /hospitals — HospitalFinder (search, filters, Leaflet map with markers)
7. /hospitals/:id — HospitalDetails (directory info, inventory states, departments)
8. /hospitals/:id/dashboard — HospitalDashboard (staff/admin: profile, requests, staff)
9. /hospitals/:id/inventory — HospitalInventory (staff/admin: update blood + supplies)
10. /emergency — EmergencyAssistance (form + list + "NOT an emergency service" banner)
11. /community — CommunityFeed (posts, categories, trending, create button)
12. /community/new — CreatePost
13. /community/:id — PostDetails (comments, replies, like/share/save/report)
14. /org/:id — OrganizationProfile (org info, campaigns, follow)
15. /campaigns — VolunteerCampaigns (list + register)
16. /admin/moderation — ModerationDashboard (admin/moderator: reports, verifications,
    suspicious requests, audit log, user suspension)
Plus: / (home/landing with module cards), /login, /register, /profile,
/health-lab (list of 15 screeners), /health-lab/:id (questionnaire + result),
/marketplace (items), /marketplace/new, /organ (organ registration + institutions),
/chat (conversations), /chat/:id, /admin (admin stats + links).
Nav must link all 16 module pages. Every page calls the real API (no mock data in
the frontend — seed data comes from the backend). Show DEMO badges on seeded records.
Show the blood-compatibility disclaimer on every blood page: "Compatibility testing
is done by the hospital blood bank — this app never decides compatibility."
Show "LifeLink AI is not an emergency service" on the emergency page.

## Seed data (seed.py — Peshawar-based, ALL labelled DEMO)
- Hospitals (is_demo=True, is_verified=True for 2, pending for 1): Lady Reading
  Hospital (Peshawar, 34.0080, 71.5780), Khyber Teaching Hospital (34.0151, 71.5249),
  Hayatabad Medical Complex (33.9980, 71.4450). Departments + services seeded.
  Blood inventory seeded per hospital with explicit verified_at (some groups
  available, some unavailable, some unconfirmed). Supplies seeded (wheelchairs,
  oxygen cylinders, etc.) with mixed states.
- Donors: 8 demo donors across O+, A-, B+, AB-, O-, A+, B-, AB+ in Peshawar/
  Mardan/Nowshera with availability mixed; last_donation_date optional.
- Blood requests: 3 open (one critical O+ at Lady Reading, one A- at KTH, one
  B+ fulfilled example with history), with responses.
- Marketplace: wheelchair, oxygen concentrator, crutches, hospital bed, baby
  incubator (demo), with one completed handover example (Journey C data).
- Community: 6 posts across categories incl. one verified charity campaign post,
  comments, one reported post (for moderation demo).
- Campaigns: 2 volunteer campaigns (blood drive, hospital volunteer day).
- Organ: 1 demo consent record (patient user) + institutions list.
- Emergency: 1 open demo emergency request.
- Users: the 7 demo accounts above + a few extra donors/patients.
- Health Lab: 15 screeners defined in screeners.py (not seed).

## Tests (tests/test_journeys.py — worker D, API-level, TestClient)
Journey A: register donor O+ → create O+ request (critical, Lady Reading) →
assert donor got Notification → donor accepts → request fulfilled → history shows
transitions. Journey B: staff login → update blood inventory → GET hospital shows
new units + verified_at updated. Journey C: patient requests wheelchair item →
donor lists wheelchair → recipient requests → donor accepts → complete → handover
tracked. Journey D: create campaign post → comment + share + report → moderator
resolves report. Journey E: register organ interest → consent row separate from
User → institutions returned, no matching endpoint. Journey F: run diabetes_risk
screener → band returned + disclaimer present → request doctor review → status set.
Plus: auth (wrong password 401, wrong role 403), contact privacy (public donor list
has no phone/email), inventory never invented (unconfirmed state exists).
Run: `cd backend && .venv/bin/python -m pytest tests/ -q`.

## Honest limits (state in README, never hide)
- SQLite locally; Postgres via DATABASE_URL (same models). No migrations (create_all).
- WebSocket is in-memory (single process) — not multi-instance safe.
- Maps are Leaflet/OSM (no key) — fine for demo, not a production map SLA.
- No real SMS/email — notifications are in-app + WS only.
- Screeners are questionnaire/rule-based, NOT ML models — labelled preliminary.
- No real hospital API integration — manual staff updates; API-integration design
  noted in README as a future step.
- Demo data is fictional and labelled DEMO everywhere; no real patient data.
- Security is demo-grade: dev JWT secret default, no rate limiting, no HTTPS
  enforcement — production hardening required before any real use.
