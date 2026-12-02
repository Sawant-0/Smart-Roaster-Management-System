import os
import sys
from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from seed import seed_data

TEST_DB_URL = "sqlite:///./test_smart_roster.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})


@event.listens_for(test_engine, "connect")
def _sqlite_fk(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module")
def client():
    if os.path.exists("./test_smart_roster.db"):
        os.remove("./test_smart_roster.db")
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    seed_data(db, force_reset=False)
    db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    if os.path.exists("./test_smart_roster.db"):
        os.remove("./test_smart_roster.db")


def get_headers(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.data if hasattr(res, 'data') else res.json()['access_token']}"}


def test_auth_and_rbac(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")
    lead_h = get_headers(client, "podlead.alpha@datastraw.in", "Lead@123")
    admin_h = get_headers(client, "admin@datastraw.in", "Admin@123")

    # Pod lead cannot create an employee or access admin user list
    r1 = client.post(
        "/api/employees",
        headers=lead_h,
        json={
            "employee_code": "EMP-999",
            "full_name": "Unauthorized Test",
            "email": "unauth@datastraw-ops.in",
            "designation": "CX Specialist",
            "date_of_joining": "2026-01-01",
        },
    )
    assert r1.status_code == 403

    r2 = client.get("/api/auth/users", headers=ops_h)
    assert r2.status_code == 403

    r3 = client.get("/api/auth/users", headers=admin_h)
    assert r3.status_code == 200
    assert len(r3.json()) >= 4


def test_employee_crud_and_duplicate_prevention(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")

    list_res = client.get("/api/employees", headers=ops_h)
    assert list_res.status_code == 200
    assert list_res.json()["total"] >= 30

    # Create employee
    create_res = client.post(
        "/api/employees",
        headers=ops_h,
        json={
            "employee_code": "EMP-101",
            "full_name": "Kunal Deshmukh",
            "email": "kunal.d@datastraw-ops.in",
            "designation": "CX Specialist",
            "pod_id": 1,
            "date_of_joining": "2026-06-01",
            "weekly_off_day": "SUNDAY",
            "preferred_weekly_off": "SUNDAY",
        },
    )
    assert create_res.status_code == 201
    emp_id = create_res.json()["id"]

    # Prevent duplicate employee_code & email
    dup_code = client.post(
        "/api/employees",
        headers=ops_h,
        json={
            "employee_code": "EMP-101",
            "full_name": "Dup",
            "email": "other@datastraw-ops.in",
            "designation": "CX Specialist",
            "date_of_joining": "2026-06-01",
        },
    )
    assert dup_code.status_code == 400

    dup_email = client.post(
        "/api/employees",
        headers=ops_h,
        json={
            "employee_code": "EMP-102",
            "full_name": "Dup Email",
            "email": "kunal.d@datastraw-ops.in",
            "designation": "CX Specialist",
            "date_of_joining": "2026-06-01",
        },
    )
    assert dup_email.status_code == 400

    # Update & deactivate
    upd = client.put(f"/api/employees/{emp_id}", headers=ops_h, json={"designation": "Senior CX Specialist"})
    assert upd.status_code == 200
    assert upd.json()["designation"] == "Senior CX Specialist"

    deact = client.delete(f"/api/employees/{emp_id}", headers=ops_h)
    assert deact.status_code == 200


def test_brand_process_pod_and_assignment_crud(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")

    # Create custom process
    p_res = client.post(
        "/api/processes",
        headers=ops_h,
        json={"process_code": "VIP_CARE", "name": "VIP Concierge", "description": "VIP orders"},
    )
    assert p_res.status_code == 201
    proc_id = p_res.json()["id"]

    # Create brand with process
    b_res = client.post(
        "/api/brands",
        headers=ops_h,
        json={
            "brand_code": "BRAND-TEST",
            "name": "TestGlow Co",
            "default_calendar_type": "DAILY_EXCEPT_HOLIDAYS",
            "min_daily_coverage": 1,
            "processes": [{"process_id": proc_id, "calendar_type": "365_DAYS", "min_staff_required": 1}],
        },
    )
    assert b_res.status_code == 201
    brand_id = b_res.json()["id"]

    # Invalid assignment: assign employee to a process not configured on brand
    all_procs = client.get("/api/processes", headers=ops_h).json()
    ndr_proc = next(p for p in all_procs if p["process_code"] == "NDR")
    bad_assign = client.post(
        "/api/assignments",
        headers=ops_h,
        json={
            "employee_id": 5,
            "brand_id": brand_id,
            "process_id": ndr_proc["id"],
            "assignment_role": "PRIMARY",
            "workload_percentage": 50,
            "start_date": "2026-12-01",
        },
    )
    assert bad_assign.status_code == 400

    # Valid assignment
    good_assign = client.post(
        "/api/assignments",
        headers=ops_h,
        json={
            "employee_id": 5,
            "brand_id": brand_id,
            "process_id": proc_id,
            "assignment_role": "BACKUP",
            "workload_percentage": 20,
            "start_date": "2026-12-01",
        },
    )
    assert good_assign.status_code == 201
    assign_id = good_assign.json()["id"]

    # Pod management
    pod_res = client.post(
        "/api/pods",
        headers=ops_h,
        json={"pod_code": "POD-TEST", "name": "Test Pod", "pod_lead_id": 1},
    )
    assert pod_res.status_code == 201

    # Cleanup assignment & brand so roster tests stay clean
    client.delete(f"/api/assignments/{assign_id}", headers=ops_h)
    client.delete(f"/api/brands/{brand_id}", headers=ops_h)


def test_leaves_comp_off_and_holidays(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")

    # Submit & approve comp-off
    lv = client.post(
        "/api/leaves",
        headers=ops_h,
        json={
            "employee_id": 20,
            "leave_type": "COMP_OFF",
            "start_date": "2027-01-05",
            "end_date": "2027-01-05",
            "reason": "Worked holiday shift",
        },
    )
    assert lv.status_code == 201
    lv_id = lv.json()["id"]

    dec = client.post(f"/api/leaves/{lv_id}/decision", headers=ops_h, json={"decision": "APPROVED"})
    assert dec.status_code == 200
    assert dec.json()["approval_status"] == "APPROVED"

    # Brand-specific holiday
    brands = client.get("/api/brands", headers=ops_h).json()
    urbn = next(b for b in brands if b["brand_code"] == "BRAND-URBN")
    hol = client.post(
        "/api/holidays",
        headers=ops_h,
        json={
            "name": "UrbanThread Jan Sale Pause",
            "holiday_date": "2027-01-12",
            "scope": "BRAND_SPECIFIC",
            "brand_ids": [urbn["id"]],
        },
    )
    assert hol.status_code == 201
    assert urbn["name"] in hol.json()["brand_names"]


def test_monthly_roster_constraints_and_conflicts(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")

    # Generate January 2027 roster
    gen = client.post(
        "/api/rosters/generate",
        headers=ops_h,
        json={"month": 1, "year": 2027, "plan_strategy": "BALANCED", "save_draft": True},
    )
    assert gen.status_code == 200
    roster_id = gen.json()["roster"]["id"]

    detail = client.get(f"/api/rosters/{roster_id}", headers=ops_h).json()
    assignments = detail["assignments"]
    conflicts = detail["conflicts"]

    # Verify employee 20 (approved COMP_OFF on 2027-01-05) is NEVER scheduled WORKING on 2027-01-05
    emp20_jan5 = [a for a in assignments if a["employee_id"] == 20 and a["roster_date"] == "2027-01-05"]
    assert len(emp20_jan5) == 1
    assert emp20_jan5[0]["status"] == "COMP_OFF"

    # Verify weekly off constraint: Priya Nair (EMP-006, weekly_off_day=TUESDAY) never works on Tuesdays
    emps = client.get("/api/employees", headers=ops_h).json()["items"]
    priya = next(e for e in emps if e["employee_code"] == "EMP-006")
    priya_tues = [
        a for a in assignments
        if a["employee_id"] == priya["id"]
        and date.fromisoformat(a["roster_date"]).weekday() == 1
    ]
    assert len(priya_tues) > 0
    assert all(a["status"] != "WORKING" for a in priya_tues)

    # Verify Kinetix Fuel (single-resource, no backup) flags Tuesday coverage gaps cleanly
    kinetix_conflicts = [
        c for c in conflicts
        if c["brand_name"] == "Kinetix Fuel" and c["is_mandatory"] and c["conflict_type"] == "NO_AVAILABLE_EMPLOYEE"
    ]
    assert len(kinetix_conflicts) >= 4


def test_scenario_1_2_3_manual_edit_and_partial_regeneration(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")

    # Use seeded December 2026 Roster (id=1)
    dec_roster = client.get("/api/rosters/1", headers=ops_h).json()
    emps = client.get("/api/employees", headers=ops_h).json()["items"]
    brands = client.get("/api/brands", headers=ops_h).json()
    procs = client.get("/api/processes", headers=ops_h).json()

    # SCENARIO 1: Single-resource brand unavailability (Kinetix Fuel on Dec 10-11, Priya Nair approved leave)
    kine_dec10_gaps = [
        c for c in dec_roster["conflicts"]
        if c["brand_name"] == "Kinetix Fuel" and c["conflict_date"] == "2026-12-10"
    ]
    assert len(kine_dec10_gaps) >= 1

    # AuraSkin Botanicals (single-resource EMP-005 on approved leave Dec 17 -> backup EMP-013 covers CS & NDR!)
    aura_dec17_working = [
        a for a in dec_roster["assignments"]
        if a["brand_name"] == "AuraSkin Botanicals" and a["roster_date"] == "2026-12-17" and a["status"] == "WORKING"
    ]
    assert len(aura_dec17_working) >= 1

    # SCENARIO 2: Multi-employee brand unavailability (LuxeGlow Beauty on Dec 8 when EMP-015 has COMP_OFF)
    luxe_dec8_working = [
        a for a in dec_roster["assignments"]
        if a["brand_name"] == "LuxeGlow Beauty" and a["roster_date"] == "2026-12-08" and a["status"] == "WORKING"
    ]
    assert len(luxe_dec8_working) >= 4  # Remaining staff cover CS(2), ACC(1), RET(1), NDR(1)

    # Manual edit preview (dry run) detects conflict when assigning Priya Nair (EMP-006) on her approved leave 2026-12-10
    priya = next(e for e in emps if e["employee_code"] == "EMP-006")
    kine = next(b for b in brands if b["brand_code"] == "BRAND-KINE")
    cs = next(p for p in procs if p["process_code"] == "CS")

    preview = client.post(
        "/api/rosters/1/manual-edit",
        headers=ops_h,
        json={
            "roster_date": "2026-12-10",
            "employee_id": priya["id"],
            "status": "WORKING",
            "brand_id": kine["id"],
            "process_id": cs["id"],
            "confirm_save": False,
        },
    )
    assert preview.status_code == 200
    assert preview.json()["is_clean"] is False
    assert any(w["type"] == "ASSIGNED_ON_LEAVE" for w in preview.json()["warnings"])

    # SCENARIO 3: Brand Rule Change (UrbanThread Co. switches CS from SUNDAYS_AND_HOLIDAYS_OFF -> 365_DAYS)
    rules = client.get("/api/working-rules", headers=ops_h).json()
    urbn = next(b for b in brands if b["brand_code"] == "BRAND-URBN")
    urbn_cs_rule = next(r for r in rules if r["brand_id"] == urbn["id"] and r["process_id"] == cs["id"])
    rule_upd = client.put(
        f"/api/working-rules/{urbn_cs_rule['id']}",
        headers=ops_h,
        json={"calendar_type": "365_DAYS"},
    )
    assert rule_upd.status_code == 200

    # Revalidate detects newly required Sunday coverage gaps for UrbanThread CS
    reval = client.post("/api/rosters/1/revalidate", headers=ops_h)
    assert reval.status_code == 200
    urbn_sunday_gaps = [
        c for c in reval.json()["conflicts"]
        if c["brand_id"] == urbn["id"] and c["process_id"] == cs["id"] and date.fromisoformat(c["conflict_date"]).weekday() == 6
    ]
    assert len(urbn_sunday_gaps) >= 1

    # Partial regeneration on Sunday 2026-12-06 for UrbanThread fills CS using backup without wiping other dates
    regen = client.post(
        "/api/rosters/1/partial-regenerate",
        headers=ops_h,
        json={
            "start_date": "2026-12-06",
            "end_date": "2026-12-06",
            "brand_ids": [urbn["id"]],
            "reason": "Rule change to 365-day CS",
        },
    )
    assert regen.status_code == 200
    assert regen.json()["entries_preserved"] > 0


def test_plan_comparison_approval_workflow_and_exports(client: TestClient):
    ops_h = get_headers(client, "ops@datastraw.in", "Ops@123")
    lead_h = get_headers(client, "podlead.alpha@datastraw.in", "Lead@123")

    # Compare alternative plans
    cmp_res = client.post("/api/rosters/compare-plans", headers=ops_h, json={"month": 12, "year": 2026})
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["plans"]) == 2
    assert cmp_res.json()["recommended_strategy"] in ("BALANCED", "PREFERENCE_FIRST")

    # Submit for review & Pod Lead review & Publish
    sub = client.post("/api/rosters/1/submit-review", headers=ops_h)
    assert sub.status_code == 200

    pod_rev = client.post(
        "/api/approvals/rosters/1/review",
        headers=lead_h,
        json={"pod_id": 1, "decision": "APPROVED", "feedback": "Alpha Pod coverage verified."},
    )
    assert pod_rev.status_code == 200

    pub = client.post("/api/rosters/1/publish?force=true", headers=ops_h)
    assert pub.status_code == 200
    assert pub.json()["status"] == "PUBLISHED"

    # Exports (CSV + Excel)
    csv_r = client.get("/api/reports/rosters/1/csv", headers=ops_h)
    assert csv_r.status_code == 200
    assert "Employee Code" in csv_r.text

    xlsx_r = client.get("/api/reports/rosters/1/excel", headers=ops_h)
    assert xlsx_r.status_code == 200
    assert len(xlsx_r.content) > 500

    # Dashboard stats remain valid and non-hardcoded
    dash = client.get("/api/dashboard", headers=ops_h).json()
    assert dash["kpis"]["total_employees"] >= 34
    assert dash["kpis"]["total_brands"] >= 10
