# LifeLink AI — Expansion Phase 1 Report (trust + blood loop)

**Date:** 2026-12-04 · **Status:** Built + verified locally · **NOT pushed, NOT deployed** (parent's step)
**Base:** GitHub commit `ad0b4252` (round-2 complete) · **Live site untouched:** https://lifelink-ai-six.vercel.app

## What was built

### Blood request lifecycle (was: `open` / `matched`)
`pending → matching → contacted → fulfilled`, plus `cancelled` / `expired`.
- Create → `pending`; matching donors found + notified → `matching`; a donor accepts → `contacted`; requester closes → `fulfilled`/`cancelled`. Past `expires_at` → `expired` (lazy sweep on every blood read/write — no background worker on serverless).
- `expires_at` = the request's required-by time; "Still needed — extend 7 days" (`POST /requests/{id}/confirm-still-needed`) moves it out 7 days and resets the reminder cycle. A request older than 48h with no reminder gets one "still needed?" notification (`reminder_sent_at` set once per cycle).
- Duplicate refusal: same requester + group + (patient ref / hospital / city) with an ACTIVE request in the last 24h → **409**. (Terminal requests do NOT block a re-create — a fulfilled request's ref is reusable.)
- Requester-only close (owner, staff, admin); closing as fulfilled thanks accepted donors by notification.
- Full history timeline preserved (`pending → matching → contacted → fulfilled`).
- New: `GET /requests/{id}/responses` — requester/staff/admin see all responses with donor names; a donor sees only their own (with their own id); strangers get 403. Contact phone / patient ref stay hidden from everyone except requester, staff/admin, or an accepted donor (unchanged rule).
- Donor "I donated — mark completed" (`respond` status `completed`, only after accepting) records the donation and starts the 90-day interval.

### Donor matching + availability (90-day safe interval)
- Matching (request notifications, `/match/blood`, public search) now filters through `app.donor_rules.is_eligible`: paused, no-consent, or inside the 90-day interval after a donation → hidden entirely. A donor who accepts while in the waiting period gets **400** with the eligible-from date.
- `POST /blood/donors/availability` (toggle + optional last-donation date) and `POST /blood/donors/log-donation` (defaults to today; future dates → 400). Public search now also returns `available_from` (non-contact info; the privacy test's allowed-keys list was extended for it).
- Admin stats `open_blood_requests` now counts `pending/matching/contacted` (it counted the dead status `open`, which would have been 0 forever).

### Trust reports + verification (new router `app/routers/trust.py`)
- `POST /trust/reports` (rate-limited 10/h): flag a blood request, donor, emergency request, or user (target must exist; cannot report yourself). Admins are notified. `GET /trust/reports/mine`.
- `POST /trust/verification-requests` (rate-limited 5/h): kind `donor` (needs a donor profile), `hospital` (must be staff of that hospital), `organization` (role-gated). One pending request per subject (→ 409 on repeat). Admins are notified.
- Admin: `GET /admin/trust-reports`, `POST /admin/trust-reports/{id}/resolve` (dismiss / review / **action**). "Action" has a REAL effect: blood request → cancelled (+ history + requester notice), donor → profile deactivated (hidden from search), user → suspended, emergency request → cancelled. Reporter is notified of the outcome. Every resolution writes a ModerationAction + audit row.
- Admin: `GET /admin/verification-requests`, `POST /admin/verification-requests/{id}/decision` (**admin-only**; moderators get 403). Approving applies the underlying verification through the existing `_verify_decision` path (donor/org/hospital becomes verified) and notifies the user.
- Audit log (`GET /admin/audit-log`) records every Phase 1 action (`request_created`, `donor_response_*`, `trust_report_created`, `verification_requested`, `emergency_*`, …).

### Notification centre + preferences
- `GET /notifications/preferences` (defaults all on) / `PUT /notifications/preferences` (per-category toggles). `donor_invitations: false` suppresses invitation notifications while the matching record still exists. Trust/account notices (`trust_report`, `verification_request`, `report_update`) are always delivered and are NOT preference-gated.
- Frontend: preferences card on the Notifications page + "Mark all as read".

### Emergency contacts + profile (in `routers/hospitals.py`)
- `GET/POST/PUT/DELETE /emergency-contacts` — max **3** (4th → 409), owner-only. `GET/PUT /emergency-profile` — **consent required**: saving without `consent_given: true` → 400; first consent stamps `consent_at`. Fields: full name, blood group, allergies, medications, preferred hospital, notes.

### Abuse protection
- In-memory per-user rate limits (`app/rate_limit.py`, pre-existing helper): request creation 5/hour, responses 20/hour, closes 20/hour, trust reports 10/hour, verification requests 5/hour, emergency-contact adds 10/hour. 6th create in an hour → **429** (verified in tests + live E2E).
- Real-CNIC refusal and demo-data disclosure untouched. **No phone-OTP sign-in added** (out of scope, per brief). No diagnosis/prescription/dose advice anywhere; no public donor phones/emails; no organ prices/matching; no live bed/ICU/blood-stock claims; no ambulance dispatch.

### Migrations (pre-existing DBs do not crash)
- `app/migrations.py` `v1_phase1` (already present from the design step, now exercised): adds `expires_at` + `reminder_sent_at` to `blood_donation_requests`, renames legacy statuses (`open → pending`, `matched → contacted`), backfills `expires_at` from `required_at` (or created_at + 7d). Versioned in `schema_migrations`, idempotent, runs from `init_db()` after `create_all()`. New tables (`verification_requests`, `trust_reports`, `notification_preferences`, `emergency_contacts`, `emergency_profiles`) come from `create_all()`.
- **Verified on the real local DB** (`backend/lifelink.db`, pre-Phase 1): 2 `open` → `pending`, `v1_phase1` recorded, `expires_at` backfilled, 5 new tables created. Those 2 seeded requests then correctly flipped to `expired` on first read — their required-by dates (1 Dec) had already passed. That is the designed sweep behaviour, not a bug.
- Seed updated to the new lifecycle: req1 `contacted` (donor accepted), req2 `matching` (donor notified), req3 `fulfilled`, histories rewritten (`pending → matching → contacted → fulfilled`), `expires_at` set.

### Frontend (Urdu-first RTL kept; every new string in EN + UR)
- New i18n file `src/i18n/phase1.ts` (wired into `src/i18n/index.tsx`).
- `BloodHome`: "Open" filter now fetches `status=active` (pending/matching/contacted) instead of the dead `open`.
- `BloodRequestDetails`: lifecycle timeline (unchanged component, new statuses), responses list from the new endpoint (was: never populated — `req.responses` was always empty), Accept/Decline, "I donated — mark completed", Mark fulfilled / Cancel / "Still needed — extend 7 days" (owner/staff), expiry display, "Message donor" button for accepted donors (opens in-app chat), Report form (reason select + details).
- `FindDonors`: own-donor availability card (toggle, last-donation date, "available from" waiting message, Log a donation, Request verification with pending/verified state).
- `Notifications`: preferences card + Mark all as read.
- `Profile`: emergency contacts (add ≤3 / delete) + emergency profile (consent checkbox) sections.
- `Admin`: "Trust reports — open" card (Dismiss / Review / Action) + "Verification requests — pending" card (Approve / Reject).
- `Badge`: `matching`/`contacted` → amber, `expired` → red.
- `src/api.ts`: `bloodApi` (myProfile, setAvailability, logDonation, listResponses, confirmStillNeeded), `trustApi`, notification preferences, emergency contacts/profile, admin trust + verification-request methods; `BloodRequest` gains `expires_at`/`reminder_sent_at`/`contact_phone`/`requester_id`; `BloodDonor` gains `available_from`.

## Files changed
**Backend** — `app/schemas.py`, `app/routers/blood.py` (rewritten lifecycle), `app/routers/matching.py`, `app/routers/trust.py` (new), `app/routers/notifications.py`, `app/routers/hospitals.py`, `app/routers/admin.py`, `app/notify.py` (pref map), `app/main.py` (trust router), `app/seed.py`, `tests/test_journeys.py` (Journey A + privacy test updated to the new contract), `tests/test_phase1.py` (new, 19 tests).
**Frontend** — `src/api.ts`, `src/i18n/phase1.ts` (new), `src/i18n/index.tsx`, `src/pages/BloodHome.tsx`, `src/pages/BloodRequestDetails.tsx`, `src/pages/FindDonors.tsx`, `src/pages/Notifications.tsx`, `src/pages/Profile.tsx`, `src/pages/Admin.tsx`, `src/components/Badge.tsx`; built bundle copied to `backend/static` (new bundle `index-CMxaVJ_u.js`).
**Verification artefacts** — `ui-review/phase1-e2e.py` (live E2E script, 103 checks), `ui-review/phase1-e2e.log` (full output).

## Verification evidence
- **pytest (full suite): 69 passed, 0 failed** — `cd backend && python -m pytest tests/ -q` (7m 48s; ML disease tests dominate). Was 50 tests; now 50 + 19 new. Two pre-existing tests were updated to the new contract, not weakened: Journey A asserts `matching → contacted → fulfilled` with history `[pending, matching, contacted, fulfilled]`; the privacy test allows the new public `available_from` field while still asserting no phone/email/`0300`/`@` in the public donor listing.
- **TypeScript: clean** — `npx tsc --noEmit` (one error found + fixed during the build: `useEffect(load, [])` with an async loader in Profile.tsx).
- **Build: passes** — `npm run build` → `dist/assets/index-CMxaVJ_u.js` (642.70 kB) + `index-LzdndTko.css`; copied with `rm -rf backend/static && cp -r frontend/dist backend/static`; served `index.html` references the new bundle.
- **Live E2E against local uvicorn (103 checks, 0 failed)** — `python3 ui-review/phase1-e2e.py http://127.0.0.1:8000` (full log: `ui-review/phase1-e2e.log`). Fresh users `phase1verify-*` on the local dev DB, then deleted (0 leftovers). Covered: health + 25 screeners + 26 disease models + 11 organ centres + 10 communities; full lifecycle create→matching→accept→contacted→completed→fulfilled with notifications at each step and exact history; duplicate 409; past-required-by → expired on read; 48h reminder + confirm-still-needed (+7d, reminder cleared); availability toggle hides/re-lists a donor; trust report → admin queue → action → request cancelled; verification request → admin queue → approve → donor publicly `verified: true`; preferences defaults + update; notification read / read-all; 3 emergency contacts + 4th 409; emergency profile without consent 400 / with consent 200 + `consent_at`; audit log contains `request_created` + `trust_report_created`; served bundle contains no `Demo1234` / `admin@lifelink.demo`.
- **Regression spot-checks (in the same E2E run):** `/api/health` ok; login works (admin login used by the script); demo credentials absent from the login page and the built bundle (`grep -c` = 0 for `Demo1234` and `admin@lifelink.demo` in `index-CMxaVJ_u.js`).
- **Migration on a pre-existing DB:** verified live on `backend/lifelink.db` (see above).

## What I could NOT verify / deliberately left out
- **Live-browser visual check — NOT done.** As a subagent I have no live browser. The new UI (request details lifecycle buttons, Find Donors availability card, Notifications preferences, Profile emergency sections, Admin trust queues) is type-checked and built, but nobody has looked at it in a browser yet. Per the user's standing QA rule (check 2–3 times after every build), the parent should do the visual pass before pushing.
- **Mobile 360px layout** of the new sections — same reason as above (also still open from round 2).
- **WebSocket live push** of the new notification types — the REST flows + stored notifications are verified; the WS broadcast path is unchanged code (same `broadcast()` calls as before), but no WS client was connected during verification.
- **Rate limiting across server restarts** — the limiter is in-memory per process (pre-existing design): a restart clears the buckets. Noted, not changed.
- **Postgres path** — migrations are written with plain SQLAlchemy Core + inspector checks for SQLite/Postgres, but only SQLite was exercised (no Postgres instance available). Vercel runs SQLite in `/tmp`, same as local, so the deploy path is the tested one.
- **Urdu strings are agent-written** (new `phase1.ts` keys) and still need a native-speaker check, like all other Urdu strings.
- **Not built (Phase 2/3 scope):** pharmacy/lab/ambulance directories, doctors + appointments, first aid, health dashboard, AI navigation assistant, health timeline. Phase 1 only, per brief.
- **Not pushed, not deployed** — per instructions; parent verifies, then pushes + deploys.

## Notes for the push
- `backend/static` now contains the new bundle (`index-CMxaVJ_u.js`); push it with the backend (the static dir is part of the deploy, as in round 2).
- The local `backend/lifelink.db` has migration `v1_phase1` applied and its 2 seeded requests now `expired` — that file is not pushed (Vercel uses a fresh `/tmp` DB per instance), but the same migration will run there on first boot.
- Test venv used for verification: `~/workspace/.venv-lifelink` (created from `backend/requirements.txt`; not part of the app, not to be pushed).
