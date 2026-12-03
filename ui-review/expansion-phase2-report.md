# LifeLink AI — Expansion Phase 2 Report (Ecosystem)

**Date:** 2026-12-04 (build session, PKT night) · **Status: BUILT + VERIFIED LOCALLY — NOT pushed, NOT deployed.**
Push needs the user's approval; the parent agent re-verifies and handles the push/deploy.

**Live bundle (local):** `index-CCnFC6Xa.js` · **Previous live bundle:** `index-Ce7a8U1n.js` (Phase 1, commit 9d6b252a)
**Tests:** pytest **89 passed, 0 failed** (69 pre-Phase 2 + 20 Phase 2) · **E2E:** `phase2-e2e.py` **142 passed, 0 failed** · **tsc:** clean · **Demo credentials in bundle:** 0

Phase 1 (trust + blood loop) is untouched except for the small, deliberate
extensions listed in §2. Phase 3 (intelligence) is NOT started.

---

## 1. What was built

All Phase 2 scope from `expansion-brief.md`, backend + frontend + i18n.

### Backend — new router `backend/app/routers/ecosystem.py` (35 routes, `/api/eco`)

| Area | Endpoints |
|---|---|
| Doctors | `GET /doctors` (specialty/city filter), `GET /doctors/{id}` |
| Appointments | `POST /appointments` (duplicate pending → 409), `GET /appointments/mine`, `POST /appointments/{id}/cancel`, `POST /appointments/{id}/decide` (admin or staff of the doctor's hospital; 403 otherwise) |
| Pharmacy | `GET /pharmacies` (name search, 24h filter), `GET /medicines` (name/category search) |
| Labs | `GET /labs` (test search, home-sampling filter) |
| Ambulance | `GET /ambulance` (provider-type filter) |
| Vitals | `GET /vitals` (member/kind filter), `POST /vitals` (BP needs both numbers → 400; other kinds need a value → 400), `DELETE /vitals/{id}` (owner-only, 204) |
| Reminders | `GET /reminders`, `POST /reminders`, `POST /reminders/{id}/done`, `DELETE /reminders/{id}` |
| Family | `GET /family`, `POST /family` (consent_given=false → 400), `PUT /family/{id}`, `DELETE /family/{id}` (owner-only) |
| Education | `GET /education` (search/category), `GET /education/{id}` |
| Help requests | `GET /help-requests`, `POST /help-requests`, `POST /help-requests/{id}/fulfill`, `POST /help-requests/{id}/cancel` (owner-only) |
| Caregivers | `GET /caregivers`, `POST /caregivers` (one listing per user → 409), `DELETE /caregivers/{id}` |

### Backend — extensions to existing routers (Phase 2)

- `hospitals.py`: `GET /hospitals?service=` (case-insensitive substring match
  against services + departments) and `?wheelchair_accessible=` filters;
  `HospitalOut.wheelchair_accessible` (coerced with `bool()` — the column is
  NULL on pre-Phase 2 rows).
- `marketplace.py`: medicine-category block on create (medicine/medicines/
  prescription/drug/drugs → 400); `expires_at = created_at + 30d` on create;
  lazy expiry sweep on list (expired → status "expired"); `POST
  /items/{id}/mark-given` (donor or admin only → 403 otherwise; status
  becomes `"donated"`).
- `trust.py`: `VerificationRequestCreate.kind` gains `"volunteer"`;
  `TrustReportCreate.target_type` gains `"marketplace_item"`.
- `admin.py`: `_verify_decision` volunteer branch sets
  `UserProfile.is_verified` + `User.is_verified`; `_trust_action_effect`
  marketplace_item branch hides the listing (status "removed").
- `community.py`: campaign category filter (`?category=blood_drive`);
  `POST /campaigns/{id}/unregister` (RSVP cancel); `GET
  /campaigns/{id}/my-registration` (drives the RSVP button label);
  organiser dashboard `GET /campaigns/{id}/registrations` (cancelled RSVPs
  excluded — the dashboard shows who is actually coming),
  `POST .../registrations/{reg_id}/confirm`, `POST /campaigns/{id}/close`;
  `_post_out` carries `author_is_verified` (new `_author_is_verified`
  helper, admin-granted volunteer verification only).

### Backend — models, schemas, migration

- 12 new tables in `models.py`: Doctor, AppointmentRequest, Pharmacy,
  MedicineInfo, Lab, AmbulanceProvider, VitalReading, HealthReminder,
  FamilyMember, EducationArticle, HelpRequest, Caregiver; plus
  `Hospital.wheelchair_accessible` and `MarketplaceItem.expires_at`.
- Migration `v1_phase2` in `migrations.py`: adds both columns, backfills
  marketplace `expires_at = created_at + 30d`. Verified on the real
  pre-Phase 1 local DB pattern (see the migration test).
- Seed data (`seed.py`): 6 fictional doctors, 4 pharmacies, 8 medicine-info
  entries (NO dosage anywhere), 3 labs, 3 ambulance providers (Rescue 1122
  + Edhi 115), 8 Urdu education articles, 2 caregivers, 2 help requests,
  blood-drive campaign camp3 ("Blood Donation Drive — Hayatabad", category
  `blood_drive`); LRH + KTH wheelchair-accessible, HMC not.

### Frontend — 13 new pages + hub

| Route | Page |
|---|---|
| `/services` | Services hub (13 cards) |
| `/doctors` | Doctor directory + appointment request form (specialty/city filters; `?specialty=` deep link) |
| `/appointments` | My appointments (status + cancel) — Protected |
| `/pharmacy` | Pharmacy directory (24h filter) + medicine info (no-dosage banner) |
| `/labs` | Lab directory (test search, home-sampling filter) |
| `/ambulance` | Ambulance + wheelchair-transport numbers (1122 banner, tel: links) |
| `/first-aid` | First-aid guides: CPR (5 steps), bleeding, burns, choking (4 each) |
| `/my-health` | Screening history + vitals log (SVG trend chart, BP only when ≥2 readings) + reminders + print summary — Protected |
| `/family` | Family profiles (consent-gated CRUD) — Protected |
| `/learn` | Education library (search/category + article reader) |
| `/help` | Community help requests (transport/wheelchair/accompany/lab/other) |
| `/drives` | Blood-drive calendar (RSVP/cancel + organiser dashboard + confirm/close) |
| `/maternal` | Vaccination schedule (Pakistan EPI, birth–15 mo) + paediatrician/maternity links + reminder shortcut |
| `/elderly` | Step-free hospitals + caregivers + help-request shortcut |

### Frontend — edits to existing pages

- `Layout.tsx`: new "Services" dropdown (14 links, scrollable) + mobile
  "More" sheet includes the services links.
- `Home.tsx`: new "Health Services" action card → `/services`.
- `HospitalFinder.tsx`: service search input + wheelchair-only checkbox
  (`?service=` deep link from Maternal page); cards show services +
  wheelchair badge.
- `Organ.tsx`: FAQ (4 Q&A) + myths/facts (4 pairs) — static, verified facts
  only, consistent with the Act 2010 info already on the page.
- `CommunityFeed.tsx` / `PostDetails.tsx`: green "Verified volunteer" badge
  next to the author name when `author_is_verified` (with the
  `phase2.community.verifiedVolunteerNote` explaining it is admin-checked,
  not official/government verification).
- `VolunteerCampaigns.tsx`: link to the new `/drives` page.
- `MarketplaceItem.tsx`: donor-only "Mark as given away" button (new keys
  `marketplace.item.markGiven` / `markedGiven` in both languages).
- `App.tsx`: all 14 routes registered (`/appointments`, `/my-health`,
  `/family` behind `Protected`).

### i18n

- New `frontend/src/i18n/phase2.ts`: **345 keys, EN + UR sets identical**
  (verified by script). Urdu is agent-written, still needs a native-speaker
  check — same standing note as Phase 1.
- `common.ts`: 13 new `nav.*` keys + `common.delete` / `common.edit`
  (both languages). Admin page untouched (English-first by design).

---

## 2. Bugs found during verification (all fixed)

1. **Campaign dashboard listed cancelled RSVPs.** The organiser list
   returned every registration, so a cancel + re-register showed 2 rows.
   Fixed in the endpoint: only `registered`/`confirmed` are listed.
   (`tests/test_phase2.py::test_campaign_tools` caught it; 18/19 → fixed.)
2. **Phase 2 demo data never seeded on a pre-Phase 2 database.**
   `seed_demo_data` returns early when users exist, and `v1_phase2` only
   added columns — so the local dev DB (and any warm DB) had empty
   directories: `/api/eco/doctors` returned `[]`. Fixed by extracting the
   Phase 2 block into idempotent `seed_phase2_demo_data(db)` (per-row
   existence checks, like `seed_communities`), called before the early
   return and again at the end of `seed_demo_data`. Verified on a scratch
   copy of the real DB (0 → 6 doctors, 4 pharmacies, 8 medicines, 3 labs,
   3 ambulance, 8 articles, 2 caregivers, 2 help requests, camp3 added;
   second run = no-op) and covered by a new test
   (`test_seed_phase2_backfills_pre_phase2_db`).
3. **Hospital service lists were stale (Maternity/ICU missing).** The local
   DB was seeded before those services were added to the specs, so
   `?service=Maternity` returned 0 hospitals and the Maternal page's link
   was dead. Fixed with an additive sync inside `seed_phase2_demo_data`:
   missing spec services/departments are appended for the three demo
   hospitals; nothing is ever removed (admin edits preserved). Live check
   after fix: Maternity → 2 hospitals (LRH, KTH).
4. **My-registration endpoint missing.** The RSVP button had no way to know
   the user's current state. Added `GET
   /campaigns/{id}/my-registration` (+ test + frontend wiring).
5. **Organiser dashboard hidden from admins.** Backend allows admin or org;
   frontend only checked org. Fixed (`user.is_admin || org_id` match).
6. **Empty chart card.** MyHealth rendered an empty card when fewer than 2
   BP readings existed. Now gated on `≥2` BP readings.
7. **Stray test assertion in `test_campaign_tools`.** Line 792 asserted
   `status == "confirmed"` on the *donor's* my-registration response
   (status `None` by design, already asserted on the line above); the
   patient-confirmed state is correctly asserted at line 783. The stray
   line was deleted. The endpoint itself was correct — the full suite
   caught it, `test_phase2.py` re-run: **20/20 passed** after the fix.

E2E expectations corrected (code was right, my expectations were wrong):
`mark-given` sets status `"donated"` (not `"given"`); re-registering while
registered is idempotent `201 + {already: true}` (pre-existing endpoint
behaviour), not 409.

---

## 3. Verification performed

### Backend tests — pytest

- `tests/test_phase2.py`: **20 tests** (19 original + 1 new backfill test),
  all passing. New tests cover every endpoint/flow: appointments (create /
  duplicate 409 / decide / cancel / permissions / 404 / 401), pharmacy +
  medicines (no `dosage` field anywhere), labs, ambulance, vitals
  (BP 400, delete, per-user isolation), reminders, family (consent 400,
  update, per-user isolation), education, help requests, caregivers
  (duplicate 409), marketplace (medicine block 400, `expires_at`,
  mark-given + 403, report), volunteer verification → badge, campaign
  tools (filter, RSVP, my-registration, cancel, dashboard, confirm,
  close), hospital service + wheelchair filters, migration v1_phase2 on an
  old DB, seed backfill on a pre-Phase 2 DB.
- **Full suite: 89 passed, 0 failed** (69 pre-Phase 2 + 20 Phase 2),
  final run after all fixes (13m46s). One failure appeared in an
  intermediate run — the stray test assertion in §2 bug 7 — fixed, and
  the suite re-run clean.
- `npx tsc --noEmit`: clean (one fix needed: missing `Link` import in
  VolunteerCampaigns.tsx).
- `npm run build`: clean (pre-existing chunk-size warning only); copied to
  `backend/static`. **Bundle: `index-CCnFC6Xa.js`** (+ `index-JVbzpht5.css`).

### Local E2E — `ui-review/phase2-e2e.py` (log: `phase2-e2e.log`)

**142 checks, 0 failed.** Covers regressions (health ok, 25 screeners, 26
disease models, 11 organ centres, 10 communities, Phase 1 notification
preferences) plus every Phase 2 flow end-to-end against the locally served
backend, with fresh `phase2verify-*` users deleted afterwards (cleanup
verified: 0 left). First run was 138/141; the 3 failures were the bugs in
§2 (maternity stale data, mark-given status expectation, double-RSVP
expectation) — re-run after fixes: **142/142**.

### Local smoke (live server, port 8000)

- `/` 200, `/api/health` ok, `/services` + `/my-health` 200 (SPA fallback).
- Served `index.html` references `index-CCnFC6Xa.js`.
- Doctors 6, pharmacies 4, medicines 8, labs 3, ambulance 3, articles 8,
  wheelchair hospitals 2, maternity hospitals 2, dialysis hospitals 2,
  blood drives 1 ("Blood Donation Drive — Hayatabad").
- **0 demo credentials in the built bundle** (`Demo1234!`: 0,
  `lifelink.demo`: 0). New routes present in the bundle (`/services`,
  `/doctors`, `/my-health`, `/first-aid`, `blood_drive`, `phase2.services`).

### Frontend self-review (Phase 1 lessons)

- Every field the frontend reads was checked against the API schema/out
  helper: `AppointmentOut` (doctor_name/specialty/hospital_name/note),
  `_vital_out` (member_name), `HelpRequestOut` (user_name/user_id),
  campaign registration dicts (user_name), `DoctorOut`,
  `Pharmacy`/`Lab`/`AmbulanceProvider` (services/tests/areas), `Screening`.
  All present — no "not recorded"-style dead reads.
- Every button/control renders in the state the user first sees it
  (loading flags + skeletons on all list pages; sign-in notes where a
  submit is disabled; consent hint always visible under the Family form).
- i18n: 345 EN keys == 345 UR keys, exact set match.

---

## 4. Guardrails — how they were kept

- No AI doctor/diagnosis/prescriptions/doses: vitals are stored, never
  interpreted (the trend chart is a line of the user's own numbers, no
  thresholds or labels); medicine info has no dosage field anywhere
  (asserted in tests); screenings are the existing questionnaire flow.
- No live bed/ICU/blood stock: ambulance page is contact numbers only, with
  an explicit "never shows a vehicle as available" note + 1122 banner.
- No ambulance dispatch, no organ matching/buying: Organ FAQ/myths repeat
  the Act 2010 facts (free/sadqa only, selling is a crime, family must
  agree, pledge is withdrawable).
- No public donor phones: caregivers/help requests show no phone numbers;
  contact goes through the app.
- No fake verified badges: the volunteer badge is admin-granted only
  (`_verify_decision` volunteer branch) and labelled as admin-checked, not
  official.
- No unverified medicine marketplace: medicine listings blocked (400).
- Demo data labelled (`is_demo` badges on directory rows).
- Urdu-first + RTL: all 345 new strings in EN + UR; Admin page untouched.

---

## 5. Commands (for the parent's re-verification)

```bash
cd ~/workspace/lifelink/backend
.venv/bin/python -m pytest tests/ -q            # expect 89 passed
cd ../frontend && npx tsc --noEmit && npm run build
# local serve: cd ../backend && .venv/bin/python run.py  (port 8000)
cd ../ui-review && python3 phase2-e2e.py         # expect 142 passed, 0 failed
```

Server used for this verification is still running on port 8000
(PID in `/tmp/lifelink-phase2-server.pid`).

---

## 6. What I could NOT verify

- **Visual check in a real browser** (subagents have no live browser):
  the 14 new pages + nav dropdown + Organ FAQ/myths + badge rendering have
  NOT been seen rendered. Needs the parent's live-browser visual passes
  (2–3x per the user's QA rule) after deploy — especially mobile width
  (360px), Urdu RTL layout of the new pages, and the Services dropdown.
- **Service-worker registration / offline behaviour** of the new pages
  (same standing gap as Phase 1).
- **Pashto**: Phase 2 adds no Pashto strings (brief scope was Urdu-first);
  Pashto + Roman Urdu are Phase 3.
- **Real-device checks**: click-to-call numbers, print summary.

## 7. Honest limitations

- **Directories are demo data.** All doctors, pharmacies, labs, ambulance
  providers, articles, caregivers and help requests are fictional Peshawar
  demo entries (`is_demo`), labelled in the UI. No live directory exists.
- **Appointments are requests, not bookings.** No slot is guaranteed; the
  hospital confirms/declines in the app. The decide action is admin or
  hospital-staff only — a real hospital would need its staff accounts
  linked (the staff check exists: `_is_staff_of_hospital`).
- **No live BISP-style lookup, no real lab integration, no push
  notifications for reminders** (reminders are in-app records; the
  "remind me" time is stored, no delivery mechanism yet — Phase 3's web
  push is the intended home).
- **Education articles are agent-written Urdu, NOT clinician-reviewed**
  (`reviewed=false` on all 8; the page shows the "not reviewed" label and
  the disclaimer). A clinician review pass is still owed.
- **Urdu strings are agent-written** and need a native-speaker check (same
  standing note as Phase 1).
- **Vercel /tmp SQLite resets per instance** (standing limitation): user
  data created on the live deployment resets on cold start; the seed
  backfill only affects the demo directories.
- **The organiser dashboard for the seeded blood drive is visible only to
  the org account (`org@lifelink.demo`) or an admin** — a normal user
  signing in will not see it (by design).
- **HMC `wheelchair_accessible` is NULL in old DBs** (column added without
  a default); the API coerces it to `false`, so behaviour is correct, but
  the stored value is NULL rather than false.
- **Seed backfill is additive only**: if an admin deletes ALL demo doctors,
  the next startup re-seeds them (the guard is per-row by name; deleting
  the whole demo set looks like a fresh DB for those tables).

## 8. Files changed (for the push)

Backend: `app/models.py`, `app/schemas.py`, `app/migrations.py`,
`app/seed.py`, `app/routers/ecosystem.py` (new), `app/routers/hospitals.py`,
`app/routers/marketplace.py`, `app/routers/trust.py`,
`app/routers/admin.py`, `app/routers/community.py`,
`tests/test_phase2.py`.
Frontend: `src/i18n/phase2.ts` (new), `src/i18n/index.tsx`,
`src/i18n/common.ts`, `src/i18n/marketplace.ts`, `src/api.ts`,
`src/App.tsx`, `src/components/Layout.tsx`, new pages
`Services, Doctors, Appointments, Pharmacy, Labs, Ambulance, FirstAid,
MyHealth, Family, Learn, HelpRequests, BloodDrives, MaternalChild,
ElderlyCare`, edits to `HospitalFinder, Home, Organ, CommunityFeed,
PostDetails, VolunteerCampaigns, MarketplaceItem`, `backend/static/*`
(rebuilt bundle `index-CCnFC6Xa.js`).
Docs: `ui-review/phase2-e2e.py`, `ui-review/phase2-e2e.log`,
`ui-review/expansion-phase2-report.md` (this file).

**Not pushed / not deployed.** No binaries were pushed (PNG icons already
in the repo; no new binary files). `lifelink.db`, `.venv`, `node_modules`,
`frontend/dist` are not part of the push.
