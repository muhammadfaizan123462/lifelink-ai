# LifeLink AI — Expansion advice from Claude (2026-12-03 23:50)

Chat: https://claude.ai/chat/bd1a9052-dfe4-4922-bad2-5766d4652746 ("Feature roadmap for LifeLink AI", Sonnet 5.5)
User's vision: "poori duniya apne andar" — a complete platform, everything for health/blood/hospitals/organ/emergency in one Urdu-first app.
Caveats: Claude could NOT see the live app (client-side render); its answer rests on the written description only. In that browser session the app loaded in English (persisted language setting), not Urdu-by-default — not treated as a contradiction.

## Guiding principle
Biggest risk is breadth without trust. All donors/hospitals are demo data, so every new feature should (a) work with user-entered data, (b) work with public static information, or (c) be clearly labelled demo. Build depth in the loop request → match → notify → fulfil → close before building new areas.

## PRIORITY 1 — Build first (closes the core loop)
Blood:
1. Request lifecycle + status: Open → Donor found → Fulfilled / Expired; requester can mark it closed (Home open-requests stat goes stale without this).
2. Donor availability toggle + "last donated" date: donor sets "available now", logs a donation; app hides donor until the safe interval passes. Pairs with the eligibility checklist (round 2, in progress).
3. Donor response flow: donor taps "I can donate" on a request; requester gets an in-app notification with a contact option.
4. Request expiry + auto-reminders: old requests drop off or ask "still needed?".
5. Report/flag a request or donor (spam/fake requests once real users arrive).
Emergency:
6. User's own emergency contacts: save 2–3 personal contacts; Emergency form can send to them via WhatsApp/SMS link (user-entered data only).
7. Saved emergency profile (optional, user-controlled): name, blood group, allergies, medications on one screen; clear consent notice.
Foundations:
8. Phone-number sign-in (OTP) or at least rate-limited accounts + abuse protection on forms (blood/emergency forms will be spammed without this).
9. Audit log + moderation queue in Admin (review flagged items).

## PRIORITY 2 — Build second (depth in existing areas)
- Hospitals: admin/CSV directory expansion (no code changes to add hospitals; keep demo/verified labels); departments, emergency-ward availability, visiting hours as admin-edited fields with visible "last updated" on every field, never presented as live; directions link (Google Maps/OSM); hospital-linked blood requests (requester picks a hospital; donor filter by hospital works end to end).
- Health: personal health records (user-entered) — saved screener history, vitals log (BP, sugar, weight) with charts, medication/appointment reminders; export/print a screener result to show a doctor (with "not a diagnosis"); health education library (Urdu-first prevention/first aid/donor myths; content reviewed by a qualified person before launch).
- Organ: donor pledge / intent registry (informational only, not legal registration); FAQ + myths aligned to the legal info.
- Community: moderation tools (report, hide, admin remove, per-community rules); verified-volunteer/organisation badge, admin-granted manually (no implied official verification).

## PRIORITY 3 — Build third (growth and polish)
- Marketplace safeguards: listing expiry, "mark as given/sold", report listing, free/donation-based only, excludes medicines and prescription items.
- Campaign tools: join a campaign, RSVP to a blood drive, organiser dashboard; blood drive calendar (admin/organiser-entered) with reminders.
- Donor recognition: donation count + non-competitive badges; nothing that pressures unsafe frequent donation.
- Multi-language: Pashto + Roman Urdu (Peshawar audience), same RTL discipline.
- Accessibility: font size toggle, screen-reader labels, low-bandwidth mode.
- Admin analytics: requests per city, time-to-fulfilment, drop-off points (privacy-respecting counts).
- Notifications: web push first (PWA coming), WhatsApp share links; no real SMS/WhatsApp Business sending until volume/budget justify it.

## Missing areas worth adding
- Pharmacy + lab finder (admin-curated directory, no stock claims).
- Ambulance directory (static numbers + areas; extends click-to-call; 1122/115 already shown).
- First aid guides (short, reviewed, Urdu-first: CPR, bleeding, burns, choking; "call 1122 first" banner; offline-friendly via PWA).
- Mental health resources (static helpline + info page, no chatbot counselling).
- Maternal + child health (vaccination schedule reference, pregnancy-care checklists; reference content, not advice).
- Medical-document vault (user uploads reports, private storage — only if it can be secured properly).
- Privacy + consent centre (data download/delete, consent history; needed once the app holds health data).

## WHAT NOT TO BUILD
- Medical-advice risks: anything outputting a diagnosis, treatment plan or dosage; medicine recommendation / drug-interaction "advice"; AI chat answering clinical questions freely (restrict LLM use to navigation/general info, red-flag escalation to 1122); dose calculators, especially for children; interpreting uploaded lab reports/scans; raising ML models' apparent authority (accuracies are model metrics, not clinical validation — keep disclaimers prominent, don't market as screening tools); telemedicine/doctor consultations (needs licensed doctors + legal arrangements).
- Needs real APIs/authority that don't exist: live hospital bed/ICU/ventilator/blood-bank stock (no public API; false availability can cost lives — admin-entered data with timestamps only); real-time ambulance dispatch/tracking (link to 1122/115 only); official organ registry/matching (government/transplant-authority systems; stay informational, referral-only, no prices, no brokerage); verification against NADRA/PMDC/hospital HR; e-prescriptions, insurance claims, Sehat Card integration, lab-result feeds; online payments for medical services.
- Safety/trust risks: selling/brokering blood or organs in any form (NO-prices rule strict); public display of donor phone numbers (contact through app or consent-gated reveal); real patient data in demo/testing (keep demo data fictional); gamification rewarding frequent donation beyond safe intervals.

## Suggested build order (summary)
Request lifecycle, donor response, availability, reporting (Blood) → emergency contacts + profile (Emergency) → auth/OTP, abuse protection, moderation queue (Foundations) → hospital admin tools, hospital-linked requests, directions (Hospitals) → personal health log + saved screener history (Health) → first aid guides, ambulance/pharmacy/lab directories (new areas) → organ pledge, FAQ (Organ) → community moderation, marketplace safeguards, campaign RSVP (Community) → Pashto/Roman Urdu, accessibility, admin analytics (Polish). Claude offered to turn the top five into user stories with DB tables + API endpoints for FastAPI.

## Status
Awaiting ChatGPT's advice (separate browser task, started 2026-12-03 23:48). Present BOTH to the user together for a pick before building anything from this list.
