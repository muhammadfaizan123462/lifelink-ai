"""Phase 1 local E2E verification (run against a locally served backend).

Usage: python3 phase1_e2e.py [base_url]
Creates fresh users (phase1verify-*) on the LOCAL dev DB, drives every
Phase 1 flow, asserts each step, then deletes the users/requests it made.
Prints PASS/FAIL per check. Exit 0 only if all checks pass.
"""
import json
import sys
import urllib.request
import urllib.error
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


def future(hours=6):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def main():
    # --- regression: health, counts -------------------------------------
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

    # --- users ----------------------------------------------------------
    _, pat = call("POST", "/api/auth/register", body={
        "name": "P1 Verify Patient", "email": "phase1verify-patient@lifelink.demo",
        "password": "Test1234!", "role": "patient", "city": "Peshawar"}, expect=201)
    pat_tok, pat_id = pat["access_token"], pat["user"]["id"]
    _, don = call("POST", "/api/auth/register", body={
        "name": "P1 Verify Donor", "email": "phase1verify-donor@lifelink.demo",
        "password": "Test1234!", "role": "donor", "city": "Peshawar"}, expect=201)
    don_tok, don_id = don["access_token"], don["user"]["id"]
    _, adm = call("POST", "/api/auth/login", body={
        "email": "admin@lifelink.demo", "password": "Demo1234!"}, expect=200)
    adm_tok = adm["access_token"]

    # --- donor profile + request lifecycle ------------------------------
    _, prof = call("POST", "/api/blood/donors", token=don_tok, body={
        "full_name": "P1 Verify Donor", "blood_group": "O+", "city": "Peshawar",
        "availability_status": "available", "consent_to_requests": True}, expect=201)
    prof_id = prof["id"]
    _, req = call("POST", "/api/blood/requests", token=pat_tok, body={
        "patient_ref": "P1-E2E-001", "blood_group": "O+", "units": 2,
        "hospital_name": "Lady Reading Hospital", "department": "Emergency",
        "city": "Peshawar", "required_at": future(6), "urgency": "high",
        "contact_person": "P1 Verify", "contact_phone": "0300-0000006"}, expect=201)
    rid = req["id"]
    check("create -> matching", req["status"] == "matching", req["status"])
    check("expires_at set", bool(req.get("expires_at")))
    _, notes = call("GET", "/api/notifications", token=don_tok, expect=200)
    check("donor notified", any(n["type"] == "blood_request" and f"/blood/requests/{rid}" in (n.get("link") or "") for n in notes))
    _, resps = call("GET", f"/api/blood/requests/{rid}/responses", token=pat_tok, expect=200)
    check("requester sees responses + name", len(resps) >= 1 and bool(resps[0].get("donor_name")))
    _, acc = call("POST", f"/api/blood/requests/{rid}/respond", token=don_tok,
                  body={"status": "accepted", "notes": "On my way."}, expect=200)
    check("accept ok", acc["status"] == "accepted")
    _, got = call("GET", f"/api/blood/requests/{rid}", token=pat_tok, expect=200)
    check("accept -> contacted", got["status"] == "contacted", got["status"])
    _, pnotes = call("GET", "/api/notifications", token=pat_tok, expect=200)
    check("requester notified of accept", any(n["type"] == "blood_response" for n in pnotes))
    _, done = call("POST", f"/api/blood/requests/{rid}/respond", token=don_tok,
                   body={"status": "completed"}, expect=200)
    check("mark completed ok", done["status"] == "completed")
    _, me = call("GET", "/api/blood/donors/me", token=don_tok, expect=200)
    check("completed sets last donation + available_from",
          bool(me.get("last_donation_date")) and bool(me.get("available_from")))
    _, closed = call("POST", f"/api/blood/requests/{rid}/close", token=pat_tok,
                     body={"status": "fulfilled"}, expect=200)
    check("close -> fulfilled", closed["status"] == "fulfilled", closed["status"])
    _, hist = call("GET", f"/api/blood/requests/{rid}/history", token=pat_tok, expect=200)
    check("history pending>matching>contacted>fulfilled",
          [h["new_status"] for h in hist] == ["pending", "matching", "contacted", "fulfilled"],
          str([h["new_status"] for h in hist]))

    # --- duplicate + expiry ----------------------------------------------
    # Duplicate rule only blocks ACTIVE duplicates: create a fresh active
    # request, then the same patient_ref again -> 409.
    _, dup = call("POST", "/api/blood/requests", token=pat_tok, body={
        "patient_ref": "P1-E2E-DUP", "blood_group": "O+", "units": 1, "city": "Peshawar",
        "required_at": future(6), "urgency": "low",
        "contact_person": "X", "contact_phone": "0300-0000000"}, expect=201)
    check("fresh active request created", dup["status"] in ("pending", "matching"))
    call("POST", "/api/blood/requests", token=pat_tok, body={
        "patient_ref": "P1-E2E-DUP", "blood_group": "O+", "units": 1, "city": "Peshawar",
        "required_at": future(6), "urgency": "low",
        "contact_person": "X", "contact_phone": "0300-0000000"}, expect=409)
    _, exp = call("POST", "/api/blood/requests", token=pat_tok, body={
        "patient_ref": "P1-E2E-EXP", "blood_group": "O+", "units": 1, "city": "Peshawar",
        "required_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
        "urgency": "low", "contact_person": "X", "contact_phone": "0300-0000000"}, expect=201)
    _, exp2 = call("GET", f"/api/blood/requests/{exp['id']}", token=pat_tok, expect=200)
    check("past required_by -> expired on read", exp2["status"] == "expired", exp2["status"])

    # --- still-needed reminder + confirm ----------------------------------
    _, rem = call("POST", "/api/blood/requests", token=pat_tok, body={
        "patient_ref": "P1-E2E-REM", "blood_group": "O+", "units": 1, "city": "Peshawar",
        "required_at": future(6), "urgency": "low",
        "contact_person": "X", "contact_phone": "0300-0000000"}, expect=201)
    # Age it 49h directly in the DB, then list (sweep sends the reminder).
    import sqlite3
    c = sqlite3.connect("lifelink.db")
    c.execute("UPDATE blood_donation_requests SET created_at = datetime('now', '-49 hours') WHERE id = ?", (rem["id"],))
    c.commit(); c.close()
    call("GET", "/api/blood/requests", token=pat_tok, expect=200)
    _, pnotes2 = call("GET", "/api/notifications", token=pat_tok, expect=200)
    check("48h reminder sent", any(n["type"] == "blood_request_reminder" for n in pnotes2))
    _, conf = call("POST", f"/api/blood/requests/{rem['id']}/confirm-still-needed", token=pat_tok, expect=200)
    check("confirm still needed extends + clears reminder",
          conf.get("reminder_sent_at") is None and bool(conf.get("expires_at")))

    # --- availability toggle hides donor ----------------------------------
    # (A second donor: the first one already donated above, so the 90-day
    # rule would hide them regardless of the toggle.)
    _, don2 = call("POST", "/api/auth/register", body={
        "name": "P1 Verify Donor 2", "email": "phase1verify-donor2@lifelink.demo",
        "password": "Test1234!", "role": "donor", "city": "Peshawar"}, expect=201)
    don2_tok, don2_id = don2["access_token"], don2["user"]["id"]
    _, prof2 = call("POST", "/api/blood/donors", token=don2_tok, body={
        "full_name": "P1 Verify Donor 2", "blood_group": "O+", "city": "Peshawar",
        "availability_status": "available", "consent_to_requests": True}, expect=201)
    _, found0 = call("GET", "/api/blood/donors?blood_group=O%2B&city=Peshawar", expect=200)
    check("fresh donor listed before toggle", any(d["id"] == prof2["id"] for d in found0))
    _, hid = call("POST", "/api/blood/donors/availability", token=don2_tok,
                  body={"availability_status": "unavailable"}, expect=200)
    check("toggle unavailable ok", hid["availability_status"] == "unavailable")
    _, found = call("GET", "/api/blood/donors?blood_group=O%2B&city=Peshawar", expect=200)
    check("unavailable donor hidden", all(d["id"] != prof2["id"] for d in found))
    _, hid2 = call("POST", "/api/blood/donors/availability", token=don2_tok,
                   body={"availability_status": "available"}, expect=200)
    check("toggle available ok", hid2["availability_status"] == "available")
    _, found2 = call("GET", "/api/blood/donors?blood_group=O%2B&city=Peshawar", expect=200)
    check("available donor listed again", any(d["id"] == prof2["id"] for d in found2))

    # --- trust report + admin resolution -----------------------------------
    _, rep = call("POST", "/api/trust/reports", token=pat_tok, body={
        "target_type": "blood_request", "target_id": rem["id"],
        "reason": "Suspicious or fake", "details": "E2E test report."}, expect=201)
    check("report created open", rep["status"] == "open")
    _, queue = call("GET", "/api/admin/trust-reports?status=open", token=adm_tok, expect=200)
    check("admin trust queue lists it", any(r["id"] == rep["id"] for r in queue))
    _, res = call("POST", f"/api/admin/trust-reports/{rep['id']}/resolve", token=adm_tok,
                  body={"action": "action", "notes": "E2E check."}, expect=200)
    check("resolve action cancels request", res.get("effect") == "blood request cancelled", str(res))
    _, rem2 = call("GET", f"/api/blood/requests/{rem['id']}", token=pat_tok, expect=200)
    check("reported request now cancelled", rem2["status"] == "cancelled", rem2["status"])

    # --- verification request + admin decision ------------------------------
    _, vr = call("POST", "/api/trust/verification-requests", token=don_tok,
                 body={"kind": "donor"}, expect=201)
    check("verification request pending", vr["status"] == "pending")
    _, vq = call("GET", "/api/admin/verification-requests?status=pending", token=adm_tok, expect=200)
    check("admin verification queue lists it", any(r["id"] == vr["id"] for r in vq))
    _, dec = call("POST", f"/api/admin/verification-requests/{vr['id']}/decision", token=adm_tok,
                  body={"decision": "approve", "review_note": "E2E check."}, expect=200)
    check("admin approve -> verified", dec.get("status") == "verified", str(dec))
    _, pub = call("GET", f"/api/users/{don_id}", expect=200)
    check("donor now publicly verified", pub.get("verified") is True, str(pub))

    # --- notification centre read/unread + preferences ----------------------
    _, prefs = call("GET", "/api/notifications/preferences", token=don_tok, expect=200)
    check("prefs default all true", all(prefs[k] is True for k in
          ("blood_requests", "donor_invitations", "verification_updates", "community", "reminders")))
    _, prefs2 = call("PUT", "/api/notifications/preferences", token=don_tok,
                     body={"community": False}, expect=200)
    check("prefs update sticks", prefs2["community"] is False)
    _, notes3 = call("GET", "/api/notifications", token=don_tok, expect=200)
    unread = [n for n in notes3 if not n["is_read"]]
    check("unread notifications exist", len(unread) >= 1, f"{len(unread)} unread")
    if unread:
        call("POST", f"/api/notifications/{unread[0]['id']}/read", token=don_tok, expect=200)
        _, notes4 = call("GET", "/api/notifications", token=don_tok, expect=200)
        check("mark read works", any(n["id"] == unread[0]["id"] and n["is_read"] for n in notes4))
    call("POST", "/api/notifications/read-all", token=don_tok, expect=200)
    _, notes5 = call("GET", "/api/notifications", token=don_tok, expect=200)
    check("mark all read works", all(n["is_read"] for n in notes5))

    # --- emergency contacts + profile ---------------------------------------
    cids = []
    for i in range(3):
        _, cc = call("POST", "/api/emergency-contacts", token=pat_tok, body={
            "name": f"E2E Contact {i}", "phone": f"0300-00000{i}0", "relation": "Family"}, expect=201)
        cids.append(cc["id"])
    check("3 contacts added", len(cids) == 3)
    call("POST", "/api/emergency-contacts", token=pat_tok, body={
        "name": "Fourth", "phone": "0300-0000009"}, expect=409)
    _, prof_e = call("PUT", "/api/emergency-profile", token=pat_tok, body={
        "full_name": "P1 Verify Patient", "blood_group": "O+", "allergies": "Peanuts",
        "consent_given": False}, expect=400)
    _, prof_e2 = call("PUT", "/api/emergency-profile", token=pat_tok, body={
        "full_name": "P1 Verify Patient", "blood_group": "O+", "allergies": "Peanuts",
        "consent_given": True}, expect=200)
    check("profile saved with consent + timestamp",
          prof_e2["consent_given"] is True and bool(prof_e2.get("consent_at")))
    _, prof_e3 = call("GET", "/api/emergency-profile", token=pat_tok, expect=200)
    check("profile readable", prof_e3.get("allergies") == "Peanuts")

    # --- admin audit log -----------------------------------------------------
    _, audit = call("GET", "/api/admin/audit-log", token=adm_tok, expect=200)
    acts = {a["action"] for a in audit}
    check("audit log has request_created + trust_report_created",
          "request_created" in acts and "trust_report_created" in acts, str(sorted(acts)[:12]))

    # --- login page: no demo credentials in served frontend ------------------
    with urllib.request.urlopen(BASE + "/") as r:
        html = r.read().decode()
    check("served index.html references new bundle", "index-CMxaVJ_u.js" in html)
    with urllib.request.urlopen(BASE + "/assets/index-CMxaVJ_u.js") as r:
        bundle = r.read().decode()
    check("bundle has no demo credentials", "Demo1234" not in bundle and "admin@lifelink.demo" not in bundle)
    check("bundle has no demo password", "Demo1234!" not in bundle)

    # --- cleanup: delete what this script created ----------------------------
    import sqlite3
    ids = (pat_id, don_id, don2_id)
    ph = ", ".join("?" * len(ids))
    c = sqlite3.connect("lifelink.db")
    c.execute(f"DELETE FROM blood_donor_responses WHERE donor_id IN ({ph})", ids)
    c.execute(f"DELETE FROM blood_request_status_history WHERE request_id IN (SELECT id FROM blood_donation_requests WHERE requester_id IN ({ph}))", ids)
    c.execute(f"DELETE FROM blood_donation_requests WHERE requester_id IN ({ph})", ids)
    c.execute(f"DELETE FROM moderation_actions WHERE target_type = 'trust_report' AND target_id IN (SELECT id FROM trust_reports WHERE reporter_id IN ({ph}))", ids)
    c.execute(f"DELETE FROM trust_reports WHERE reporter_id IN ({ph})", ids)
    c.execute(f"DELETE FROM verification_requests WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM notification_preferences WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM notifications WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM emergency_contacts WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM emergency_profiles WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM blood_donor_profiles WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM user_profiles WHERE user_id IN ({ph})", ids)
    c.execute(f"DELETE FROM audit_logs WHERE actor_id IN ({ph})", ids)
    c.execute(f"DELETE FROM users WHERE id IN ({ph})", ids)
    c.commit()
    left = c.execute("SELECT COUNT(*) FROM users WHERE email LIKE 'phase1verify-%'").fetchone()[0]
    c.close()
    check("cleanup removed test users", left == 0, f"{left} left")

    print(f"\n{PASS.__len__()} passed, {FAIL.__len__()} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
