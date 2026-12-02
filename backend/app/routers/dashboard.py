from collections import Counter, defaultdict
from datetime import date
from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import (
    Brand,
    Employee,
    EmployeeAssignment,
    Leave,
    Pod,
    Process,
    Roster,
    RosterApproval,
    RosterAssignment,
    RosterHistory,
    SchedulingConflict,
    User,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    today = date.today()

    employees = db.query(Employee).options(joinedload(Employee.pod)).all()
    active_employees = [e for e in employees if e.employment_status == "ACTIVE"]
    brands = db.query(Brand).filter(Brand.status == "ACTIVE").all()
    processes = db.query(Process).filter(Process.is_active == True).all()  # noqa: E712
    pods = db.query(Pod).filter(Pod.status == "ACTIVE").all()

    pending_leaves = (
        db.query(Leave)
        .options(joinedload(Leave.employee))
        .filter(Leave.approval_status == "PENDING")
        .order_by(Leave.start_date)
        .all()
    )

    upcoming_leaves = (
        db.query(Leave)
        .options(joinedload(Leave.employee))
        .filter(
            Leave.end_date >= today,
            Leave.approval_status.in_(["APPROVED", "PENDING"]),
        )
        .order_by(Leave.start_date)
        .limit(8)
        .all()
    )

    # Latest roster for current month or most recent
    latest_roster = (
        db.query(Roster)
        .filter(Roster.year == today.year, Roster.month == today.month)
        .order_by(Roster.id.desc())
        .first()
    ) or db.query(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.id.desc()).first()

    working_today_emp_ids = set()
    wo_today_emp_ids = set()
    leave_today_emp_ids = set()
    today_summary_rows: List[Dict[str, Any]] = []
    open_conflicts: List[SchedulingConflict] = []
    brands_with_gaps_ids = set()
    daily_staffing_overview: List[Dict[str, Any]] = []
    brand_coverage_status: List[Dict[str, Any]] = []

    if latest_roster:
        ras = (
            db.query(RosterAssignment)
            .options(
                joinedload(RosterAssignment.employee),
                joinedload(RosterAssignment.brand),
                joinedload(RosterAssignment.process),
            )
            .filter(RosterAssignment.roster_id == latest_roster.id)
            .all()
        )
        # Pick reference date (today if in roster month, else 1st of roster month)
        ref_date = today if (today.year == latest_roster.year and today.month == latest_roster.month) else date(latest_roster.year, latest_roster.month, 1)

        day_buckets = defaultdict(lambda: {"working": set(), "weekly_off": set(), "leave": set()})
        brand_slot_counts = defaultdict(lambda: {"working": 0})
        for r in ras:
            if r.status == "WORKING":
                day_buckets[r.roster_date]["working"].add(r.employee_id)
                if r.brand:
                    brand_slot_counts[r.brand.name]["working"] += 1
            elif r.status == "WEEKLY_OFF":
                day_buckets[r.roster_date]["weekly_off"].add(r.employee_id)
            elif r.status in ("LEAVE", "COMP_OFF"):
                day_buckets[r.roster_date]["leave"].add(r.employee_id)

            if r.roster_date == ref_date:
                if r.status == "WORKING":
                    working_today_emp_ids.add(r.employee_id)
                elif r.status == "WEEKLY_OFF":
                    wo_today_emp_ids.add(r.employee_id)
                elif r.status in ("LEAVE", "COMP_OFF"):
                    leave_today_emp_ids.add(r.employee_id)

                if len(today_summary_rows) < 12:
                    today_summary_rows.append(
                        {
                            "employee_name": r.employee.full_name if r.employee else "-",
                            "employee_code": r.employee.employee_code if r.employee else "-",
                            "brand_name": r.brand.name if r.brand else "-",
                            "process_code": r.process.process_code if r.process else "-",
                            "status": r.status,
                        }
                    )

        for d_val in sorted(day_buckets.keys())[:14]:
            daily_staffing_overview.append(
                {
                    "date": d_val.strftime("%b %d"),
                    "working": len(day_buckets[d_val]["working"]),
                    "weekly_off": len(day_buckets[d_val]["weekly_off"]),
                    "leave": len(day_buckets[d_val]["leave"]),
                }
            )

        open_conflicts = (
            db.query(SchedulingConflict)
            .options(
                joinedload(SchedulingConflict.brand),
                joinedload(SchedulingConflict.process),
                joinedload(SchedulingConflict.employee),
            )
            .filter(
                SchedulingConflict.roster_id == latest_roster.id,
                SchedulingConflict.resolution_status == "OPEN",
            )
            .order_by(SchedulingConflict.is_mandatory.desc(), SchedulingConflict.conflict_date)
            .all()
        )
        brands_with_gaps_ids = {c.brand_id for c in open_conflicts if c.is_mandatory and c.brand_id}

        brand_gap_counts = Counter(c.brand.name for c in open_conflicts if c.is_mandatory and c.brand)
        for b in brands:
            brand_coverage_status.append(
                {
                    "brand": b.name.split()[0],
                    "full_name": b.name,
                    "assigned_shifts": brand_slot_counts[b.name]["working"],
                    "open_gaps": brand_gap_counts.get(b.name, 0),
                }
            )
    else:
        # Fallback to weekday-based estimates from active assignments & leaves if no roster generated yet
        weekday_names = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
        today_wd = weekday_names[today.weekday()]
        approved_today = {
            lv.employee_id
            for lv in db.query(Leave).filter(
                Leave.approval_status == "APPROVED",
                Leave.start_date <= today,
                Leave.end_date >= today,
            ).all()
        }
        for e in active_employees:
            if e.id in approved_today:
                leave_today_emp_ids.add(e.id)
            elif e.weekly_off_day == today_wd:
                wo_today_emp_ids.add(e.id)
            else:
                working_today_emp_ids.add(e.id)

    # Chart 1: Employee distribution by pod
    pod_counts = Counter(e.pod.name if e.pod else "Unassigned" for e in active_employees)
    emp_by_pod = [{"name": k, "count": v} for k, v in pod_counts.items()]

    # Chart 2: Employee distribution by brand
    active_assignments = (
        db.query(EmployeeAssignment)
        .options(joinedload(EmployeeAssignment.brand), joinedload(EmployeeAssignment.process))
        .filter(EmployeeAssignment.status == "ACTIVE")
        .all()
    )
    brand_emp_sets = defaultdict(set)
    proc_emp_sets = defaultdict(set)
    for a in active_assignments:
        if a.brand:
            brand_emp_sets[a.brand.name].add(a.employee_id)
        if a.process:
            proc_emp_sets[a.process.process_code].add(a.employee_id)

    emp_by_brand = [{"name": b.name.split()[0], "full_name": b.name, "employees": len(brand_emp_sets[b.name])} for b in brands]

    # Chart 3: Leave distribution
    all_leaves = db.query(Leave).all()
    leave_type_counts = Counter(lv.leave_type.replace("_", " ").title() for lv in all_leaves)
    leave_distribution = [{"name": k, "value": v} for k, v in leave_type_counts.items()]

    # Chart 6: Process-wise staffing
    process_staffing = [{"process": p.process_code, "name": p.name, "staff": len(proc_emp_sets[p.process_code])} for p in processes]

    # Recent activities & pending approvals
    recent_history = (
        db.query(RosterHistory)
        .options(joinedload(RosterHistory.changed_by))
        .order_by(RosterHistory.created_at.desc())
        .limit(6)
        .all()
    )
    pending_approvals = (
        db.query(RosterApproval)
        .options(joinedload(RosterApproval.pod), joinedload(RosterApproval.roster))
        .filter(RosterApproval.decision == "PENDING")
        .limit(6)
        .all()
    )

    return {
        "kpis": {
            "total_employees": len(employees),
            "active_employees": len(active_employees),
            "total_brands": len(brands),
            "total_processes": len(processes),
            "total_pods": len(pods),
            "employees_working_today": len(working_today_emp_ids),
            "employees_on_weekly_off": len(wo_today_emp_ids),
            "employees_on_leave": len(leave_today_emp_ids),
            "pending_leave_requests": len(pending_leaves),
            "total_scheduling_conflicts": len([c for c in open_conflicts if c.is_mandatory]),
            "brands_with_coverage_gaps": len(brands_with_gaps_ids),
        },
        "latest_roster": (
            {
                "id": latest_roster.id,
                "name": latest_roster.name,
                "status": latest_roster.status,
                "coverage_percentage": latest_roster.coverage_percentage,
                "month": latest_roster.month,
                "year": latest_roster.year,
            }
            if latest_roster
            else None
        ),
        "charts": {
            "employee_by_pod": emp_by_pod,
            "employee_by_brand": emp_by_brand,
            "leave_distribution": leave_distribution,
            "daily_staffing_overview": daily_staffing_overview,
            "brand_coverage_status": brand_coverage_status,
            "process_staffing": process_staffing,
        },
        "today_roster_summary": today_summary_rows,
        "upcoming_leaves": [
            {
                "id": lv.id,
                "employee_name": lv.employee.full_name if lv.employee else "-",
                "leave_type": lv.leave_type,
                "start_date": lv.start_date.isoformat(),
                "end_date": lv.end_date.isoformat(),
                "approval_status": lv.approval_status,
            }
            for lv in upcoming_leaves
        ],
        "recent_activities": [
            {
                "id": h.id,
                "action": h.action,
                "description": h.description,
                "actor": h.changed_by.full_name if h.changed_by else "System",
                "created_at": h.created_at.isoformat(),
            }
            for h in recent_history
        ],
        "critical_conflicts": [
            {
                "id": c.id,
                "roster_id": c.roster_id,
                "date": c.conflict_date.isoformat(),
                "severity": c.severity,
                "conflict_type": c.conflict_type,
                "brand_name": c.brand.name if c.brand else "-",
                "process_code": c.process.process_code if c.process else "-",
                "explanation": c.explanation,
            }
            for c in open_conflicts[:6]
        ],
        "pending_approvals": [
            {
                "id": ap.id,
                "roster_id": ap.roster_id,
                "roster_name": ap.roster.name if ap.roster else "-",
                "pod_name": ap.pod.name if ap.pod else "Company-wide",
                "decision": ap.decision,
            }
            for ap in pending_approvals
        ],
    }
