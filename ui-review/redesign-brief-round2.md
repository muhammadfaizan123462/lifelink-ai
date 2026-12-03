# LifeLink AI — UI Round 2 Polish Brief (user approved 2026-12-03 23:46: "mazeed bhi acha karein")

Round 1 (Phases 1+2) is LIVE and desktop-verified. This round is POLISH only — no new major features, no API/behaviour changes, no rebuild. Source advice: ChatGPT "Review UI UX Roadmap" (https://chatgpt.com/c/6b11aa01-8308-83ec-a104-cb96e21a527d) Phase 3 items + Claude "LifeLink AI UI/UX review" (https://claude.ai/chat/ac560537-ae34-4305-9aac-5c8b71913233) must-fix list, plus the two cosmetic observations from the 2026-12-03 23:36 live visual check.

## Hard rules (same as round 1)
- Inspect the existing project first; preserve all working functionality, routes, APIs and data structures.
- NEVER invent hospital verification, credentials, model validation, or real-world impact statistics. Demo figures stay labelled as demo data.
- No organ buying/selling/pricing/matching, no donor phone/email exposure, no diagnosis claims. All medical disclaimers stay.
- Code written fresh in this repo. Advice text guides design; never paste outside code.
- All new public strings in BOTH English and Urdu (extend the i18n files from round 1; Urdu is the default language). No hardcoded English-only strings on public pages.

## Do these items
1. **Skeleton flash on first paint** (visual check, 23:36): home stat numbers, Disease content and Emergency/profile lists briefly show grey skeletons before data loads. Reduce the jank: reserve the final layout space (min-heights matching the loaded content) so nothing shifts when data arrives, and make the skeleton match the loaded card dimensions exactly. Do NOT remove loading states; do NOT fake instant data.
2. **Empty area above the footer on Emergency and Find Donors** (visual check, 23:36): fill it with useful content — Emergency: quick-contact cards (Rescue 1122, Edhi 115, nearby hospitals) + a short "what to do while you wait" note; Find Donors: donor eligibility checklist (see item 3) or donation tips. No dead white space on any main page — sweep Home, Blood, Hospitals, Community, Health Lab, Disease, Organ, Marketplace, Campaigns, Chat and Admin and fill any large empty area with relevant content or a proper empty state.
3. **Donor eligibility checklist in simple Urdu** (Claude must-fix, not yet done): on Become a Donor and Find Donors — age, weight, last donation gap, health conditions, medicines — in plain Urdu + English, with a clear "not sure? ask the hospital" note. Never present it as medical clearance.
4. **WhatsApp share for blood requests** (Claude): on Blood request details — a share button that opens WhatsApp with a prefilled Urdu message (blood group, units, hospital, city, request reference — never a phone number or personal details). Verify the share link format works (wa.me with url-encoded text).
5. **Click-to-call where missing** (Claude): every place that mentions Rescue 1122 or Edhi 115 must be a working tel: link (tel:1122, tel:115). Check hero Emergency action, blood request details, hospital details, Emergency page, footer.
6. **PWA basics** (Claude + ChatGPT Phase 3): add a web app manifest (name, icons from the existing SVG logo, theme colour crimson #991B1B) and a minimal service worker that caches the app shell + an offline page listing the emergency numbers (1122, Edhi 115) so they are reachable with no connection. Do NOT claim full offline functionality beyond that. Verify the manifest serves and the service worker registers locally.
7. **Icon family consistency** (round-1 deviation): round 1 used hand-drawn inline SVGs because lucide-react was not installed. Install lucide-react and swap the hand-drawn category icons for Lucide components in one consistent stroke style. No other icon changes.
8. **Onboarding walkthrough** (ChatGPT Phase 3, small): first-visit only (persisted dismissal), 3 short steps in Urdu + English — what LifeLink does, how blood requests work, that data is demo/sample. Skippable, never blocks the app.

## Explicitly NOT in this round
Voice symptom search, audio instructions, push notifications, personalized dashboard, campaign progress beyond real records. Do not add them.

## Verify before reporting done
- pytest in backend/ passes (state count); tsc --noEmit clean; npm run build passes; frontend rebuilt into backend/static/.
- Serve locally: / 200 + every main page loads; Urdu toggle still flips the whole public UI to RTL; Emergency 3-step flow still works; Disease chips + red-flag triage still render; login page still shows NO demo credentials; /blood/donors still redirects to /blood/find.
- Check the new items: eligibility checklist renders (UR + EN); WhatsApp share link is a valid wa.me URL with encoded text; tel: links present wherever 1122/115 appear; manifest serves (200, valid JSON); service worker registers locally and the offline page shows the emergency numbers; onboarding shows on first visit and dismisses persistently.
- A fresh live-browser visual check of Home, Emergency and Find Donors at desktop width (use a browser task for this).
- Grep: no hardcoded English-only strings left on public pages, no invented claims, no demo credentials in frontend/src.

## Report back
What changed per page, files changed, verification evidence (tests + smoke + visual check), and honest limits. Do NOT push to GitHub, do NOT deploy to Vercel — the parent does that after verifying.
