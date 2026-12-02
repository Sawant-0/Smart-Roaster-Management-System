"""
Database seed script for the Smart Roster Management System.
Populates realistic D2C operations data:
- 4 Operational Pods with Pod Leads
- 34 Employees (4 Pod Leads + 30 CX/Ops Specialists)
- 5 Operational Processes (CS, ACC, RET, NDR, ESC)
- 10 D2C Brands (8 single-resource brands [80%], 2 multi-resource brands [20%])
- Working rules (365_DAYS, DAILY_EXCEPT_HOLIDAYS, SUNDAYS_AND_HOLIDAYS_OFF + day-of-week overrides)
- Public holidays (company-wide & brand-specific)
- Planned, approved, pending, rejected leaves & comp-offs
- Employee preferences & availability overrides
- Demo user accounts (Admin, Operations Manager, Pod Leads)
"""
import argparse
from datetime import date, datetime, timezone
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models import (
    Brand,
    BrandProcess,
    Employee,
    EmployeeAssignment,
    EmployeeAvailability,
    EmployeePreference,
    Holiday,
    Leave,
    Notification,
    Pod,
    Process,
    SpecialOperatingDay,
    User,
    WorkingRule,
)


def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed_data(db: Session, force_reset: bool = False) -> dict:
    if force_reset:
        reset_database()

    if db.query(Employee).count() > 0:
        return {"status": "already_seeded", "employees": db.query(Employee).count()}

    # 1. Processes
    processes_spec = [
        ("CS", "Customer Support", "Inbound omnichannel tickets, live chat, email, and voice support."),
        ("ACC", "Abandoned Cart Conversions", "Proactive outbound recovery for high-intent abandoned checkouts."),
        ("RET", "Retention", "Subscription renewals, win-back campaigns, and VIP customer care."),
        ("NDR", "Non-Delivery Report", "Courier exception handling, re-attempts, and address verification."),
        ("ESC", "Order Escalations", "High-priority refunds, damaged shipments, and marketplace escalations."),
    ]
    proc_map: dict[str, Process] = {}
    for code, name, desc in processes_spec:
        proc = Process(process_code=code, name=name, description=desc, is_active=True)
        db.add(proc)
        proc_map[code] = proc
    db.flush()

    # 2. Pods
    pods_spec = [
        ("POD-ALPHA", "Alpha Pod", "Skincare, Beauty & Wellness D2C accounts"),
        ("POD-BRAVO", "Bravo Pod", "Nutrition, Fitness & Beverage D2C accounts"),
        ("POD-CHARLIE", "Charlie Pod", "Apparel, Home & Lifestyle D2C accounts"),
        ("POD-DELTA", "Delta Pod", "Consumer Tech & Multi-brand Overflow accounts"),
    ]
    pod_map: dict[str, Pod] = {}
    for code, name, desc in pods_spec:
        pod = Pod(pod_code=code, name=name, description=desc, status="ACTIVE")
        db.add(pod)
        pod_map[code] = pod
    db.flush()

    # 3. Employees (34 total: 4 Pod Leads + 30 Specialists)
    employees_spec = [
        # Pod Leads (4)
        ("EMP-001", "Siddhant Kulkarni", "siddhant.k@datastraw-ops.in", "+91-98201-10001", "Operations", "Pod Lead", "POD-ALPHA", "SUNDAY", "SUNDAY", 3),
        ("EMP-002", "Ritika Deshpande", "ritika.d@datastraw-ops.in", "+91-98201-10002", "Operations", "Pod Lead", "POD-BRAVO", "SUNDAY", "SATURDAY", 3),
        ("EMP-003", "Manav Sengupta", "manav.s@datastraw-ops.in", "+91-98201-10003", "Operations", "Pod Lead", "POD-CHARLIE", "SUNDAY", "SUNDAY", 3),
        ("EMP-004", "Divya Subramanian", "divya.s@datastraw-ops.in", "+91-98201-10004", "Operations", "Pod Lead", "POD-DELTA", "SATURDAY", "SATURDAY", 3),
        # Single-resource dedicated brand leads (8)
        ("EMP-005", "Aarav Mehta", "aarav.m@datastraw-ops.in", "+91-98201-10005", "CX Operations", "Senior CX Specialist", "POD-ALPHA", "WEDNESDAY", "WEDNESDAY", 2),
        ("EMP-006", "Priya Nair", "priya.n@datastraw-ops.in", "+91-98201-10006", "CX Operations", "Senior CX Specialist", "POD-BRAVO", "TUESDAY", "TUESDAY", 2),
        ("EMP-007", "Rohan Verma", "rohan.v@datastraw-ops.in", "+91-98201-10007", "CX Operations", "CX Specialist", "POD-CHARLIE", "SUNDAY", "SUNDAY", 2),
        ("EMP-008", "Sneha Iyer", "sneha.i@datastraw-ops.in", "+91-98201-10008", "CX Operations", "CX Specialist", "POD-BRAVO", "MONDAY", "MONDAY", 2),
        ("EMP-009", "Kabir Sharma", "kabir.s@datastraw-ops.in", "+91-98201-10009", "CX Operations", "CX Specialist", "POD-CHARLIE", "SUNDAY", "SUNDAY", 2),
        ("EMP-010", "Ananya Rao", "ananya.r@datastraw-ops.in", "+91-98201-10010", "CX Operations", "Senior CX Specialist", "POD-ALPHA", "THURSDAY", "THURSDAY", 2),
        ("EMP-011", "Vikram Joshi", "vikram.j@datastraw-ops.in", "+91-98201-10011", "CX Operations", "CX Specialist", "POD-ALPHA", "FRIDAY", "FRIDAY", 2),
        ("EMP-012", "Diya Deshmukh", "diya.d@datastraw-ops.in", "+91-98201-10012", "CX Operations", "CX Specialist", "POD-BRAVO", "SUNDAY", "SUNDAY", 2),
        # Multi-brand backup & LuxeGlow / NovaTech multi-resource teams
        ("EMP-013", "Neha Kulkarni", "neha.k@datastraw-ops.in", "+91-98201-10013", "CX Operations", "Cross-Trained Specialist", "POD-ALPHA", "SATURDAY", "SATURDAY", 3),
        ("EMP-014", "Ishaan Kapoor", "ishaan.k@datastraw-ops.in", "+91-98201-10014", "CX Operations", "Senior CX Specialist", "POD-ALPHA", "MONDAY", "MONDAY", 2),
        ("EMP-015", "Meera Pillai", "meera.p@datastraw-ops.in", "+91-98201-10015", "Revenue & Retention", "ACC Specialist", "POD-ALPHA", "WEDNESDAY", "WEDNESDAY", 2),
        ("EMP-016", "Siddharth Malhotra", "siddharth.m@datastraw-ops.in", "+91-98201-10016", "Logistics Ops", "NDR Specialist", "POD-ALPHA", "THURSDAY", "THURSDAY", 2),
        ("EMP-017", "Tanvi Agarwal", "tanvi.a@datastraw-ops.in", "+91-98201-10017", "CX Operations", "Senior CX Specialist", "POD-DELTA", "TUESDAY", "TUESDAY", 2),
        ("EMP-018", "Arjun Menon", "arjun.m@datastraw-ops.in", "+91-98201-10018", "Revenue & Retention", "ACC Specialist", "POD-DELTA", "FRIDAY", "FRIDAY", 2),
        ("EMP-019", "Kritika Bansal", "kritika.b@datastraw-ops.in", "+91-98201-10019", "Logistics Ops", "NDR Specialist", "POD-DELTA", "SATURDAY", "SATURDAY", 2),
        # Additional specialists (15 more -> total 34)
        ("EMP-020", "Aditya Chauhan", "aditya.c@datastraw-ops.in", "+91-98201-10020", "CX Operations", "CX Specialist", "POD-ALPHA", "SUNDAY", "SUNDAY", 3),
        ("EMP-021", "Pooja Bhatt", "pooja.b@datastraw-ops.in", "+91-98201-10021", "Revenue & Retention", "Retention Specialist", "POD-ALPHA", "TUESDAY", "TUESDAY", 3),
        ("EMP-022", "Nikhil Tiwari", "nikhil.t@datastraw-ops.in", "+91-98201-10022", "Logistics Ops", "NDR Specialist", "POD-BRAVO", "THURSDAY", "THURSDAY", 3),
        ("EMP-023", "Rhea Chatterjee", "rhea.c@datastraw-ops.in", "+91-98201-10023", "CX Operations", "CX Specialist", "POD-BRAVO", "SUNDAY", "SUNDAY", 3),
        ("EMP-024", "Karanveer Gill", "karanveer.g@datastraw-ops.in", "+91-98201-10024", "Revenue & Retention", "ACC Specialist", "POD-BRAVO", "SATURDAY", "SATURDAY", 3),
        ("EMP-025", "Shreya Ghosh", "shreya.g@datastraw-ops.in", "+91-98201-10025", "CX Operations", "CX Specialist", "POD-CHARLIE", "MONDAY", "MONDAY", 3),
        ("EMP-026", "Devansh Patel", "devansh.p@datastraw-ops.in", "+91-98201-10026", "Logistics Ops", "NDR Specialist", "POD-CHARLIE", "WEDNESDAY", "WEDNESDAY", 3),
        ("EMP-027", "Aisha Siddiqui", "aisha.s@datastraw-ops.in", "+91-98201-10027", "Revenue & Retention", "Retention Specialist", "POD-CHARLIE", "FRIDAY", "FRIDAY", 3),
        ("EMP-028", "Varun Nambiar", "varun.n@datastraw-ops.in", "+91-98201-10028", "CX Operations", "Escalation Specialist", "POD-CHARLIE", "SUNDAY", "SUNDAY", 3),
        ("EMP-029", "Isha Saxena", "isha.s@datastraw-ops.in", "+91-98201-10029", "CX Operations", "CX Specialist", "POD-DELTA", "MONDAY", "MONDAY", 3),
        ("EMP-030", "Harshvardhan Rao", "harsh.r@datastraw-ops.in", "+91-98201-10030", "Logistics Ops", "NDR Specialist", "POD-DELTA", "WEDNESDAY", "WEDNESDAY", 3),
        ("EMP-031", "Nandini Bose", "nandini.b@datastraw-ops.in", "+91-98201-10031", "Revenue & Retention", "ACC Specialist", "POD-DELTA", "THURSDAY", "THURSDAY", 3),
        ("EMP-032", "Pranav Gokhale", "pranav.g@datastraw-ops.in", "+91-98201-10032", "CX Operations", "Cross-Trained Specialist", "POD-DELTA", "SUNDAY", "SUNDAY", 3),
        ("EMP-033", "Simran Kaur", "simran.k@datastraw-ops.in", "+91-98201-10033", "CX Operations", "Cross-Trained Specialist", "POD-ALPHA", "FRIDAY", "FRIDAY", 3),
        ("EMP-034", "Yashwant Hegde", "yashwant.h@datastraw-ops.in", "+91-98201-10034", "CX Operations", "Escalation Specialist", "POD-BRAVO", "WEDNESDAY", "WEDNESDAY", 3),
    ]

    emp_map: dict[str, Employee] = {}
    weekdays = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
    for idx, (code, name, email, phone, dept, desig, pod_code, wo, pref_wo, max_b) in enumerate(employees_spec):
        emp = Employee(
            employee_code=code,
            full_name=name,
            email=email,
            phone=phone,
            department=dept,
            designation=desig,
            pod_id=pod_map[pod_code].id,
            date_of_joining=date(2025, 1 + (idx % 10), 5 + (idx % 20)),
            employment_status="ACTIVE",
            weekly_off_day=wo,
            preferred_weekly_off=pref_wo,
            max_brands_per_day=max_b,
        )
        db.add(emp)
        emp_map[code] = emp
    db.flush()

    # Assign Pod Leads
    pod_map["POD-ALPHA"].pod_lead_id = emp_map["EMP-001"].id
    pod_map["POD-BRAVO"].pod_lead_id = emp_map["EMP-002"].id
    pod_map["POD-CHARLIE"].pod_lead_id = emp_map["EMP-003"].id
    pod_map["POD-DELTA"].pod_lead_id = emp_map["EMP-004"].id

    # Employee preferences
    for code, emp in emp_map.items():
        pref_days = [d for d in weekdays if d != emp.preferred_weekly_off]
        pref = EmployeePreference(
            employee_id=emp.id,
            preferred_weekly_off=emp.preferred_weekly_off,
            preferred_working_days=pref_days,
            workload_preference="BALANCED",
            max_consecutive_work_days=6,
            avoid_holiday_work=True,
        )
        db.add(pref)

    # 4. Demo Users (Admin, Operations Manager, Pod Leads)
    users_spec = [
        ("admin@datastraw.in", "Shruti Sawant (Admin)", "Admin@123", "ADMIN", None),
        ("ops@datastraw.in", "Raghavendra Nair (Ops Manager)", "Ops@123", "OPERATIONS_MANAGER", None),
        ("podlead.alpha@datastraw.in", "Siddhant Kulkarni (Alpha Lead)", "Lead@123", "POD_LEAD", emp_map["EMP-001"].id),
        ("podlead.bravo@datastraw.in", "Ritika Deshpande (Bravo Lead)", "Lead@123", "POD_LEAD", emp_map["EMP-002"].id),
        ("podlead.charlie@datastraw.in", "Manav Sengupta (Charlie Lead)", "Lead@123", "POD_LEAD", emp_map["EMP-003"].id),
        ("podlead.delta@datastraw.in", "Divya Subramanian (Delta Lead)", "Lead@123", "POD_LEAD", emp_map["EMP-004"].id),
    ]
    for email, full_name, pwd, role, emp_id in users_spec:
        db.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(pwd),
                role=role,
                is_active=True,
                employee_id=emp_id,
            )
        )
    db.flush()

    # 5. Brands (10 D2C brands: 8 single-resource + 2 multi-resource)
    brands_spec = [
        ("BRAND-AURA", "AuraSkin Botanicals", "Clean D2C skincare line (single-resource primary + cross-trained backup)", "365_DAYS", 1),
        ("BRAND-KINE", "Kinetix Fuel", "Sports nutrition & hydration brand (pure single-resource account)", "365_DAYS", 1),
        ("BRAND-URBN", "UrbanThread Co.", "Contemporary streetwear & apparel", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-BREW", "PureBrew Roasters", "Specialty artisanal coffee subscriptions", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-VELV", "VelvetHome Decor", "Modern home furnishings & textiles", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-ZENI", "Zenith Grooming", "Men's personal grooming & razors", "365_DAYS", 1),
        ("BRAND-BLOO", "BloomBaby Care", "Organic baby & maternity essentials", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-PEAK", "PeakFit Gear", "Home gym equipment & accessories", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-LUXE", "LuxeGlow Beauty", "High-volume luxury cosmetics (multi-resource 3-member team)", "365_DAYS", 2),
        ("BRAND-NOVA", "NovaTech Audio", "Wireless earbuds & smart audio (multi-resource 3-member team)", "365_DAYS", 2),
    ]
    brand_map: dict[str, Brand] = {}
    for code, name, desc, cal, cov in brands_spec:
        b = Brand(
            brand_code=code,
            name=name,
            description=desc,
            status="ACTIVE",
            default_calendar_type=cal,
            min_daily_coverage=cov,
        )
        db.add(b)
        brand_map[code] = b
    db.flush()

    # 6. Brand Processes + Working Rules
    brand_procs_spec = [
        # Single-resource brands (8)
        ("BRAND-AURA", "CS", "365_DAYS", 1),
        ("BRAND-AURA", "ACC", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-AURA", "RET", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-AURA", "NDR", "DAILY_EXCEPT_HOLIDAYS", 1),

        ("BRAND-KINE", "CS", "365_DAYS", 1),
        ("BRAND-KINE", "NDR", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-KINE", "ACC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),

        ("BRAND-URBN", "CS", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-URBN", "ACC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-URBN", "RET", "SUNDAYS_AND_HOLIDAYS_OFF", 1),

        ("BRAND-BREW", "CS", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-BREW", "RET", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-BREW", "NDR", "DAILY_EXCEPT_HOLIDAYS", 1),

        ("BRAND-VELV", "CS", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-VELV", "ACC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),

        ("BRAND-ZENI", "CS", "365_DAYS", 1),
        ("BRAND-ZENI", "NDR", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-ZENI", "ACC", "DAILY_EXCEPT_HOLIDAYS", 1),

        ("BRAND-BLOO", "CS", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-BLOO", "RET", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-BLOO", "NDR", "SUNDAYS_AND_HOLIDAYS_OFF", 1),

        ("BRAND-PEAK", "CS", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-PEAK", "ACC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-PEAK", "ESC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),

        # Multi-resource brands (2)
        ("BRAND-LUXE", "CS", "365_DAYS", 2),
        ("BRAND-LUXE", "ACC", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-LUXE", "RET", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
        ("BRAND-LUXE", "NDR", "DAILY_EXCEPT_HOLIDAYS", 1),

        ("BRAND-NOVA", "CS", "365_DAYS", 2),
        ("BRAND-NOVA", "ACC", "DAILY_EXCEPT_HOLIDAYS", 1),
        ("BRAND-NOVA", "NDR", "365_DAYS", 1),
        ("BRAND-NOVA", "ESC", "SUNDAYS_AND_HOLIDAYS_OFF", 1),
    ]

    for b_code, p_code, cal, min_staff in brand_procs_spec:
        bp = BrandProcess(
            brand_id=brand_map[b_code].id,
            process_id=proc_map[p_code].id,
            calendar_type=cal,
            min_staff_required=min_staff,
            is_active=True,
        )
        db.add(bp)

        day_overrides = None
        if b_code == "BRAND-LUXE" and p_code == "CS":
            day_overrides = {"SUNDAY": 1}
        elif b_code == "BRAND-NOVA" and p_code == "CS":
            day_overrides = {"SUNDAY": 1}

        wr = WorkingRule(
            rule_name=f"{brand_map[b_code].name} - {proc_map[p_code].process_code} Rule",
            brand_id=brand_map[b_code].id,
            process_id=proc_map[p_code].id,
            calendar_type=cal,
            min_staff_default=min_staff,
            day_min_staff_overrides=day_overrides,
            is_active=True,
        )
        db.add(wr)
    db.flush()

    # Special Operating Day example: Cyber Week Surge for LuxeGlow ACC on Dec 5, 2026
    db.add(
        SpecialOperatingDay(
            brand_id=brand_map["BRAND-LUXE"].id,
            process_id=proc_map["ACC"].id,
            override_date=date(2026, 12, 5),
            is_operating=True,
            min_staff=2,
            reason="Holiday Sale Flash Campaign",
        )
    )

    # 7. Employee Assignments (start_date = 2026-01-01)
    assign_start = date(2026, 1, 1)
    assignments_spec = [
        # AuraSkin Botanicals (Single dedicated EMP-005 + cross-trained backup EMP-013 & EMP-033)
        ("EMP-005", "BRAND-AURA", "CS", "PRIMARY", 40),
        ("EMP-005", "BRAND-AURA", "ACC", "PRIMARY", 20),
        ("EMP-005", "BRAND-AURA", "RET", "PRIMARY", 20),
        ("EMP-005", "BRAND-AURA", "NDR", "PRIMARY", 20),
        ("EMP-013", "BRAND-AURA", "CS", "BACKUP", 25),
        ("EMP-013", "BRAND-AURA", "NDR", "BACKUP", 25),
        ("EMP-033", "BRAND-AURA", "ACC", "BACKUP", 20),

        # Kinetix Fuel (Pure Single-resource EMP-006 — intentionally no backup to demonstrate Scenario 1 unresolved gap if EMP-006 is away!)
        ("EMP-006", "BRAND-KINE", "CS", "PRIMARY", 50),
        ("EMP-006", "BRAND-KINE", "NDR", "PRIMARY", 30),
        ("EMP-006", "BRAND-KINE", "ACC", "PRIMARY", 20),

        # UrbanThread Co. (Primary EMP-007 + multi-brand backup EMP-025/EMP-027)
        ("EMP-007", "BRAND-URBN", "CS", "PRIMARY", 40),
        ("EMP-007", "BRAND-URBN", "ACC", "PRIMARY", 30),
        ("EMP-007", "BRAND-URBN", "RET", "PRIMARY", 30),
        ("EMP-025", "BRAND-URBN", "CS", "SECONDARY", 30),
        ("EMP-027", "BRAND-URBN", "RET", "SECONDARY", 30),

        # PureBrew Roasters (Primary EMP-008 + backup EMP-022/EMP-023)
        ("EMP-008", "BRAND-BREW", "CS", "PRIMARY", 40),
        ("EMP-008", "BRAND-BREW", "RET", "PRIMARY", 30),
        ("EMP-008", "BRAND-BREW", "NDR", "PRIMARY", 30),
        ("EMP-023", "BRAND-BREW", "CS", "BACKUP", 30),
        ("EMP-022", "BRAND-BREW", "NDR", "BACKUP", 30),

        # VelvetHome Decor (Primary EMP-009 + backup EMP-026)
        ("EMP-009", "BRAND-VELV", "CS", "PRIMARY", 60),
        ("EMP-009", "BRAND-VELV", "ACC", "PRIMARY", 40),
        ("EMP-026", "BRAND-VELV", "CS", "BACKUP", 30),
        ("EMP-028", "BRAND-VELV", "ACC", "BACKUP", 25),

        # Zenith Grooming (Primary EMP-010 + backup EMP-020/EMP-021)
        ("EMP-010", "BRAND-ZENI", "CS", "PRIMARY", 50),
        ("EMP-010", "BRAND-ZENI", "NDR", "PRIMARY", 25),
        ("EMP-010", "BRAND-ZENI", "ACC", "PRIMARY", 25),
        ("EMP-020", "BRAND-ZENI", "CS", "SECONDARY", 35),
        ("EMP-021", "BRAND-ZENI", "ACC", "SECONDARY", 25),

        # BloomBaby Care (Primary EMP-011 + backup EMP-033)
        ("EMP-011", "BRAND-BLOO", "CS", "PRIMARY", 40),
        ("EMP-011", "BRAND-BLOO", "RET", "PRIMARY", 30),
        ("EMP-011", "BRAND-BLOO", "NDR", "PRIMARY", 30),
        ("EMP-033", "BRAND-BLOO", "CS", "SECONDARY", 35),
        ("EMP-021", "BRAND-BLOO", "RET", "BACKUP", 25),

        # PeakFit Gear (Primary EMP-012 + backup EMP-024/EMP-034)
        ("EMP-012", "BRAND-PEAK", "CS", "PRIMARY", 40),
        ("EMP-012", "BRAND-PEAK", "ACC", "PRIMARY", 30),
        ("EMP-012", "BRAND-PEAK", "ESC", "PRIMARY", 30),
        ("EMP-024", "BRAND-PEAK", "ACC", "SECONDARY", 30),
        ("EMP-034", "BRAND-PEAK", "ESC", "SECONDARY", 30),

        # LuxeGlow Beauty (Multi-resource brand: 3 core + overflow)
        ("EMP-014", "BRAND-LUXE", "CS", "PRIMARY", 50),
        ("EMP-014", "BRAND-LUXE", "RET", "PRIMARY", 30),
        ("EMP-014", "BRAND-LUXE", "NDR", "SECONDARY", 20),
        ("EMP-015", "BRAND-LUXE", "CS", "PRIMARY", 50),
        ("EMP-015", "BRAND-LUXE", "ACC", "PRIMARY", 50),
        ("EMP-016", "BRAND-LUXE", "NDR", "PRIMARY", 60),
        ("EMP-020", "BRAND-LUXE", "CS", "SECONDARY", 30),
        ("EMP-013", "BRAND-LUXE", "ACC", "BACKUP", 25),
        ("EMP-021", "BRAND-LUXE", "RET", "BACKUP", 25),

        # NovaTech Audio (Multi-resource brand: 3 core + overflow)
        ("EMP-017", "BRAND-NOVA", "CS", "PRIMARY", 50),
        ("EMP-017", "BRAND-NOVA", "ESC", "PRIMARY", 50),
        ("EMP-018", "BRAND-NOVA", "CS", "PRIMARY", 50),
        ("EMP-018", "BRAND-NOVA", "ACC", "PRIMARY", 50),
        ("EMP-019", "BRAND-NOVA", "CS", "PRIMARY", 40),
        ("EMP-019", "BRAND-NOVA", "NDR", "PRIMARY", 60),
        ("EMP-029", "BRAND-NOVA", "CS", "SECONDARY", 40),
        ("EMP-030", "BRAND-NOVA", "NDR", "SECONDARY", 40),
        ("EMP-031", "BRAND-NOVA", "ACC", "SECONDARY", 40),
        ("EMP-032", "BRAND-NOVA", "CS", "BACKUP", 40),
        ("EMP-034", "BRAND-NOVA", "ESC", "BACKUP", 30),

        # Multi-brand & Pod Lead supervisory / overflow coverage
        ("EMP-001", "BRAND-LUXE", "CS", "BACKUP", 20),
        ("EMP-002", "BRAND-BREW", "CS", "BACKUP", 20),
        ("EMP-003", "BRAND-URBN", "CS", "BACKUP", 20),
        ("EMP-004", "BRAND-NOVA", "ESC", "BACKUP", 20),
        ("EMP-022", "BRAND-PEAK", "CS", "BACKUP", 25),
        ("EMP-023", "BRAND-PEAK", "ACC", "BACKUP", 25),
        ("EMP-024", "BRAND-BREW", "RET", "BACKUP", 25),
        ("EMP-025", "BRAND-VELV", "CS", "SECONDARY", 30),
        ("EMP-026", "BRAND-URBN", "ACC", "BACKUP", 25),
        ("EMP-027", "BRAND-VELV", "ACC", "BACKUP", 25),
        ("EMP-028", "BRAND-URBN", "CS", "BACKUP", 25),
        ("EMP-029", "BRAND-ZENI", "CS", "BACKUP", 25),
        ("EMP-030", "BRAND-LUXE", "NDR", "BACKUP", 25),
        ("EMP-031", "BRAND-AURA", "ACC", "BACKUP", 25),
        ("EMP-032", "BRAND-ZENI", "NDR", "BACKUP", 25),
    ]

    for emp_code, b_code, p_code, role, wl in assignments_spec:
        db.add(
            EmployeeAssignment(
                employee_id=emp_map[emp_code].id,
                brand_id=brand_map[b_code].id,
                process_id=proc_map[p_code].id,
                assignment_role=role,
                workload_percentage=wl,
                start_date=assign_start,
                status="ACTIVE",
            )
        )
    db.flush()

    # 8. Holidays (December 2026 + January 2027)
    h1 = Holiday(
        name="Christmas Day",
        holiday_date=date(2026, 12, 25),
        description="Company-wide public holiday for Christmas",
        scope="COMPANY_WIDE",
    )
    h2 = Holiday(
        name="UrbanThread Founders Day",
        holiday_date=date(2026, 12, 14),
        description="Brand-specific warehouse & ops holiday for UrbanThread Co.",
        scope="BRAND_SPECIFIC",
        applicable_brands=[brand_map["BRAND-URBN"]],
    )
    h3 = Holiday(
        name="Year-End Inventory Pause",
        holiday_date=date(2026, 12, 31),
        description="Brand-specific inventory reconciliation day",
        scope="BRAND_SPECIFIC",
        applicable_brands=[brand_map["BRAND-VELV"], brand_map["BRAND-PEAK"]],
    )
    h4 = Holiday(
        name="New Year's Day",
        holiday_date=date(2027, 1, 1),
        description="Company-wide public holiday",
        scope="COMPANY_WIDE",
    )
    db.add_all([h1, h2, h3, h4])
    db.flush()

    # 9. Leaves & Comp-Offs (December 2026)
    admin_user = db.query(User).filter(User.role == "ADMIN").first()
    leaves_spec = [
        # Approved leave for Priya Nair (EMP-006) -> Kinetix Fuel single-resource gap demonstration!
        ("EMP-006", "PLANNED_LEAVE", date(2026, 12, 10), date(2026, 12, 11), "Family function out of town", "APPROVED", False),
        # Approved leave for Aarav Mehta (EMP-005) -> AuraSkin has backup EMP-013 & EMP-033!
        ("EMP-005", "PLANNED_LEAVE", date(2026, 12, 17), date(2026, 12, 17), "Personal appointment", "APPROVED", False),
        # Approved Comp-Off for Meera Pillai (EMP-015) on LuxeGlow Beauty (multi-resource brand absorbs!)
        ("EMP-015", "COMP_OFF", date(2026, 12, 8), date(2026, 12, 8), "Compensatory off for November sale weekend", "APPROVED", False),
        # Pending leaves (displayed, not automatically blocking unless configured)
        ("EMP-009", "PLANNED_LEAVE", date(2026, 12, 18), date(2026, 12, 19), "Short winter break", "PENDING", False),
        ("EMP-022", "CASUAL_LEAVE", date(2026, 12, 22), date(2026, 12, 23), "Travel plans", "PENDING", False),
        # Rejected leave
        ("EMP-011", "PLANNED_LEAVE", date(2026, 12, 24), date(2026, 12, 24), "Overlapping peak holiday Eve", "REJECTED", False),
    ]
    for emp_code, ltype, sdate, edate, reason, status, treat_pending in leaves_spec:
        db.add(
            Leave(
                employee_id=emp_map[emp_code].id,
                leave_type=ltype,
                start_date=sdate,
                end_date=edate,
                reason=reason,
                approval_status=status,
                treat_pending_as_unavailable=treat_pending,
                approved_by_id=admin_user.id if status in ("APPROVED", "REJECTED") and admin_user else None,
                approved_at=datetime.now(timezone.utc) if status in ("APPROVED", "REJECTED") else None,
            )
        )

    # 10. Employee Availability Overrides
    db.add(
        EmployeeAvailability(
            employee_id=emp_map["EMP-018"].id,
            date=date(2026, 12, 16),
            availability_status="UNAVAILABLE",
            reason="Medical checkup",
            created_by_id=admin_user.id if admin_user else None,
        )
    )

    # 11. Initial Notifications
    db.add_all(
        [
            Notification(
                target_role="OPERATIONS_MANAGER",
                category="LEAVE_REQUEST",
                title="Pending Leave Requests",
                message="Kabir Sharma (EMP-009) and Nikhil Tiwari (EMP-022) have pending leave requests for December 2026.",
                related_entity_type="Leave",
            ),
            Notification(
                target_role="ADMIN",
                category="COVERAGE_GAP",
                title="Kinetix Fuel Single-Resource Alert",
                message="Priya Nair (EMP-006) has approved leave on Dec 10–11; Kinetix Fuel currently has no backup resource.",
                related_entity_type="Brand",
                related_entity_id=brand_map["BRAND-KINE"].id,
            ),
        ]
    )

    db.commit()

    # 12. Generate initial December 2026 Draft Roster via the Scheduling Engine
    from app.services.scheduler import generate_and_save_roster

    ops_user = db.query(User).filter(User.role == "OPERATIONS_MANAGER").first()
    initial_roster = generate_and_save_roster(
        db,
        year=2026,
        month=12,
        name="December 2026 Operations Roster",
        plan_strategy="BALANCED",
        user_id=ops_user.id if ops_user else None,
    )

    return {
        "status": "seeded",
        "pods": db.query(Pod).count(),
        "employees": db.query(Employee).count(),
        "brands": db.query(Brand).count(),
        "processes": db.query(Process).count(),
        "assignments": db.query(EmployeeAssignment).count(),
        "holidays": db.query(Holiday).count(),
        "leaves": db.query(Leave).count(),
        "initial_roster_id": initial_roster.id,
        "initial_roster_coverage": initial_roster.coverage_percentage,
        "initial_roster_mandatory_conflicts": initial_roster.mandatory_conflicts_count,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Smart Roster Management database")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate tables before seeding")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = seed_data(db, force_reset=args.reset)
        print("Seed result:", result)
    finally:
        db.close()
