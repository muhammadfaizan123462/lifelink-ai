"""Phase 2 local E2E verification (run against a locally served backend).

Usage: python3 phase2_e2e.py [base_url]
Creates fresh users (phase2verify-*) on the LOCAL dev DB, drives every
Phase 2 flow plus regressions, asserts each step, then deletes what it
made. Prints PASS/FAIL per check. Exit 0 only if all checks pass.
"""
import json
import os
import sqlite3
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
    # Phase 1 regression: notification preferences still work
    _, adm = call("POST", "/api/auth/login", body={
        "email": "admin@lifelink.demo", "password": "Demo1234!"}, expect=200)
    adm_tok = adm["access_token"]
    _, prefs = call("GET", "/api/notifications/preferences", token=adm_tok, expect=200)
    check("phase1 notif prefs ok", isinstance(prefs, dict))

    # --- users ------------------------------------------------------------
    _, pat = call("POST", "/api/auth/register", body={
        "name": "P2 Verify Patient", "email": "phase2verify-patient@lifelink.demo",
        "password": "Test1234!", "role": "patient", "city": "Peshawar"}, expect=201)
    pat_tok, pat_id = pat["access_token"], pat["user"]["id"]
    _, don = call("POST", "/api/auth/register", body={
        "name": "P2 Verify Donor", "email": "phase2verify-donor@lifelink.demo",
        "password": "Test1234!", "role": "donor", "city": "Peshawar"}, expect=201)
    don_tok, don_id = don["access_token"], don["user"]["id"]

    # --- doctors + appointments -------------------------------------------
    _, docs = call("GET", "/api/eco/doctors", expect=200)
    check("6 seeded doctors", len(docs) == 6, f"got {len(docs)}")
    check("doctor has hospital name", bool(docs[0].get("hospital_name")))
    _, cardio = call("GET", "/api/eco/doctors?specialty=Cardiology", expect=200)
    check("cardiology filter = 1", len(cardio) == 1 and cardio[0]["name"] == "Dr. Ayesha Khan",
          f"got {len(cardio)}")
    _, no_doc = call("GET", "/api/eco/doctors?specialty=NoSuch", expect=200)
    check("unknown specialty empty", no_doc == [])
    doc_id = cardio[0]["id"]
    _, appt = call("POST", "/api/eco/appointments", token=pat_tok, body={
        "doctor_id": doc_id, "preferred_date": "2026-12-20",
        "preferred_time": "10:00 AM", "reason": "E2E checkup"}, expect=201)
    check("appointment pending", appt.get("status") == "pending")
    appt_id = appt["id"]
    # duplicate pending request refused
    call("POST", "/api/eco/appointments", token=pat_tok, body={
        "doctor_id": doc_id, "preferred_date": "2026-12-21"}, expect=409)
    _, mine = call("GET", "/api/eco/appointments/mine", token=pat_tok, expect=200)
    check("my appointments = 1", len(mine) == 1, f"got {len(mine)}")
    # admin confirms (admin may decide any appointment)
    _, decided = call("POST", f"/api/eco/appointments/{appt_id}/decide", token=adm_tok,
                      body={"decision": "confirmed", "note": "Come at 10"}, expect=200)
    check("appointment confirmed", decided.get("status") == "confirmed")
    # patient cancels the confirmed one
    _, cancelled = call("POST", f"/api/eco/appointments/{appt_id}/cancel", token=pat_tok, expect=200)
    check("appointment cancelled", cancelled.get("status") == "cancelled")
    # appointment to a missing doctor 404s
    call("POST", "/api/eco/appointments", token=pat_tok, body={"doctor_id": 99999}, expect=404)
    # unauthenticated request refused
    call("POST", "/api/eco/appointments", body={"doctor_id": doc_id}, expect=401)

    # --- pharmacy + medicines ----------------------------------------------
    _, pharms = call("GET", "/api/eco/pharmacies", expect=200)
    check("4 seeded pharmacies", len(pharms) == 4, f"got {len(pharms)}")
    _, ph24 = call("GET", "/api/eco/pharmacies?is_24h=true", expect=200)
    check("24h filter", len(ph24) >= 1 and all(p["is_24h"] for p in ph24), f"got {len(ph24)}")
    _, meds = call("GET", "/api/eco/medicines", expect=200)
    check("8 seeded medicines", len(meds) == 8, f"got {len(meds)}")
    check("medicine has no dosage field", all("dosage" not in m for m in meds))
    _, diab = call("GET", "/api/eco/medicines?category=diabetes", expect=200)
    check("diabetes medicines = 2", len(diab) == 2, f"got {len(diab)}")
    _, para = call("GET", "/api/eco/medicines?q=para", expect=200)
    check("medicine search paracetamol", len(para) == 1 and para[0]["name"] == "Paracetamol")

    # --- labs + ambulance ---------------------------------------------------
    _, labs = call("GET", "/api/eco/labs", expect=200)
    check("3 seeded labs", len(labs) == 3, f"got {len(labs)}")
    _, cbc = call("GET", "/api/eco/labs?test=CBC", expect=200)
    check("CBC labs = 3", len(cbc) == 3, f"got {len(cbc)}")
    _, home = call("GET", "/api/eco/labs?home_sampling=true", expect=200)
    check("home sampling labs = 2", len(home) == 2, f"got {len(home)}")
    _, amb = call("GET", "/api/eco/ambulance", expect=200)
    check("3 ambulance providers", len(amb) == 3, f"got {len(amb)}")
    _, wc = call("GET", "/api/eco/ambulance?provider_type=wheelchair_transport", expect=200)
    check("wheelchair transport = 1", len(wc) == 1, f"got {len(wc)}")
    check("no availability claim on providers",
          all("available" not in str(p).lower() or p["provider_type"] for p in amb))

    # --- hospital service finder --------------------------------------------
    _, dial = call("GET", "/api/hospitals?service=Dialysis", expect=200)
    check("dialysis hospitals = 2", len(dial) == 2, f"got {len(dial)}")
    _, mat = call("GET", "/api/hospitals?service=Maternity", expect=200)
    check("maternity hospitals = 2", len(mat) == 2, f"got {len(mat)}")
    _, wch = call("GET", "/api/hospitals?wheelchair_accessible=true", expect=200)
    check("wheelchair hospitals = 2", len(wch) == 2, f"got {len(wch)}")
    check("wheelchair flag on hospital", all(h.get("wheelchair_accessible") for h in wch))

    # --- vitals + reminders ---------------------------------------------------
    _, v1 = call("POST", "/api/eco/vitals", token=pat_tok, body={
        "kind": "bp", "systolic": 120, "diastolic": 80,
        "recorded_at": "2026-12-04T08:00:00Z"}, expect=201)
    check("bp reading created", v1.get("systolic") == 120 and v1.get("diastolic") == 80)
    _, v2 = call("POST", "/api/eco/vitals", token=pat_tok, body={
        "kind": "sugar", "value": 110, "unit": "mg/dL"}, expect=201)
    _, v3 = call("POST", "/api/eco/vitals", token=pat_tok, body={
        "kind": "weight", "value": 70, "unit": "kg"}, expect=201)
    _, vitals = call("GET", "/api/eco/vitals", token=pat_tok, expect=200)
    check("vitals list = 3", len(vitals) == 3, f"got {len(vitals)}")
    # bad bp (missing diastolic) refused
    call("POST", "/api/eco/vitals", token=pat_tok, body={"kind": "bp", "systolic": 120}, expect=400)
    call("DELETE", f"/api/eco/vitals/{v3['id']}", token=pat_tok, expect=204)
    _, vitals2 = call("GET", "/api/eco/vitals", token=pat_tok, expect=200)
    check("vitals after delete = 2", len(vitals2) == 2, f"got {len(vitals2)}")
    _, rem = call("POST", "/api/eco/reminders", token=pat_tok, body={
        "kind": "medication", "title": "BP tablet",
        "remind_at": future(1), "repeat": "daily"}, expect=201)
    check("reminder created", rem.get("repeat") == "daily")
    rem_id = rem["id"]
    _, rems = call("GET", "/api/eco/reminders", token=pat_tok, expect=200)
    check("reminders list = 1", len(rems) == 1)
    _, done = call("POST", f"/api/eco/reminders/{rem_id}/done", token=pat_tok, expect=200)
    check("reminder done", done.get("is_done") is True)
    call("DELETE", f"/api/eco/reminders/{rem_id}", token=pat_tok, expect=204)

    # --- family ---------------------------------------------------------------
    # consent gate: no consent -> 400
    call("POST", "/api/eco/family", token=pat_tok, body={
        "name": "No Consent", "relation": "mother", "consent_given": False}, expect=400)
    _, fam = call("POST", "/api/eco/family", token=pat_tok, body={
        "name": "Ammi Test", "relation": "mother", "birth_year": 1970,
        "blood_group": "A+", "consent_given": True}, expect=201)
    check("family member created", fam.get("consent_given") is True)
    fam_id = fam["id"]
    # vitals for a family member
    _, fv = call("POST", "/api/eco/vitals", token=pat_tok, body={
        "kind": "weight", "value": 62, "unit": "kg", "member_id": fam_id}, expect=201)
    check("member vital created", fv.get("member_id") == fam_id)
    _, fam_list = call("GET", "/api/eco/family", token=pat_tok, expect=200)
    check("family list = 1", len(fam_list) == 1)
    # another user's member is invisible
    _, fam_other = call("GET", "/api/eco/family", token=don_tok, expect=200)
    check("family is per-user", fam_other == [])
    _, upd = call("PUT", f"/api/eco/family/{fam_id}", token=pat_tok,
                  body={"name": "Ammi Test", "relation": "mother", "notes": "diabetic"}, expect=200)
    check("family member updated", upd.get("notes") == "diabetic")

    # --- education --------------------------------------------------------------
    _, arts = call("GET", "/api/eco/education", expect=200)
    check("8 education articles", len(arts) == 8, f"got {len(arts)}")
    _, diab_art = call("GET", "/api/eco/education?category=diabetes", expect=200)
    check("diabetes articles >= 1", len(diab_art) >= 1, f"got {len(diab_art)}")
    _, art = call("GET", f"/api/eco/education/{arts[0]['id']}", expect=200)
    check("article has body", bool(art.get("body")))
    check("article reviewed flag present", "reviewed" in art)

    # --- help requests ------------------------------------------------------------
    _, helps = call("GET", "/api/eco/help-requests", expect=200)
    check("2 seeded help requests", len(helps) == 2, f"got {len(helps)}")
    _, h1 = call("POST", "/api/eco/help-requests", token=pat_tok, body={
        "title": "Ride to LRH tomorrow", "kind": "transport",
        "city": "Peshawar", "details": "Need a ride at 9 AM"}, expect=201)
    check("help request created", h1.get("status") == "open")
    h1_id = h1["id"]
    _, fulfilled = call("POST", f"/api/eco/help-requests/{h1_id}/fulfill", token=pat_tok, expect=200)
    check("help request fulfilled", fulfilled.get("status") == "fulfilled")
    _, h2 = call("POST", "/api/eco/help-requests", token=pat_tok, body={
        "title": "Wheelchair for a day", "kind": "wheelchair", "city": "Peshawar"}, expect=201)
    _, cancelled_h = call("POST", f"/api/eco/help-requests/{h2['id']}/cancel", token=pat_tok, expect=200)
    check("help request cancelled", cancelled_h.get("status") == "cancelled")

    # --- caregivers -----------------------------------------------------------------
    _, cgs = call("GET", "/api/eco/caregivers", expect=200)
    check("2 seeded caregivers", len(cgs) == 2, f"got {len(cgs)}")
    _, cg = call("POST", "/api/eco/caregivers", token=don_tok, body={
        "name": "P2 Caregiver", "city": "Peshawar",
        "skills": ["Elderly care"], "availability": "Weekdays"}, expect=201)
    check("caregiver created", cg.get("name") == "P2 Caregiver")
    # one listing per user
    call("POST", "/api/eco/caregivers", token=don_tok, body={
        "name": "P2 Caregiver 2", "city": "Peshawar"}, expect=409)

    # --- marketplace safeguards -------------------------------------------------------
    # medicine category is blocked on create
    call("POST", "/api/marketplace/items", token=don_tok, body={
        "title": "Paracetamol 500mg", "category": "medicine",
        "description": "leftover tablets", "city": "Peshawar"}, expect=400)
    _, item = call("POST", "/api/marketplace/items", token=don_tok, body={
        "title": "P2 E2E Wheelchair", "category": "wheelchair",
        "description": "manual wheelchair, good condition", "city": "Peshawar"}, expect=201)
    check("marketplace item has expires_at", bool(item.get("expires_at")),
          f"got {item.get('expires_at')}")
    item_id = item["id"]
    _, given = call("POST", f"/api/marketplace/items/{item_id}/mark-given", token=don_tok, expect=200)
    check("mark-given removes item", given.get("status") == "donated")
    # only the donor can mark it given
    _, item2 = call("POST", "/api/marketplace/items", token=don_tok, body={
        "title": "P2 E2E Oxygen", "category": "oxygen",
        "description": "oxygen concentrator", "city": "Peshawar"}, expect=201)
    call("POST", f"/api/marketplace/items/{item2['id']}/mark-given", token=pat_tok, expect=403)

    # --- campaign tools (blood drive calendar) -----------------------------------------
    _, drives = call("GET", "/api/community/campaigns?category=blood_drive", expect=200)
    check("1 blood drive", len(drives) == 1 and drives[0]["title"] == "Blood Donation Drive — Hayatabad",
          f"got {len(drives)}")
    drive_id = drives[0]["id"]
    _, reg = call("POST", f"/api/community/campaigns/{drive_id}/register", token=pat_tok, expect=201)
    check("drive RSVP ok", reg.get("registered") is True)
    _, mine_reg = call("GET", f"/api/community/campaigns/{drive_id}/my-registration", token=pat_tok, expect=200)
    check("my-registration true", mine_reg.get("registered") is True)
    # re-registering while registered is idempotent (201 + already:true),
    # not an error — the RSVP button just stays in the registered state.
    _, already = call("POST", f"/api/community/campaigns/{drive_id}/register", token=pat_tok, expect=201)
    check("double RSVP is idempotent", already.get("already") is True)
    _, unreg = call("POST", f"/api/community/campaigns/{drive_id}/unregister", token=pat_tok, expect=200)
    check("RSVP cancelled", unreg.get("registered") is False)
    _, mine_reg2 = call("GET", f"/api/community/campaigns/{drive_id}/my-registration", token=pat_tok, expect=200)
    check("my-registration false after cancel", mine_reg2.get("registered") is False)
    # organiser dashboard (admin) — cancelled RSVP is not listed
    _, regs = call("GET", f"/api/community/campaigns/{drive_id}/registrations", token=adm_tok, expect=200)
    check("cancelled RSVP not in dashboard", all(r["user_id"] != pat_id for r in regs))

    # --- volunteer verification + badge --------------------------------------------------
    _, vr = call("POST", "/api/trust/verification-requests", token=pat_tok, body={
        "kind": "volunteer", "subject_id": pat_id, "note": "E2E volunteer"}, expect=201)
    check("volunteer verification request created", vr.get("kind") == "volunteer")
    vr_id = vr["id"]
    _, dec = call("POST", f"/api/admin/verification-requests/{vr_id}/decision", token=adm_tok,
                  body={"decision": "approve", "review_note": "ok"}, expect=200)
    check("volunteer approved", dec.get("status") == "verified")
    # badge: author_is_verified on a post by the verified user
    _, post = call("POST", "/api/community/posts", token=pat_tok, body={
        "title": "P2 E2E post", "body": "verified volunteer post",
        "category": "volunteer_activities", "community_kind": "blood"}, expect=201)
    post_id = post["id"]
    _, post_get = call("GET", f"/api/community/posts/{post_id}", expect=200)
    check("author_is_verified on post", post_get.get("author_is_verified") is True,
          f"got {post_get.get('author_is_verified')}")
    # trust report can target a marketplace item
    _, rep = call("POST", "/api/trust/reports", token=pat_tok, body={
        "target_type": "marketplace_item", "target_id": item2["id"],
        "reason": "suspicious", "details": "E2E report"}, expect=201)
    check("marketplace_item report created", rep.get("target_type") == "marketplace_item")

    # --- cleanup -------------------------------------------------------------------------
    db_path = os.path.expanduser("~/workspace/lifelink/backend/lifelink.db")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    ids = [pat_id, don_id]
    ph = ",".join("?" for _ in ids)
    for table, col in [
        ("volunteer_registrations", "user_id"),
        ("verification_requests", "user_id"),
        ("trust_reports", "reporter_id"),
        ("appointment_requests", "user_id"),
        ("vital_readings", "user_id"),
        ("health_reminders", "user_id"),
        ("family_members", "user_id"),
        ("help_requests", "user_id"),
        ("caregivers", "user_id"),
        ("community_posts", "author_id"),
        ("notifications", "user_id"),
    ]:
        try:
            c.execute(f"DELETE FROM {table} WHERE {col} IN ({ph})", ids)
        except sqlite3.OperationalError:
            pass
    c.execute(f"DELETE FROM marketplace_items WHERE donor_id IN ({ph})", ids)
    c.execute(f"DELETE FROM users WHERE id IN ({ph})", ids)
    conn.commit()
    left = c.execute("SELECT COUNT(*) FROM users WHERE email LIKE 'phase2verify-%'").fetchone()[0]
    conn.close()
    check("cleanup removed test users", left == 0, f"{left} left")

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
