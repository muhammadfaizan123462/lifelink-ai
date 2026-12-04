"""Phase 3 local E2E verification (run against a locally served backend).

Usage: python3 phase3_e2e.py [base_url]
Creates fresh users (phase3verify-*) on the LOCAL dev DB, drives every
Phase 3 flow plus regressions, asserts each step, then deletes what it
made. Prints PASS/FAIL per check. Exit 0 only if all checks pass.

Prerequisite: the backend must be running locally (cd backend && .venv/bin/python run.py)
with the freshly built frontend copied into backend/static.
NOTE: the assistant endpoint is rate-limited to 20 asks/hour per user, and
the limiter is in-memory. This script makes 10 asks as one fresh user, so
re-run it only after RESTARTING the server (or wait an hour) — otherwise
the assistant checks fail with 429, which is the limiter working, not a bug.
"""
import json
import os
import sqlite3
import sys
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PASS = []
FAIL = []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  ({extra})" if extra else ""))


def call(method, path, token=None, body=None, expect=None):
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    try:
        with urllib.request.urlopen(req) as r:
            data = json.loads(r.read() or b"null")
            code = r.status
    except urllib.error.HTTPError as e:
        data = json.loads(e.read() or b"null")
        code = e.code
    if expect is not None:
        check(f"{method} {path} -> {expect}", code == expect, f"got {code}: {str(data)[:160]}")
    return code, data


def future(days=1):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def main():
    # --- regressions ------------------------------------------------------
    code, health = call("GET", "/api/health", expect=200)
    check("health ok", health.get("ok") is True)
    _, screeners = call("GET", "/api/health-lab/screeners", expect=200)
    check("25 screeners", len(screeners) == 25, f"got {len(screeners)}")
    _, models = call("GET", "/api/disease-predict/models", expect=200)
    check("26 disease models", len(models) == 26, f"got {len(models)}")
    _, organ = call("GET", "/api/organ/info", expect=200)
    check("11 organ centres", len(organ.get("centres", [])) == 11, f"got {len(organ.get('centres', []))}")
    _, comms = call("GET", "/api/community/communities", expect=200)
    check("10 communities", len(comms) == 10, f"got {len(comms)}")
    _, docs = call("GET", "/api/eco/doctors", expect=200)
    check("6 doctors (phase2)", len(docs) == 6, f"got {len(docs)}")
    _, meds = call("GET", "/api/eco/medicines", expect=200)
    check("8 medicines, no dosage field (phase2)", len(meds) == 8 and all("dose" not in m and "dosage" not in m for m in meds), f"got {len(meds)}")
    # Phase 1 regression: notification preferences still work
    _, adm = call("POST", "/api/auth/login", body={
        "email": "admin@lifelink.demo", "password": "Demo1234!"}, expect=200)
    adm_tok = adm["access_token"]
    _, prefs = call("GET", "/api/notifications/preferences", token=adm_tok, expect=200)
    check("phase1 notif prefs ok", isinstance(prefs, dict))

    # --- users ------------------------------------------------------------
    _, pat = call("POST", "/api/auth/register", body={
        "name": "P3 Verify Patient", "email": "phase3verify-patient@lifelink.demo",
        "password": "Test1234!", "role": "patient", "city": "Peshawar"}, expect=201)
    pat_tok, pat_id = pat["access_token"], pat["user"]["id"]
    _, don = call("POST", "/api/auth/register", body={
        "name": "P3 Verify Donor", "email": "phase3verify-donor@lifelink.demo",
        "password": "Test1234!", "role": "donor", "city": "Peshawar"}, expect=201)
    don_tok, don_id = don["access_token"], don["user"]["id"]
    _, dele = call("POST", "/api/auth/register", body={
        "name": "P3 Delete Test", "email": "phase3verify-delete@lifelink.demo",
        "password": "Test1234!", "role": "patient", "city": "Peshawar"}, expect=201)
    dele_tok, dele_id = dele["access_token"], dele["user"]["id"]

    # --- assistant --------------------------------------------------------
    call("GET", "/api/intel/assistant/history", expect=401)
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "where can I find a doctor?", "lang": "en"}, expect=200)
    check("assistant EN find_doctor", ans.get("intent") == "find_doctor" and ans.get("lang") == "en", str(ans)[:120])
    check("assistant links to /doctors", any(l.get("to") == "/doctors" for l in ans.get("links", [])))
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "مجھے خون چاہیے", "lang": "ur"}, expect=200)
    check("assistant UR blood_request", ans.get("intent") == "blood_request" and ans.get("lang") == "ur", str(ans)[:120])
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "زه غواړم وینه ورکړم", "lang": "ur"}, expect=200)
    check("assistant PS donate_blood", ans.get("intent") == "donate_blood" and ans.get("lang") == "ps", str(ans)[:120])
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "khoon chahiye mujhe", "lang": "en"}, expect=200)
    check("assistant Roman Urdu detected", ans.get("lang") == "roman", str(ans)[:120])
    for msg in ["I have chest pain", "سینے میں درد ہے", "د زړه درد لرم", "seenay mein dard hai"]:
        _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={"message": msg, "lang": "en"}, expect=200)
        check(f"red flag: {msg[:20]}", ans.get("red_flag") is True and "1122" in ans.get("answer", ""), str(ans)[:120])
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "what dose of paracetamol?", "lang": "en"}, expect=200)
    check("clinical refusal (dose)", ans.get("intent") == "clinical_refusal" and "paracetamol" not in ans.get("answer", "").lower(), str(ans)[:120])
    _, ans = call("POST", "/api/intel/assistant/ask", token=pat_tok, body={
        "message": "blorp zibble wobble", "lang": "en"}, expect=200)
    check("fallback for nonsense", ans.get("intent") == "fallback", str(ans)[:120])
    _, hist = call("GET", "/api/intel/assistant/history", token=pat_tok, expect=200)
    check("assistant history has turns", len(hist) >= 8, f"got {len(hist)}")

    # --- timeline ---------------------------------------------------------
    _, tl = call("GET", "/api/intel/timeline", token=pat_tok, expect=200)
    check("timeline starts empty", tl == [], f"got {len(tl)}")
    _, q = call("GET", "/api/health-lab/screeners/diabetes_risk", expect=200)
    _, scr = call("POST", "/api/health-lab/screen/diabetes_risk", token=pat_tok, body={
        "answers": {x["id"]: "yes" for x in q["questions"]}}, expect=201)
    _, v1 = call("POST", "/api/eco/vitals", token=pat_tok, body={
        "kind": "bp", "systolic": 120, "diastolic": 80}, expect=201)
    _, rem = call("POST", "/api/eco/reminders", token=pat_tok, body={
        "kind": "medication", "title": "P3 tablet", "remind_at": future(1), "repeat": "daily"}, expect=201)
    _, tl = call("GET", "/api/intel/timeline", token=pat_tok, expect=200)
    kinds = {i["kind"] for i in tl}
    check("timeline aggregates screening+vital+reminder", {"screening", "vital", "reminder"} <= kinds, str(kinds))
    dates = [i["date"] for i in tl if i["date"]]
    check("timeline newest first", dates == sorted(dates, reverse=True))
    _, tl_me = call("GET", f"/api/intel/timeline?member_id={pat_id}", token=pat_tok, expect=200)
    check("timeline member filter works", isinstance(tl_me, list))
    call("GET", "/api/intel/timeline", expect=401)

    # --- admin analytics --------------------------------------------------
    call("GET", "/api/intel/admin/analytics", token=pat_tok, expect=403)
    _, an = call("GET", "/api/intel/admin/analytics", token=adm_tok, expect=200)
    check("analytics has all sections", all(k in an for k in
        ["requests_by_city", "fulfilment", "monthly", "donors_by_group", "appointments_by_status", "reminders_due", "push"]), str(an)[:120])
    check("analytics monthly = 6 months", len(an.get("monthly", [])) == 6, f"got {len(an.get('monthly', []))}")
    dump = json.dumps(an)
    check("analytics has no personal data", "@" not in dump and "lifelink.demo" not in dump and "phase3verify" not in dump)

    # --- web push (no VAPID keys on local serve — honest states only) -----
    _, ps = call("GET", "/api/intel/push/status", token=pat_tok, expect=200)
    check("push status unconfigured locally", ps.get("vapid_configured") is False and ps.get("subscribed") is False)
    call("POST", "/api/intel/push/subscribe", token=pat_tok, body={
        "endpoint": "https://example.invalid/push/1", "p256dh": "x", "auth": "y"}, expect=503)
    call("POST", "/api/intel/push/dispatch-due", token=pat_tok, expect=403)
    _, dd = call("POST", "/api/intel/push/dispatch-due", token=adm_tok, expect=200)
    check("dispatch-due returns counts", all(k in dd for k in ["checked", "sent", "failed", "skipped"]))

    # --- privacy ----------------------------------------------------------
    _, exp = call("GET", "/api/intel/privacy/export", token=pat_tok, expect=200)
    dump = json.dumps(exp).lower()
    check("export has no password/hash", "password" not in dump and "hash" not in dump)
    check("export has user + vitals", "user" in exp and "vitals" in exp)
    _, cons = call("GET", "/api/intel/privacy/consents", token=pat_tok, expect=200)
    check("consents shape", "audit" in cons and "organ_consent" in cons and "emergency_profile" in cons)
    call("POST", "/api/intel/privacy/delete", token=dele_tok, body={"password": "Wrong1234!"}, expect=400)
    _, dl = call("POST", "/api/intel/privacy/delete", token=dele_tok, body={"password": "Test1234!"}, expect=200)
    check("delete returns ok", dl.get("ok") is True)
    # Login is blocked after deletion: 401, not 403 — delete randomises the
    # password first, so the password check fails before the suspended
    # check is reached. Either way the account can never sign in again.
    call("POST", "/api/auth/login", body={"email": "phase3verify-delete@lifelink.demo", "password": "Test1234!"}, expect=401)

    # --- donor badges -----------------------------------------------------
    _, prof = call("POST", "/api/blood/donors", token=don_tok, body={
        "full_name": "P3 Verify Donor", "blood_group": "O+", "city": "Peshawar",
        "availability_status": "available", "consent_to_requests": True}, expect=201)
    _, b0 = call("GET", "/api/intel/donors/me/badges", token=don_tok, expect=200)
    check("badges start at 0", b0.get("donation_count") == 0 and b0.get("badges") == [])
    _, ld = call("POST", "/api/blood/donors/log-donation", token=don_tok, body={
        "donation_date": "2026-08-15T10:00:00"}, expect=200)
    _, b1 = call("GET", "/api/intel/donors/me/badges", token=don_tok, expect=200)
    check("1 donation -> first_donation badge", b1.get("donation_count") == 1 and b1.get("badges") == ["first_donation"], str(b1))
    call("POST", "/api/blood/donors/log-donation", token=don_tok, body={"donation_date": "2026-08-15T10:00:00"}, expect=200)
    _, b1b = call("GET", "/api/intel/donors/me/badges", token=don_tok, expect=200)
    check("same date does not inflate count", b1b.get("donation_count") == 1)
    _, rows = call("GET", "/api/blood/donors?blood_group=" + urllib.parse.quote("O+", safe=""), expect=200)
    mine = next((r for r in rows if r.get("name") == "P3 Verify Donor" or r.get("full_name") == "P3 Verify Donor"), None)
    check("public donor row carries count+badges", mine is not None and mine.get("donation_count") == 1 and mine.get("badges") == ["first_donation"], str(mine)[:160])
    check("public row leaks no contact info", mine is not None and "phone" not in mine and "email" not in mine)

    # --- frontend bundle serves the new pages ----------------------------
    import urllib.request as _u
    with _u.urlopen(BASE + "/") as r:
        html = r.read().decode()
    check("index serves", "LifeLink AI" in html)
    with _u.urlopen(BASE + "/assets/" + html.split("/assets/")[1].split('"')[0]) as r:
        js = r.read().decode(errors="ignore")
    for needle in ["/assistant", "/timeline", "/mental-health", "/privacy", "phase3.assistant.title", "0311-7786264"]:
        check(f"bundle contains {needle}", needle in js)

    # --- cleanup ----------------------------------------------------------
    db_path = os.path.expanduser("~/workspace/lifelink/backend/lifelink.db")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    ids = [pat_id, don_id, dele_id]
    ph = ",".join("?" for _ in ids)
    for table, col in [
        ("assistant_messages", "user_id"),
        ("health_screenings", "user_id"),
        ("vital_readings", "user_id"),
        ("health_reminders", "user_id"),
        ("donation_logs", "donor_id"),
        ("blood_donor_profiles", "user_id"),
        ("push_subscriptions", "user_id"),
        ("notifications", "user_id"),
    ]:
        try:
            c.execute(f"DELETE FROM {table} WHERE {col} IN ({ph})", ids)
        except sqlite3.OperationalError:
            pass
    c.execute(f"DELETE FROM users WHERE id IN ({ph})", ids)
    conn.commit()
    left = c.execute("SELECT COUNT(*) FROM users WHERE email LIKE 'phase3verify-%'").fetchone()[0]
    conn.close()
    check("cleanup removed test users", left == 0, f"{left} left")

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
