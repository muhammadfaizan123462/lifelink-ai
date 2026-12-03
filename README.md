# LifeLink AI — Blood Donation, Hospital Network, Emergency Assistance & Community

Private local demo build (from scratch — no prior LifeLink app existed).
**Nothing here is deployed, published, or connected to a real service.**
All hospital/donor/patient records are **fictional sample data shown for demonstration**.

## What it is

- **Base app:** user profiles + JWT auth + role-based access (donor, patient,
  hospital_staff, organization, moderator, admin); **AI Health Lab** with 25
  questionnaire/rule-based preliminary screeners (each labelled
  "Preliminary result only — not a diagnosis", with a doctor-review request
  flow — these are NOT ML models and claim no accuracy); general donation
  marketplace (list / request / accept / handover tracking); organ donor
  registration (consent stored in a SEPARATE table; referral to authorized
  transplant institutions ONLY — no organ matching, no trading); messaging;
  admin system.
- **Module 1 — Blood Donation Network:** donor registration, blood requests,
  donor discovery by group + location (approximate distance, privacy-protected
  contact — phone/email are NEVER in public responses), accept/decline,
  response tracking, close when fulfilled. Compatibility is NEVER decided by
  software — the hospital blood bank does all testing; the app says so on
  every blood page.
- **Module 2 — Hospital & Blood Bank Network:** hospital directory
  (verified/unverified, map, departments, services, hours, last-updated),
  staff inventory updates (blood + supplies) with three states —
  Available / Unavailable / Availability unconfirmed — never invented stock,
  hospital dashboard, hospital verification (docs + admin approval), and an
  emergency-assistance workflow that states clearly LifeLink AI is NOT an
  emergency service.
- **Module 3 — Community:** feed, campaigns, likes/comments/replies/share/
  follow/save/report/block, trending, 9 categories, safety moderation
  (misinformation flags, suspicious-fundraising review, medical-claim
  auto-review, organ-trading and blood-sale content blocked, reporting +
  appeal via admin resolution).
- **Module 4 — Chat:** secure 1:1 messaging with read receipts, image/PDF-only
  attachments (≤10 MB), report/block, WebSocket live delivery.
- **Module 5 — Smart matching:** item / blood / hospital matching, every result
  carrying `match_reasons` explaining WHY; organ = referral info only.
- **Module 6 — Admin & verification:** donor/hospital/org verification,
  reported posts, suspicious requests, moderation, fake-account/suspension,
  inventory-staleness monitor, audit logs, stats.
- **Module 7 — Database:** 35 tables (11 base + 24 module tables) with FKs,
  indexes, timestamps, privacy controls. See `CONTRACT.md` for the full list.
- **Module 8 — Pages:** all 16 required pages as frontend routes, plus home,
  auth, profile, health-lab, marketplace, organ, chat, admin, notifications.

## Stack

- Backend: FastAPI + SQLAlchemy 2.x + Pydantic v2, JWT (python-jose, bcrypt).
  Default DB is SQLite (`backend/lifelink.db`); set `DATABASE_URL` to a
  PostgreSQL URL and the same models run on Postgres (no Postgres-only types).
- Frontend: Vite 5 + React 18 + TypeScript + Tailwind 3.4 + Leaflet/OSM maps
  (no API key). The production build lives in `backend/static/` and is served
  by FastAPI at `/`. API under `/api`, WebSocket at `/ws/notifications`.
- Tests: pytest + TestClient, temp DB per test (real DB never touched).

## UI — Urdu-first redesign (Dec 2026)

- Public UI is Urdu-first with an English toggle (اردو / English) in the
  header, persisted in localStorage; Urdu sets `<html dir="rtl">`.
  Fonts: Noto Nastaliq Urdu (headings) + Noto Naskh Arabic (body).
- Strings live in `frontend/src/i18n/<domain>.ts` (one dict per domain,
  `<domain>En` + `<domain>Ur`, keys namespaced like `home.hero.title`).
  `frontend/src/i18n/index.tsx` merges them and provides `useLang()` /
  `t(key, vars)` with English fallback. Add a key to BOTH dicts; admin
  pages stay English-first (`i18n/admin.ts` is intentionally empty).
  All Urdu strings are agent-written and still need a native-speaker check.
- Layout: desktop nav with "More" menu + mobile bottom tab bar (Home,
  Blood, Emergency, Hospitals, More); a visible amber demo-data ribbon
  labels all sample figures. Login page shows NO demo credentials (they
  stay documented in this README only); demo login itself still works.
- Design tokens in `frontend/src/index.css`: clinical crimson #991B1B,
  soft rose #FEE2E2, warm cream #FFF7ED, medical green #ECFDF5,
  background #F8FAFC, text #1E293B; content max-width ~1200–1320px.
- Key flows: Emergency is a 3-step form (need → where → contact) with a
  permanent Rescue 1122 / Edhi 115 notice; Disease starts with red-flag
  triage, then staged symptom search → body-system categories → chips;
  Organ has three sections (understand / register interest / authorized
  institutions) with Sadqa explained as charity, never payment;
  /blood/donors redirects to /blood/find. API requests time out after
  10s and surface a retryable error (`LoadError`).

## UI — Round 2 polish (Dec 2026)

- Skeleton flash reduced: loading skeletons now match the loaded card
  dimensions (Home stat cards + campaigns, Disease model cards + tab
  buttons, Emergency/Profile lists, BloodHome/FindDonors lists,
  HealthLab screener cards, HospitalDetails blood inventory). Loading
  states are kept; no fake instant data.
- Emergency page: quick-contact cards (Rescue 1122 `tel:1122`, Edhi 115
  `tel:115`, nearby hospitals) + a "while you wait" note fill the space
  below the form. Find Donors: donor eligibility checklist + donation
  tips. BloodHome has a bottom eligibility pointer. Other main pages
  were swept and already fill their space with content or proper empty
  states.
- Donor eligibility checklist (Register Donor + Find Donors, Urdu +
  English): age, weight, last-donation gap, feeling well, health
  conditions, medicines, recent surgery/tattoo/piercing, pregnancy —
  with a "not sure? ask the hospital" note. A guide only, never medical
  clearance.
- Blood request details: WhatsApp share (`https://wa.me/?text=…`,
  URL-encoded; message carries only blood group, units, hospital, city
  and request reference — never personal details) + a Rescue 1122
  click-to-call button.
- Click-to-call: every 1122/115 mention is a `tel:` link — Emergency
  notice + quick contacts, Disease red-flag triage (1122 + 115),
  footer, blood request details, hospital phone + emergency phone.
- PWA basics: `manifest.webmanifest` (crimson #991B1B, icons generated
  from the droplet logo), minimal service worker caching the app shell +
  `/offline.html` (emergency numbers only — no claim of full offline
  functionality), registered in production builds only. FastAPI serves
  `/manifest.webmanifest`, `/sw.js` and `/offline.html` with explicit
  routes (the SPA fallback would otherwise return index.html).
- Icons: `lucide-react` installed; HealthLab screener category icons are
  Lucide components (Activity, HeartPulse, Wind, Package, Biohazard,
  Smile) in one stroke style. No other icon changes.
- Onboarding: first-visit-only 3-step walkthrough (what LifeLink does,
  how blood requests work, demo data), skippable, dismissal persisted
  in localStorage (`lifelink_onboarded`).
- New bundle: `index-BRYjk7zw.js` (tsc clean, build passes, pytest
  50/50). Live-browser visual check still pending.

## Run it

```bash
# Backend (first run creates the venv, installs deps, seeds demo data)
cd ~/workspace/lifelink/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py        # http://127.0.0.1:8000

# Frontend rebuild (only needed after changing frontend source)
cd ~/workspace/lifelink/frontend
npm install
npm run build
cp -r dist/* ../backend/static/   # FastAPI serves it at /
```

## Tests

```bash
cd ~/workspace/lifelink/backend
.venv/bin/python -m pytest tests/ -q
# 50 passed (journeys, disease ML, organ/community, counts), 102 warnings.
# (~6.5 min; bcrypt seeding per fresh temp DB.)
```

Acceptance journeys verified end-to-end (API level): A blood request O+
critical → donor notified → accept → fulfilled with history
open → matched → fulfilled; B staff inventory update → new units +
fresh `verified_at` + update log; C wheelchair request → accept →
completed handover; D campaign post → comment/share/report → moderator
resolves (action removes the post from public view); E organ interest →
consent in its own table, referral only, withdraw works; F diabetes
screener → band + disclaimer → doctor review requested.

## Demo accounts (password `Demo1234!` for all)

| Email | Role |
|---|---|
| admin@lifelink.demo | admin |
| mod@lifelink.demo | moderator |
| staff@lrh.demo | hospital_staff (Lady Reading Hospital) |
| donor1@lifelink.demo | donor (O+, Peshawar) |
| donor2@lifelink.demo | donor (A-, Peshawar) |
| patient@lifelink.demo | patient |
| org@lifelink.demo | organization (verified charity) |

Seeded demo data: 3 Peshawar hospitals (Lady Reading, Khyber Teaching,
Hayatabad Medical Complex), 8 donors across all 8 blood groups, 3 blood
requests, 5 marketplace items, 6 community posts, 2 volunteer campaigns,
1 organ consent, 1 emergency request. Everything is fictional sample data.

## Honest limits

- SQLite locally; Postgres via `DATABASE_URL`. No migrations (`create_all`).
- WebSocket registry is in-memory (single process) — not multi-instance safe.
- Maps are Leaflet/OSM — fine for demo, no production SLA.
- No real SMS/email — notifications are in-app + WebSocket only.
- Screeners are questionnaire/rule-based, NOT ML models — labelled preliminary.
- No real hospital API integration — manual staff updates; API integration is
  a future design step, not built.
- Demo-grade security: dev JWT secret default, no rate limiting, no HTTPS
  enforcement — production hardening required before any real use.
- `POST /api/community/posts` has no `is_verified_campaign` input — created
  posts are always unverified; only admins can mark campaigns verified via
  the verification workflow.
- Known upstream notes: `bcrypt==4.0.1` pinned (passlib 1.7.4 breaks on
  bcrypt ≥ 4.1); `email-validator` required by Pydantic `EmailStr`.
