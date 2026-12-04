# LifeLink AI — Expansion Phase 3 (Intelligence) — Build + Verification Report

**Date:** 2026-12-04 (build ~03:35–04:30 PKT; verification 04:00–05:00 PKT)
**Live commit before Phase 3:** a11e8511 (Phase 2 complete, bundle index-DPqVc5Dm.js)
**Status:** BUILT + VERIFIED LOCALLY — **NOT pushed, NOT deployed.** Push + deploy are the parent's (celia's) step.
**Bundle:** `index-CG8acjaQ.js` (953 kB, gzip 253 kB) + `index-xDx0RTpR.css` — built from the Phase 3 tree and copied to `backend/static/`.

## What Phase 3 is

Intelligence: (1) AI navigation assistant, (2) personal health timeline, (3) Pashto + Roman Urdu across the app, (4) accessibility pass, (5) admin analytics, (6) web push for reminders. Stretch items done: donor recognition (badges), mental-health resources page, privacy centre. Deferred by design (as briefed): NGO/organisation portal, medical-document vault (the `/uploads` route is unauthenticated, so a vault cannot be secured properly — not built).

## What was built

### Backend — new files
- `backend/app/assistant_kb.py` — rule-based knowledge base, **no LLM**. ~30 navigation/general-info intents in EN/UR/PS/Roman-Urdu, `RED_FLAGS` (urgent symptoms, 4 languages) → escalation-only answer (call 1122/115), `CLINICAL_KEYWORDS` (medicine/dose/treatment/diagnosis) → refusal template that never names a medicine or a dose.
- `backend/app/routers/intelligence.py` — new router, prefix `/api/intel` (11 endpoints, see below).
- `backend/app/push.py` — Web Push via pywebpush. VAPID keys ONLY from env (`LIFELINK_VAPID_PUBLIC_KEY` / `LIFELINK_VAPID_PRIVATE_KEY` / `LIFELINK_VAPID_CONTACT`). `send_push_to_user()` deletes stale (404/410) subscriptions and returns `{sent, failed, reason}` — never a fake success.
- `backend/app/donor_rules.py` — badge thresholds: 1 → `first_donation`, 3 → `regular_donor`, 5 → `lifesaver`, 10 → `champion`. Badges are thank-you markers, never targets.
- `backend/tests/test_phase3.py` — 25 tests (see Verification).
- `backend/requirements.txt` — added `pywebpush==2.5.0` (installed in the backend venv).

### Backend — changed files
- `backend/app/models.py` — new tables `AssistantMessage` (per-user assistant turns), `PushSubscription` (endpoint + keys), `DonationLog` (one row per logged donation); `NotificationPreference.web_push` (default False); `HealthReminder.last_pushed_at` (push de-dup).
- `backend/app/migrations.py` — `v1_phase3`: adds the two columns; backfills `donation_logs` from `BloodDonorProfile.last_donation_date` (one row per donor with a date, only if no log rows exist for that donor — idempotent). New tables come from `create_all()`; the backfill guards on the table existing.
- `backend/app/schemas.py` — `AssistantAsk/Answer/MessageOut`, `TimelineItemOut`, `AnalyticsOut`, `PushSubscriptionIn`, `PushStatusOut`, `DonorBadgesOut`; `web_push` on notification prefs; `donation_count` + `badges` on `PublicDonorOut`.
- `backend/app/main.py` — intelligence router registered.
- `backend/app/routers/blood.py` — `log-donation` now creates a `DonationLog` row (dedupe: same donor + same date = one row); `listDonors` includes `donation_count` + `badges` via one grouped query.
- `backend/app/routers/notifications.py` — prefs include/accept `web_push`.

### API — `GET/POST /api/intel/*`
| Endpoint | Notes |
|---|---|
| `POST /assistant/ask` | Login, 20/hour per user, stores both turns, caps history at 50/user. Answers in the message's detected language when confident, else the UI language. |
| `GET /assistant/history` | Last 30 turns, oldest first. |
| `GET /timeline[?member_id=]` | Screenings, vitals, reminders, appointments, blood requests, donor responses, donations; newest first; limit 1–200. `member_id` filters vitals/reminders only. |
| `GET /admin/analytics` | Admin/mod only. Requests by city, fulfilment median hours (from history rows, negative deltas skipped), monthly series (last 6 months), donors by group, appointments by status, reminders due, push counts. Counts only, no personal data. |
| `GET /push/status` · `POST /push/subscribe` · `POST /push/unsubscribe` · `POST /push/test` | Subscribe returns 503 with a clear message when VAPID is not configured; upsert by user+endpoint; test returns the real delivery result. |
| `POST /push/dispatch-due` | Admin/mod. Due reminders not pushed in the last 24h; respects the `reminders` pref; sends push only if `web_push` is on; always creates an in-app notification. Missing prefs row = defaults (all on, web push off). |
| `GET /privacy/export` | The caller's own records as JSON; never includes password/hash. |
| `GET /privacy/consents` | Own audit rows + organ/emergency consent state. |
| `POST /privacy/delete` | Requires current password. Anonymises name/email/phone/city, `is_suspended=True`, random unusable password, deactivates donor profile, deletes push subs + assistant history. Login afterwards is blocked (401 — the randomised password fails before the suspended check). |
| `GET /donors/me/badges` | Donation count, badges, eligibility, `available_from`. |

### Language detection (assistant) — fixes made during verification
- Pashto whole-word markers (`زه`, `تاسو`, `لرم`, `غواړم`, …) detect Pashto messages whose only distinctive letters would be the ambiguous `ړ`/`چ` (both appear in everyday Urdu, e.g. `چاہیے`, `لڑکا`). A Pashto-only word beats the UI-language prior; a genuinely ambiguous message (`سلام`) still trusts the UI language.
- "doctor"/"hospital" were removed from the Roman-Urdu markers — they are English words, and "where can I find a doctor?" was misdetected as Roman Urdu.
- `_hits()` normalises KB phrases the same way as the message, so phrases with punctuation (`can't breathe`) match again. Short phrases (≤3 chars) still match as whole words only.

### Frontend — new files
- `frontend/src/pages/Assistant.tsx` — chat UI, quick-question chips (6), red-flag banner with tel:1122, history, disclaimer. Login-gated.
- `frontend/src/pages/Timeline.tsx` — Everyone/Just-me filter, print summary, kind chips, login-gated.
- `frontend/src/pages/MentalHealth.tsx` — **public** (no sign-in). Crisis banner (1122/15), verified helplines + what-helps + "checked December 2026" note.
- `frontend/src/pages/Privacy.tsx` — export download (JSON blob), consents, delete with password + `DELETE` typed confirmation, login-gated.
- `frontend/src/a11y.ts` — accessibility settings (font size, low-bandwidth), localStorage + `<html>` data attributes, applied before first paint.

### Frontend — changed files
- `frontend/src/i18n/index.tsx` — 4 languages (`ur` default RTL, `en` LTR, `ps` RTL, `ur-roman` LTR `ur-Latn`); fallback chains ps→ur→en, ur-roman→ur→en; `ALL_LANGS` exported.
- `frontend/src/i18n/*.ts` — **all 15 domains now have En/Ur/Ps/UrRoman with exact key parity** (verified by script): common 90, home 40, blood 110, emergency 51, auth 86, healthlab 34, organ 58, hospitals 77, disease 85, chat 28, marketplace 66, phase1 74, community 137, phase2 345, phase3 122 — **1,403 keys × 4 languages**. Pashto is agent-written (needs a native-speaker check, like the Urdu). Roman Urdu is transliteration of the Urdu strings. Two keys added to common in this phase: `common.skipToContent`, `common.language`.
- `frontend/src/api.ts` — `dateLocale()` now maps ps→`ps-AF`, ur-roman→`en-GB` (Latin script, so Urdu-script month names would be unreadable); `intelApi` (all 11 endpoints, typed); `web_push` on `NotificationPreferences`; `donation_count`/`badges` on `BloodDonor`.
- `frontend/src/App.tsx` — routes `/assistant`, `/timeline` (both `Protected`), `/mental-health` (public), `/privacy` (`Protected`).
- `frontend/src/components/Layout.tsx` — Assistant added to the Health dropdown; Timeline/Mental Health/Privacy added to the Services dropdown (so they also appear in the mobile More sheet); language switch is now a 4-option `<select>` (compact, keyboard/screen-reader accessible); skip link (`<a href="#main">`) + `id="main"` on `<main>`.
- `frontend/src/pages/Services.tsx` — 4 new hub cards (Assistant, Timeline, Mental Health, Privacy).
- `frontend/src/pages/Profile.tsx` — accessibility settings card (font size normal/large/xlarge + low-bandwidth toggle, saved to localStorage, applied app-wide) + "My donations" card (count, badges, eligibility/next date, thank-you note).
- `frontend/src/pages/Admin.tsx` — analytics section replaced the "No time-series data is available" note with real data from `/api/intel/admin/analytics` (requests by city, fulfilment + median, monthly bar list, donors by group, appointments by status, push counts). Admin stays English-first by design.
- `frontend/src/pages/Notifications.tsx` — web push card: enable/disable via Push API + VAPID public key, test button, honest not-configured / not-supported states. The `web_push` preference is saved alongside the other prefs.
- `frontend/public/sw.js` — `push` handler (showNotification with title/body/icon + data.url) + `notificationclick` handler (open/focus URL). Service worker still registered in PROD only.
- `frontend/src/components/MapView.tsx` — low-bandwidth mode renders a plain list of places (label + coordinates) instead of the Leaflet map.
- `frontend/src/pages/FindDonors.tsx` — public donor rows show badge chips + donation count + the "badges are thank-you markers, not targets" note.
- `frontend/src/pages/MyHealth.tsx` — "View timeline" link next to Print.
- `frontend/src/main.tsx` — applies a11y settings before first paint.
- `frontend/src/index.css` — `html[data-fontsize]` 112.5%/125%, `html[data-lowband='1']` disables animations/transitions, `.skip-link` styles. Focus-visible styles already existed.

## Verification

### Backend tests — Phase 3 file: 25 passed, 0 failed
`pytest tests/test_phase3.py` — 25 passed in ~3m50s. First run was 17/25; the 8 failures were diagnosed and fixed (3 real router bugs: Pashto word markers, doctor/hospital Roman markers, `_hits` punctuation normalisation, dispatch-due skipping users with no prefs row; 4 test fixes: screener answers built from the screener's questions, missing `required_at`, VAPID key serialisation to base64url strings, donation date >90 days ago so the donor stays eligible). Coverage: detection unit tests, red-flag/clinical/navigation/fallback matching in 4 languages, ask+history, 20/hour rate limit (20 ok → 21st 429), timeline aggregation/ordering/login-required, analytics (403 non-admin, counts incl. Peshawar total 3 / fulfilled 1, median via fresh fulfilled request, no personal data), push (status unconfigured, subscribe 503 without VAPID, subscribe/test/unsubscribe with a real ephemeral VAPID keypair — fake endpoint fails honestly sent=0/failed=1, dispatch-due admin-only + due-reminder flow + 24h skip), privacy (export has no password/hash, consents, delete wrong-password 400 + correct-password ok + login blocked after), donor badges (0→1→dedupe→3, public rows carry count+badges, no phone/email leak), migration v1_phase3 on an old DB.

### Full backend suite: 114 passed, 0 failed
`pytest tests/` — **114 passed in ~17m43s** (89 pre-Phase 3 + 25 Phase 3). First full run was 113 passed + 1 failed: `test_extra_contact_privacy_and_unconfirmed_inventory` (test_journeys.py) allowlists the exact keys a public donor row may carry, and Phase 3 added `donation_count` + `badges` to `PublicDonorOut` — the test's privacy intent (no phone/email in public rows) was never violated. Fix was test-only: the two new public, non-contact fields were added to the test's `allowed_keys` with a Phase 3 comment (no app code changed). Confirming re-run of the affected file: `pytest tests/test_journeys.py` — **19 passed, 0 failed**.

### Migration on a copy of the real pre-Phase 3 DB: PASS
Copied `backend/lifelink.db` (v1_phase1 + v1_phase2 only, 6 donors with `last_donation_date`) to `/tmp/lifelink_phase3_migtest.db` and ran `init_db()` (the real startup path: `create_all()` then `run_migrations()`):
- v1_phase3 applied; `web_push` and `last_pushed_at` columns added; `assistant_messages` + `push_subscriptions` tables created.
- `donation_logs` backfilled: **6 rows, exactly 1 per donor** (donors 6, 7, 10, 11, 13, 14).
- Second `init_db()` is a no-op (still 6 rows, no duplicate migration rows).
- Note: calling `run_migrations()` alone (without `create_all()`) skips the backfill by design — the migration guards on the table existing, and `init_db()` always creates it first. The live local DB now also carries v1_phase3 (applied by the local server's startup).

### TypeScript: clean
`npx tsc --noEmit` — 0 errors (one error fixed during the run: VAPID key helper return type `Uint8Array<ArrayBuffer>`).

### Frontend build: clean
`npm run build` — built in ~13s, `dist/assets/index-CG8acjaQ.js` (953 kB, gzip 253 kB) + `index-xDx0RTpR.css`. Vite warns the chunk is >500 kB after minification (pre-existing pattern — the app is one bundle; code-splitting was not in scope). Copied to `backend/static/` (old static removed first). **0 demo credentials in the bundle** (`Demo1234` grep: 0 matches).

### i18n parity: PASS
Script-checked all 15 domain files: En == Ur == Ps == UrRoman key sets, no duplicates, placeholders preserved. 1,403 keys × 4 languages.

### Local E2E: 96 passed, 0 failed
`ui-review/phase3-e2e.py` against the locally served backend (fresh `phase3verify-*` users, cleaned up after — 0 left):
- Regressions: health ok, 25 screeners, 26 disease models, 11 organ centres, 10 communities, 6 doctors, 8 medicines with no dosage field, Phase 1 notification prefs.
- Assistant: EN find_doctor (+/doctors link), UR blood_request, PS donate_blood, Roman Urdu detected, red flags in all 4 languages (1122 in answer), clinical refusal (dose — answer never names paracetamol), fallback, history 20 turns, 401 without login.
- Timeline: starts empty → screening + vital + reminder aggregate, newest first, member filter, 401 without login.
- Analytics: patient 403, admin 200, all 7 sections, monthly = 6, no personal data in the JSON dump.
- Push: status unconfigured locally, subscribe 503 without VAPID, dispatch-due patient 403 / admin 200 with counts.
- Privacy: export has no password/hash, has user + vitals; consents shape; delete wrong-password 400, correct-password 200, login afterwards blocked.
- Badges: 0 → 1 + `first_donation`, same-date dedupe, public row carries count+badges, no phone/email leak.
- Bundle: index serves, bundle contains `/assistant`, `/timeline`, `/mental-health`, `/privacy`, `phase3.assistant.title`, `0311-7786264`.
- Two E2E-script bugs found and fixed during the run (not app bugs): `?blood_group=O+` must be URL-encoded (`O%2B` — a bare `+` means space in a query string); login after deletion returns **401**, not 403, because delete randomises the password first. Also documented in the script: re-run only after restarting the server — the assistant's 20/hour per-user limiter is in-memory, and SQLite reuses deleted users' IDs, so a second run without a restart hits 429 (the limiter working, not a bug).

### Local serve smoke: PASS
Server on 127.0.0.1:8000: `/api/health` ok, `/` 200, `/api/intel/*` requires auth (401 without token).

## Honest limits / what could NOT be verified
- **Web push end-to-end delivery to a real device was NOT verified.** Only the plumbing + honest status/test paths are verified in the sandbox (503 without VAPID, subscribe/test/unsubscribe with a real ephemeral keypair against a fake endpoint that fails honestly). Real delivery needs VAPID keys set on Vercel (`LIFELINK_VAPID_PUBLIC_KEY` / `LIFELINK_VAPID_PRIVATE_KEY` / `LIFELINK_VAPID_CONTACT`) + a real browser subscription. The Notifications page says so when push is not configured.
- **No live-browser visual check in this session.** The 4 new pages, the 4-way language selector, the skip link, the accessibility settings, and the admin analytics cards were verified by tsc + build + E2E (API + bundle presence), not by looking at them in a browser. A visual pass (like Phase 2's) is still needed after deploy — desktop + the user's phone for the mobile More sheet.
- **No 360px mobile check** (cloud browser has no device emulation) — user to check on his phone.
- **Service-worker registration / offline behaviour not verified in the sandbox** (PROD-only registration; the push handlers are new code in `sw.js`).
- **Urdu/Pashto strings are agent-written** and need a native-speaker check (same standing caveat as Phases 1–2). Roman Pashto is NOT separately detected — it falls back to English (there is no Roman Pashto answer set; answering in Arabic-script Pashto would assume the user reads Pashto script).
- **Directories are demo data; appointments are requests, not bookings; education articles are not clinician-reviewed;** Vercel /tmp SQLite resets per instance (same standing limits as Phase 2).
- The assistant is rule-based keyword matching, not an LLM: it answers navigation/general-info questions well, but anything outside its ~30 intents gets the fallback (with links). It never diagnoses and never names a medicine or dose — by design.
- The monthly analytics median is `None` until a request is fulfilled with a measurable (non-negative) fulfilment time; seeded data has no measurable fulfilment, so the admin card shows "— (not measured yet)" until a real fulfilment happens.

## Files changed (46, for the push)
Backend: `app/assistant_kb.py` (new), `app/donor_rules.py` (new), `app/push.py` (new), `app/routers/intelligence.py` (new), `app/main.py`, `app/migrations.py`, `app/models.py`, `app/routers/blood.py`, `app/routers/notifications.py`, `app/schemas.py`, `requirements.txt`, `tests/test_phase3.py` (new).
Frontend: `src/a11y.ts` (new), `src/pages/Assistant.tsx` (new), `src/pages/Timeline.tsx` (new), `src/pages/MentalHealth.tsx` (new), `src/pages/Privacy.tsx` (new), `src/App.tsx`, `src/api.ts`, `src/components/Layout.tsx`, `src/components/MapView.tsx`, `src/index.css`, `src/main.tsx`, `src/i18n/index.tsx`, `src/i18n/common.ts`, `src/i18n/home.ts`, `src/i18n/blood.ts`, `src/i18n/emergency.ts`, `src/i18n/auth.ts`, `src/i18n/healthlab.ts`, `src/i18n/organ.ts`, `src/i18n/hospitals.ts`, `src/i18n/disease.ts`, `src/i18n/chat.ts`, `src/i18n/marketplace.ts`, `src/i18n/phase1.ts`, `src/i18n/community.ts`, `src/i18n/phase2.ts`, `src/i18n/phase3.ts`, `src/pages/Admin.tsx`, `src/pages/FindDonors.tsx`, `src/pages/MyHealth.tsx`, `src/pages/Notifications.tsx`, `src/pages/Profile.tsx`, `src/pages/Services.tsx`, `public/sw.js`.
Also: `ui-review/phase3-e2e.py` (new, verification script — include in the push or keep local; Phase 2's e2e script was pushed with the repo).
Excluded from push (unchanged by this phase / never pushed): `backend/.venv`, `node_modules`, `__pycache__`, `lifelink.db`, `frontend/dist`, `backend/static` (build output — the parent rebuilds/copies at deploy time per the existing flow), `.pytest_cache`.

## Mental-health helplines (verified Dec 2026, multiple independent sources)
- **Umang Pakistan: 0311-7786264** (24/7, free — consensus; one older source lists 0317-4288665, do NOT use).
- **Rozan: 0304-111-1741** (Mon–Fri 9–5) + toll-free **0800-22444**.
- **Taskeen: 0316-8275336** (Mon–Sat 11–23 — consensus; one source lists 0311-783-3000, do NOT use).
- **Punjab Safe City: 15 then press 7** (psychologist).
- The page carries a "checked December 2026 — numbers change, confirm by phone" note.
