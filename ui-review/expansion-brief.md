# LifeLink AI — Expansion Brief: build EVERYTHING (user picked "Sab kuch bana dein", 2026-12-03 23:54)

User's vision: "poori duniya apne andar" — one platform, everything for health/blood/hospitals/organ/emergency, Urdu-first for Pakistan.

Sources (full text lives here — read them, do not guess):
- ChatGPT advice: `~/workspace/lifelink/ui-review/expansion-advice-chatgpt.md` (chat https://chatgpt.com/c/6b11b9eb-2c3c-83ee-8b36-229131b119b7) — includes the Phase 1 master build prompt VERBATIM; use it as the Phase 1 spec.
- Claude advice: `~/workspace/lifelink/ui-review/expansion-advice-claude.md` (chat https://claude.ai/chat/bd1a9052-dfe4-4922-bad2-5766d4652746).
- Round 1 + round 2 UI briefs: `~/workspace/lifelink/ui-review/redesign-brief.md`, `redesign-brief-round2.md`.

## Build order (strict — one phase at a time, verify + deploy each before the next)
- **Phase 1 — Trust & reliability (build FIRST):** ChatGPT's Phase 1 master prompt (verbatim in the ChatGPT advice file) PLUS Claude's Priority 1 additions: donor availability toggle + "last donated" date (app hides donor until the safe interval passes); request expiry + auto-reminders ("still needed?"); report/flag a request or donor; user's own emergency contacts (2–3, WhatsApp/SMS link from the Emergency form); saved emergency profile (name, blood group, allergies, medications — optional, user-controlled, consent notice); phone-OTP sign-in OR at least rate-limited accounts + abuse protection on forms; audit log + moderation queue in Admin. Deliverables per the master prompt (schema + migrations, endpoints + auth, React UI, admin workflows, tests for permissions + critical flows, API docs, setup instructions).
- **Phase 2 — Healthcare ecosystem (build SECOND, only after Phase 1 is live):** doctor + appointment directory; hospital service finder ("which hospital in Peshawar provides dialysis?"); pharmacy + medicine directory (admin-curated, no stock claims); diagnostic lab directory (profiles, test directory, no auto-diagnosis); ambulance + transport directory (verified providers, city search, call options — never show a vehicle as available); first aid guides (short, reviewed, Urdu-first: CPR, bleeding, burns, choking; "call 1122 first" banner; offline-friendly); personal health dashboard (saved screener history, vitals log BP/sugar/weight with charts, medication/appointment reminders, export/print with "not a diagnosis"); family health profiles (with consent); health education library (Urdu-first, reviewed); organ pledge / intent registry (informational only) + FAQ + myths; community moderation tools + verified-volunteer badge (admin-granted); marketplace safeguards (expiry, "mark as given/sold", report, free/donation-based only, no medicines); campaign tools (join, RSVP to blood drives, organiser dashboard, blood drive calendar); maternal + child health (vaccination reminders, paediatrician directory, maternity facilities — reference content only); elderly + disability assistance (accessible filters, wheelchair help, caregiver directory, transport requests); community help requests (moderated, never exposing vulnerable people's private info).
- **Phase 3 — Intelligence + scale (build THIRD, only after Phase 2 is live):** AI health navigation assistant (navigation + general info only; red-flag escalation to 1122; never clinical answers); personal health timeline (screenings, user-entered readings, uploaded lab reports, appointments, reminders); advanced health analytics + admin analytics (requests per city, time-to-fulfilment — privacy-respecting counts); nationwide organisation/NGO portal; Pashto + Roman Urdu (same RTL discipline); accessibility pass (font size toggle, screen-reader labels, low-bandwidth mode); donor recognition (donation count + non-competitive badges; nothing pressuring unsafe frequent donation); mental health resources (static helpline + info page, no chatbot counselling); medical-document vault (ONLY if it can be secured properly); privacy + consent centre (data download/delete, consent history).

## Hard rules (all phases)
- Extend the existing app. Do NOT rebuild it, replace its design, or break existing functionality. Read CONTRACT.md, README.md and the code before editing.
- NEVER invent hospital, government, ambulance or blood-bank API integrations. Never claim real-time inventory/availability (beds, ICU, blood stock) without verified data — admin-entered data only, with timestamps. Never present demo data as verified.
- No diagnosis, treatment plan, dosage, or medicine recommendation anywhere. No AI doctor. No dose calculators. No interpreting uploaded lab reports/scans. ML accuracies are model metrics, not clinical validation — keep disclaimers prominent.
- No organ buying/selling/pricing/matching/brokerage. Organ stays informational + referral-only. No public donor phone numbers (contact through the app or consent-gated reveal). No public medical records. No fake verified badges or fake reviews. No unmoderated medical-advice groups. No online payments for medical services. No telemedicine/doctor consultations.
- All new public strings in BOTH English and Urdu via the existing i18n files (Urdu is the default language, full RTL). No hardcoded English-only strings on public pages.
- Code written fresh in this repo. Advice text guides design; never paste outside code.
- Database: introduce proper migrations (the app currently uses create_all). Keep SQLite working for dev; Postgres-ready.

## Verify before reporting done (each phase)
- pytest in backend/ passes (state count); tsc --noEmit clean; npm run build passes; frontend rebuilt into backend/static/.
- Serve locally: / 200 + every main page loads; Urdu toggle still flips the whole public UI to RTL; Emergency 3-step flow still works; Disease chips + red-flag triage still render; login page still shows NO demo credentials; /blood/donors still redirects to /blood/find.
- Exercise the phase's new flows end to end locally (e.g. Phase 1: create a request → match → donor responds → fulfil/close; notification appears; admin moderation queue shows a flagged item; verification statuses display).
- A fresh live-browser visual check of the phase's main new pages at desktop width (use a browser task).
- Grep: no hardcoded English-only strings left on public pages, no invented claims, no demo credentials in frontend/src.

## Report back (each phase)
What changed per area, files changed, verification evidence (tests + smoke + visual check), and honest limits. Do NOT push to GitHub, do NOT deploy to Vercel — the parent does that after verifying.

## Sequencing note
Round 2 UI polish is finishing separately. Do NOT start this expansion until the parent confirms round 2 is merged and live — the two builds touch the same files.
