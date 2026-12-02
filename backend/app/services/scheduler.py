"""
Deterministic Constraint-Based Monthly Roster Scheduling Engine.

Separates:
1. Brand/process operating calendars (365_DAYS, DAILY_EXCEPT_HOLIDAYS, SUNDAYS_AND_HOLIDAYS_OFF)
   and day-of-week / special-operating-day minimum staffing rules.
2. Individual employee availability (approved leaves, comp-offs, weekly offs, explicit overrides).
3. Mandatory constraints (never violated silently) vs. soft preferences (honored when feasible).
"""
import calendar
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Brand,
    BrandProcess,
    Employee,
    EmployeeAssignment,
    EmployeeAvailability,
    EmployeePreference,
    Holiday,
    Leave,
    Process,
    Roster,
    RosterAssignment,
    RosterHistory,
    SchedulingConflict,
    SpecialOperatingDay,
    WorkingRule,
)
from app.services.notification_service import create_notification

WEEKDAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
ROLE_PRIORITY = {"PRIMARY": 0, "SECONDARY": 1, "BACKUP": 2}


def get_month_dates(year: int, month: int) -> List[date]:
    _, num_days = calendar.monthrange(year, month)
    return [date(year, month, d) for d in range(1, num_days + 1)]


def build_scheduling_context(
    db: Session,
    start_date: date,
    end_date: date,
    pod_id: Optional[int] = None,
    brand_ids: Optional[List[int]] = None,
    employee_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    emp_query = (
        db.query(Employee)
        .options(joinedload(Employee.preferences), joinedload(Employee.pod))
        .filter(Employee.employment_status == "ACTIVE")
    )
    if pod_id is not None:
        emp_query = emp_query.filter(Employee.pod_id == pod_id)
    if employee_ids:
        emp_query = emp_query.filter(Employee.id.in_(employee_ids))
    employees = emp_query.order_by(Employee.id).all()

    brand_query = db.query(Brand).filter(Brand.status == "ACTIVE")
    if brand_ids:
        brand_query = brand_query.filter(Brand.id.in_(brand_ids))
    brands = brand_query.order_by(Brand.id).all()
    brand_map = {b.id: b for b in brands}

    processes = db.query(Process).filter(Process.is_active == True).all()  # noqa: E712
    process_map = {p.id: p for p in processes}

    bp_query = db.query(BrandProcess).filter(
        BrandProcess.is_active == True,  # noqa: E712
        BrandProcess.brand_id.in_(list(brand_map.keys()) or [-1]),
    )
    brand_processes = bp_query.all()

    rules = (
        db.query(WorkingRule)
        .filter(WorkingRule.is_active == True, WorkingRule.brand_id.in_(list(brand_map.keys()) or [-1]))  # noqa: E712
        .all()
    )
    rule_by_bp: Dict[Tuple[int, Optional[int]], WorkingRule] = {}
    for r in rules:
        rule_by_bp[(r.brand_id, r.process_id)] = r

    special_days = (
        db.query(SpecialOperatingDay)
        .filter(
            SpecialOperatingDay.override_date >= start_date,
            SpecialOperatingDay.override_date <= end_date,
        )
        .all()
    )
    special_by_bpd: Dict[Tuple[int, Optional[int], date], SpecialOperatingDay] = {
        (s.brand_id, s.process_id, s.override_date): s for s in special_days
    }

    holidays = (
        db.query(Holiday)
        .options(joinedload(Holiday.applicable_brands))
        .filter(Holiday.holiday_date >= start_date, Holiday.holiday_date <= end_date)
        .all()
    )
    company_holidays: Dict[date, Holiday] = {}
    brand_holidays: Dict[Tuple[int, date], Holiday] = {}
    for h in holidays:
        if h.scope == "COMPANY_WIDE":
            company_holidays[h.holiday_date] = h
        else:
            for b in h.applicable_brands:
                brand_holidays[(b.id, h.holiday_date)] = h

    all_active_employees = (
        db.query(Employee)
        .options(joinedload(Employee.preferences), joinedload(Employee.pod))
        .filter(Employee.employment_status == "ACTIVE")
        .all()
    )

    assignments = (
        db.query(EmployeeAssignment)
        .filter(
            EmployeeAssignment.status == "ACTIVE",
            EmployeeAssignment.start_date <= end_date,
        )
        .all()
    )
    valid_assignments = [
        a for a in assignments if a.end_date is None or a.end_date >= start_date
    ]

    leaves = (
        db.query(Leave)
        .filter(
            Leave.start_date <= end_date,
            Leave.end_date >= start_date,
            Leave.approval_status.in_(["APPROVED", "PENDING"]),
        )
        .all()
    )

    avails = (
        db.query(EmployeeAvailability)
        .filter(EmployeeAvailability.date >= start_date, EmployeeAvailability.date <= end_date)
        .all()
    )
    avail_map: Dict[Tuple[int, date], EmployeeAvailability] = {
        (av.employee_id, av.date): av for av in avails
    }

    return {
        "employees": employees,
        "all_active_employees": all_active_employees,
        "emp_map": {e.id: e for e in all_active_employees},
        "brands": brands,
        "brand_map": brand_map,
        "process_map": process_map,
        "brand_processes": brand_processes,
        "rule_by_bp": rule_by_bp,
        "special_by_bpd": special_by_bpd,
        "company_holidays": company_holidays,
        "brand_holidays": brand_holidays,
        "assignments": valid_assignments,
        "leaves": leaves,
        "avail_map": avail_map,
    }


def evaluate_brand_process_demand(
    ctx: Dict[str, Any], bp: BrandProcess, d: date
) -> Tuple[bool, int, str, bool]:
    """
    Returns (is_operating, min_staff_required, calendar_type, is_holiday_for_brand).
    """
    brand_id = bp.brand_id
    process_id = bp.process_id
    is_holiday = d in ctx["company_holidays"] or (brand_id, d) in ctx["brand_holidays"]
    weekday = WEEKDAYS[d.weekday()]

    # 1. Special operating day override
    sod = ctx["special_by_bpd"].get((brand_id, process_id, d)) or ctx["special_by_bpd"].get(
        (brand_id, None, d)
    )
    if sod is not None:
        return sod.is_operating, (sod.min_staff if sod.is_operating else 0), "SPECIAL_OVERRIDE", is_holiday

    # 2. Working rule lookup (process-specific -> brand-wide -> BrandProcess default)
    rule = ctx["rule_by_bp"].get((brand_id, process_id)) or ctx["rule_by_bp"].get((brand_id, None))
    cal_type = rule.calendar_type if rule else bp.calendar_type
    base_min = rule.min_staff_default if rule else bp.min_staff_required
    if rule and rule.day_min_staff_overrides and weekday in rule.day_min_staff_overrides:
        base_min = int(rule.day_min_staff_overrides[weekday])

    if cal_type == "365_DAYS":
        is_operating = True
    elif cal_type == "DAILY_EXCEPT_HOLIDAYS":
        is_operating = not is_holiday
    else:  # SUNDAYS_AND_HOLIDAYS_OFF
        is_operating = (weekday != "SUNDAY") and (not is_holiday)

    return is_operating, (base_min if is_operating else 0), cal_type, is_holiday


def evaluate_employee_day_status(
    ctx: Dict[str, Any], emp: Employee, d: date
) -> Dict[str, Any]:
    """
    Returns employee's baseline availability for date `d`:
    {
      "hard_blocked": bool,
      "block_status": "LEAVE" | "COMP_OFF" | "WEEKLY_OFF" | None,
      "reason": str,
      "pending_leave": bool,
      "is_weekly_off": bool,
    }
    """
    weekday = WEEKDAYS[d.weekday()]

    # Check approved leaves / comp-offs first
    pending_leave = False
    for lv in ctx["leaves"]:
        if lv.employee_id == emp.id and lv.start_date <= d <= lv.end_date:
            if lv.approval_status == "APPROVED":
                st = "COMP_OFF" if lv.leave_type == "COMP_OFF" else "LEAVE"
                return {
                    "hard_blocked": True,
                    "block_status": st,
                    "reason": f"Approved {lv.leave_type.replace('_', ' ').title()}: {lv.reason or 'Scheduled leave'}",
                    "pending_leave": False,
                    "is_weekly_off": False,
                }
            elif lv.approval_status == "PENDING":
                if lv.treat_pending_as_unavailable:
                    return {
                        "hard_blocked": True,
                        "block_status": "LEAVE",
                        "reason": f"Pending leave configured as unavailable: {lv.reason or ''}",
                        "pending_leave": True,
                        "is_weekly_off": False,
                    }
                pending_leave = True

    # Explicit availability override
    avail = ctx["avail_map"].get((emp.id, d))
    if avail:
        if avail.availability_status == "UNAVAILABLE":
            return {
                "hard_blocked": True,
                "block_status": "LEAVE",
                "reason": f"Marked Unavailable: {avail.reason or 'Availability override'}",
                "pending_leave": pending_leave,
                "is_weekly_off": False,
            }
        if avail.availability_status == "WEEKLY_OFF_OVERRIDE":
            return {
                "hard_blocked": True,
                "block_status": "WEEKLY_OFF",
                "reason": f"Weekly off override: {avail.reason or 'Scheduled off'}",
                "pending_leave": pending_leave,
                "is_weekly_off": True,
            }
        if avail.availability_status == "AVAILABLE":
            return {
                "hard_blocked": False,
                "block_status": None,
                "reason": avail.reason or "Explicitly available",
                "pending_leave": pending_leave,
                "is_weekly_off": False,
            }

    # Standard weekly off
    if emp.weekly_off_day == weekday:
        return {
            "hard_blocked": True,
            "block_status": "WEEKLY_OFF",
            "reason": f"Scheduled Weekly Off ({weekday.title()})",
            "pending_leave": pending_leave,
            "is_weekly_off": True,
        }

    return {
        "hard_blocked": False,
        "block_status": None,
        "reason": "Available",
        "pending_leave": pending_leave,
        "is_weekly_off": False,
    }


def find_backup_candidate(
    ctx: Dict[str, Any],
    d: date,
    brand_id: int,
    process_id: int,
    already_assigned_to_bp: Set[int],
    emp_brands_today: Dict[int, Set[int]],
    emp_day_info: Dict[Tuple[int, date], Dict[str, Any]],
) -> Optional[Employee]:
    """
    Finds the best eligible backup employee who is available on date `d`,
    preferably in the same pod or already cross-trained on the same process.
    """
    # 1. Check employees assigned to the same brand (different process) first
    same_brand_emp_ids = {
        a.employee_id for a in ctx["assignments"] if a.brand_id == brand_id
    }
    # 2. Check employees trained on the same process across any brand
    same_proc_emp_ids = {
        a.employee_id for a in ctx["assignments"] if a.process_id == process_id
    }

    candidates = []
    for emp in ctx["all_active_employees"]:
        if emp.id in already_assigned_to_bp:
            continue
        info = emp_day_info.get((emp.id, d)) or evaluate_employee_day_status(ctx, emp, d)
        if info["hard_blocked"]:
            continue
        current_brands = emp_brands_today.get(emp.id, set())
        if brand_id not in current_brands and len(current_brands) >= emp.max_brands_per_day:
            continue

        tier = 3
        if emp.id in same_brand_emp_ids:
            tier = 0
        elif emp.id in same_proc_emp_ids:
            tier = 1
        elif len(current_brands) == 0:
            tier = 2

        if tier <= 2:
            candidates.append((tier, len(current_brands), emp.id, emp))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1], x[2]))
    return candidates[0][3]


def simulate_roster(
    db: Session,
    year: int,
    month: int,
    plan_strategy: str = "BALANCED",
    pod_id: Optional[int] = None,
    brand_ids: Optional[List[int]] = None,
    employee_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Runs deterministic constraint-based scheduling in memory and returns full
    assignments, conflicts, metrics, and daily coverage summary.
    """
    dates = get_month_dates(year, month)
    start_date, end_date = dates[0], dates[-1]
    ctx = build_scheduling_context(
        db, start_date, end_date, pod_id=pod_id, brand_ids=brand_ids, employee_ids=employee_ids
    )

    employees: List[Employee] = ctx["employees"]
    emp_ids_in_scope = {e.id for e in employees}

    # Pre-index eligible assignments by (brand_id, process_id)
    eligible_by_bp: Dict[Tuple[int, int], List[EmployeeAssignment]] = defaultdict(list)
    assignments_by_emp: Dict[int, List[EmployeeAssignment]] = defaultdict(list)
    for a in ctx["assignments"]:
        if a.employee_id in emp_ids_in_scope and a.brand_id in ctx["brand_map"]:
            eligible_by_bp[(a.brand_id, a.process_id)].append(a)
            assignments_by_emp[a.employee_id].append(a)

    # Precompute employee day availability
    emp_day_info: Dict[Tuple[int, date], Dict[str, Any]] = {}
    for emp in ctx["all_active_employees"]:
        for d in dates:
            emp_day_info[(emp.id, d)] = evaluate_employee_day_status(ctx, emp, d)

    # Tracking counters across the month
    emp_work_days_count: Dict[int, int] = defaultdict(int)
    emp_sunday_work_count: Dict[int, int] = defaultdict(int)
    emp_consecutive_days: Dict[int, int] = defaultdict(int)
    emp_weekly_off_days_count: Dict[int, int] = defaultdict(int)

    generated_assignments: List[Dict[str, Any]] = []
    generated_conflicts: List[Dict[str, Any]] = []
    daily_coverage: List[Dict[str, Any]] = []

    total_required_slots = 0
    filled_slots = 0

    for d in dates:
        weekday = WEEKDAYS[d.weekday()]
        # Gather demands for date d
        demands = []
        for bp in ctx["brand_processes"]:
            is_op, min_staff, cal_type, is_hol = evaluate_brand_process_demand(ctx, bp, d)
            if not is_op or min_staff <= 0:
                continue
            elig = [
                a
                for a in eligible_by_bp.get((bp.brand_id, bp.process_id), [])
                if a.start_date <= d and (a.end_date is None or a.end_date >= d)
            ]
            # Scarcity count = available eligible employees
            avail_count = sum(
                1 for a in elig if not emp_day_info[(a.employee_id, d)]["hard_blocked"]
            )
            demands.append((avail_count, -min_staff, bp.brand_id, bp.process_id, bp, min_staff, cal_type, elig))

        # Most Constrained Variable first
        demands.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

        emp_brands_today: Dict[int, Set[int]] = defaultdict(set)
        emp_bps_today: Dict[int, Set[Tuple[int, int]]] = defaultdict(set)
        day_required = 0
        day_filled = 0

        for _, _, brand_id, process_id, bp, min_staff, cal_type, elig in demands:
            total_required_slots += min_staff
            day_required += min_staff

            brand = ctx["brand_map"][brand_id]
            proc = ctx["process_map"][process_id]

            # Check if brand-process has zero configured eligible employees
            if not elig:
                backup = find_backup_candidate(
                    ctx, d, brand_id, process_id, set(), emp_brands_today, emp_day_info
                )
                generated_conflicts.append(
                    {
                        "conflict_date": d,
                        "employee_id": None,
                        "brand_id": brand_id,
                        "process_id": process_id,
                        "conflict_type": "UNASSIGNED_PROCESS_REQUIREMENT",
                        "is_mandatory": True,
                        "severity": "CRITICAL",
                        "explanation": f"{brand.name} ({proc.process_code}) requires {min_staff} staff on {d} ({cal_type}), but has 0 assigned employees.",
                        "suggested_resolution": (
                            f"Assign {backup.full_name} ({backup.employee_code}) as backup."
                            if backup
                            else f"Allocate an employee to {brand.name} - {proc.name}."
                        ),
                        "suggested_replacement_employee_id": backup.id if backup else None,
                    }
                )
                continue

            # Candidate filtering & ranking
            scored_candidates = []
            blocked_reasons = []
            for a in elig:
                emp = ctx["emp_map"][a.employee_id]
                info = emp_day_info[(emp.id, d)]
                if info["hard_blocked"]:
                    blocked_reasons.append((emp, info["reason"], info["block_status"]))
                    continue

                current_brands = emp_brands_today[emp.id]
                if brand_id not in current_brands and len(current_brands) >= emp.max_brands_per_day:
                    blocked_reasons.append(
                        (emp, f"Reached max {emp.max_brands_per_day} brands/day limit", "OVERLOAD")
                    )
                    continue

                already_on_brand = 0 if brand_id in current_brands else 1
                role_rank = ROLE_PRIORITY.get(a.assignment_role, 2)

                # Preference scoring
                pref = emp.preferences
                pref_penalty = 0
                if pref:
                    if pref.preferred_working_days and weekday not in pref.preferred_working_days:
                        pref_penalty += 2
                    if pref.avoid_holiday_work and (d in ctx["company_holidays"] or (brand_id, d) in ctx["brand_holidays"]):
                        pref_penalty += 3
                    if emp_consecutive_days[emp.id] >= pref.max_consecutive_work_days:
                        pref_penalty += 4
                if info["pending_leave"]:
                    pref_penalty += 5

                if plan_strategy == "PREFERENCE_FIRST":
                    score_key = (
                        pref_penalty,
                        role_rank,
                        already_on_brand,
                        emp_work_days_count[emp.id],
                        emp.id,
                    )
                else:  # BALANCED
                    sunday_penalty = emp_sunday_work_count[emp.id] if weekday == "SUNDAY" else 0
                    score_key = (
                        already_on_brand,
                        role_rank,
                        emp_work_days_count[emp.id] + sunday_penalty * 2,
                        pref_penalty,
                        emp.id,
                    )
                scored_candidates.append((score_key, emp, a, pref_penalty, info))

            scored_candidates.sort(key=lambda x: x[0])
            chosen = scored_candidates[:min_staff]

            assigned_emp_ids: Set[int] = set()
            for _, emp, a, pref_penalty, info in chosen:
                assigned_emp_ids.add(emp.id)
                emp_brands_today[emp.id].add(brand_id)
                emp_bps_today[emp.id].add((brand_id, process_id))
                filled_slots += 1
                day_filled += 1

                generated_assignments.append(
                    {
                        "roster_date": d,
                        "employee_id": emp.id,
                        "brand_id": brand_id,
                        "process_id": process_id,
                        "status": "WORKING",
                        "is_manual_override": False,
                        "notes": f"{a.assignment_role} coverage ({cal_type})",
                    }
                )

                # Soft preference checks
                pref = emp.preferences
                if pref and emp_consecutive_days[emp.id] >= pref.max_consecutive_work_days:
                    generated_conflicts.append(
                        {
                            "conflict_date": d,
                            "employee_id": emp.id,
                            "brand_id": brand_id,
                            "process_id": process_id,
                            "conflict_type": "PREFERENCE_VIOLATION",
                            "is_mandatory": False,
                            "severity": "LOW",
                            "explanation": f"{emp.full_name} scheduled for >{pref.max_consecutive_work_days} consecutive days.",
                            "suggested_resolution": "Rotate weekly off or assign secondary backup to preserve rest preference.",
                            "suggested_replacement_employee_id": None,
                        }
                    )
                if info["pending_leave"]:
                    generated_conflicts.append(
                        {
                            "conflict_date": d,
                            "employee_id": emp.id,
                            "brand_id": brand_id,
                            "process_id": process_id,
                            "conflict_type": "PREFERENCE_VIOLATION",
                            "is_mandatory": False,
                            "severity": "MEDIUM",
                            "explanation": f"{emp.full_name} has a PENDING leave request covering {d}.",
                            "suggested_resolution": "Review and approve/reject pending leave request before publishing.",
                            "suggested_replacement_employee_id": None,
                        }
                    )

            # Insufficient coverage conflict generation
            if len(chosen) < min_staff:
                shortfall = min_staff - len(chosen)
                primary_blocked = blocked_reasons[0] if blocked_reasons else None
                blocked_emp = primary_blocked[0] if primary_blocked else None
                reason_text = primary_blocked[1] if primary_blocked else "No eligible active employees available"

                backup = find_backup_candidate(
                    ctx, d, brand_id, process_id, assigned_emp_ids, emp_brands_today, emp_day_info
                )
                conflict_type = "NO_AVAILABLE_EMPLOYEE" if len(chosen) == 0 else "INSUFFICIENT_STAFFING"
                severity = "CRITICAL" if len(chosen) == 0 else "HIGH"
                suggestion = (
                    f"Reassign {backup.full_name} ({backup.employee_code}) to cover {brand.name} - {proc.process_code} on {d}."
                    if backup
                    else f"No eligible backup employee available on {d}; consider hiring/cross-training or approving overtime override."
                )

                generated_conflicts.append(
                    {
                        "conflict_date": d,
                        "employee_id": blocked_emp.id if blocked_emp else None,
                        "brand_id": brand_id,
                        "process_id": process_id,
                        "conflict_type": conflict_type,
                        "is_mandatory": True,
                        "severity": severity,
                        "explanation": (
                            f"{brand.name} ({proc.process_code}) needs {min_staff} staff on {d} ({cal_type}), "
                            f"but only {len(chosen)} assigned (short by {shortfall}). "
                            + (f"Blocked employee: {blocked_emp.full_name} — {reason_text}." if blocked_emp else reason_text)
                        ),
                        "suggested_resolution": suggestion,
                        "suggested_replacement_employee_id": backup.id if backup else None,
                    }
                )

        # Assign non-working status rows & update workload tracking for every employee in scope
        for emp in employees:
            worked_today = len(emp_bps_today[emp.id]) > 0
            if worked_today:
                emp_work_days_count[emp.id] += 1
                emp_consecutive_days[emp.id] += 1
                if weekday == "SUNDAY":
                    emp_sunday_work_count[emp.id] += 1
            else:
                emp_consecutive_days[emp.id] = 0
                info = emp_day_info[(emp.id, d)]
                if info["block_status"] in ("LEAVE", "COMP_OFF", "WEEKLY_OFF"):
                    status = info["block_status"]
                    note = info["reason"]
                    if status == "WEEKLY_OFF":
                        emp_weekly_off_days_count[emp.id] += 1
                else:
                    # Check if any of the employee's brands had a holiday today
                    emp_brand_ids = {a.brand_id for a in assignments_by_emp.get(emp.id, [])}
                    is_holiday_for_emp = (d in ctx["company_holidays"]) or any(
                        (bid, d) in ctx["brand_holidays"] for bid in emp_brand_ids
                    )
                    if is_holiday_for_emp:
                        status = "HOLIDAY"
                        hol = ctx["company_holidays"].get(d)
                        note = hol.name if hol else "Brand Public Holiday"
                    else:
                        status = "UNASSIGNED"
                        note = "Available / Standby (no operating brand demand)"

                generated_assignments.append(
                    {
                        "roster_date": d,
                        "employee_id": emp.id,
                        "brand_id": None,
                        "process_id": None,
                        "status": status,
                        "is_manual_override": False,
                        "notes": note,
                    }
                )

        daily_coverage.append(
            {
                "date": d.isoformat(),
                "required_slots": day_required,
                "filled_slots": day_filled,
                "coverage_pct": round((day_filled / day_required * 100) if day_required > 0 else 100.0, 1),
            }
        )

    # Detect MULTI_BRAND_UNAVAILABILITY conflicts when an unavailable employee causes >= 2 brand/process gaps
    gaps_by_emp_date: Dict[Tuple[int, date], List[Dict[str, Any]]] = defaultdict(list)
    for c in generated_conflicts:
        if c["is_mandatory"] and c["employee_id"] is not None:
            gaps_by_emp_date[(c["employee_id"], c["conflict_date"])].append(c)

    for (eid, cdate), items in gaps_by_emp_date.items():
        distinct_brands = {x["brand_id"] for x in items if x["brand_id"]}
        if len(distinct_brands) >= 2 or len(items) >= 2:
            emp = ctx["emp_map"][eid]
            generated_conflicts.append(
                {
                    "conflict_date": cdate,
                    "employee_id": eid,
                    "brand_id": items[0]["brand_id"],
                    "process_id": items[0]["process_id"],
                    "conflict_type": "MULTI_BRAND_UNAVAILABILITY",
                    "is_mandatory": True,
                    "severity": "CRITICAL",
                    "explanation": f"Unavailability of {emp.full_name} on {cdate} impacts {len(items)} brand/process requirements.",
                    "suggested_resolution": "Assign cross-trained backups across affected brand-processes or rebalance pod workload.",
                    "suggested_replacement_employee_id": None,
                }
            )

    coverage_pct = round((filled_slots / total_required_slots * 100) if total_required_slots > 0 else 100.0, 2)
    mandatory_count = sum(1 for c in generated_conflicts if c["is_mandatory"])
    pref_count = sum(1 for c in generated_conflicts if not c["is_mandatory"])

    work_counts = [emp_work_days_count[e.id] for e in employees] or [0]
    wo_counts = [emp_weekly_off_days_count[e.id] for e in employees] or [0]
    workload_spread = max(work_counts) - min(work_counts)

    return {
        "month": month,
        "year": year,
        "plan_strategy": plan_strategy,
        "coverage_percentage": coverage_pct,
        "total_required_slots": total_required_slots,
        "filled_slots": filled_slots,
        "unfilled_slots": max(0, total_required_slots - filled_slots),
        "mandatory_conflicts_count": mandatory_count,
        "preference_violations_count": pref_count,
        "is_fully_valid": mandatory_count == 0,
        "workload_spread": workload_spread,
        "avg_work_days": round(sum(work_counts) / len(work_counts), 1),
        "avg_weekly_off_days": round(sum(wo_counts) / len(wo_counts), 1),
        "daily_coverage": daily_coverage,
        "assignments": generated_assignments,
        "conflicts": generated_conflicts,
    }


def generate_and_save_roster(
    db: Session,
    year: int,
    month: int,
    name: Optional[str] = None,
    plan_strategy: str = "BALANCED",
    pod_id: Optional[int] = None,
    brand_ids: Optional[List[int]] = None,
    employee_ids: Optional[List[int]] = None,
    user_id: Optional[int] = None,
) -> Roster:
    sim = simulate_roster(
        db,
        year=year,
        month=month,
        plan_strategy=plan_strategy,
        pod_id=pod_id,
        brand_ids=brand_ids,
        employee_ids=employee_ids,
    )

    month_name = calendar.month_name[month]
    roster_name = name or f"{month_name} {year} Operations Roster ({plan_strategy.replace('_', ' ').title()})"

    roster = Roster(
        name=roster_name,
        month=month,
        year=year,
        plan_strategy=plan_strategy,
        status="DRAFT",
        pod_id=pod_id,
        coverage_percentage=sim["coverage_percentage"],
        total_required_slots=sim["total_required_slots"],
        filled_slots=sim["filled_slots"],
        mandatory_conflicts_count=sim["mandatory_conflicts_count"],
        preference_violations_count=sim["preference_violations_count"],
        generated_by_id=user_id,
    )
    db.add(roster)
    db.flush()

    for a in sim["assignments"]:
        db.add(RosterAssignment(roster_id=roster.id, **a))

    for c in sim["conflicts"]:
        db.add(SchedulingConflict(roster_id=roster.id, **c))

    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="GENERATED",
            description=(
                f"Generated {roster_name} with {sim['coverage_percentage']}% coverage "
                f"({sim['mandatory_conflicts_count']} mandatory conflicts, {sim['preference_violations_count']} preference alerts)."
            ),
            changed_by_id=user_id,
            new_state_json={
                "coverage_percentage": sim["coverage_percentage"],
                "mandatory_conflicts": sim["mandatory_conflicts_count"],
                "preference_violations": sim["preference_violations_count"],
            },
        )
    )

    if sim["mandatory_conflicts_count"] > 0:
        create_notification(
            db,
            category="CONFLICT",
            title=f"Roster Conflicts Detected ({month_name} {year})",
            message=f"{roster.name} generated with {sim['mandatory_conflicts_count']} mandatory conflict(s) requiring attention.",
            target_role="OPERATIONS_MANAGER",
            entity_type="Roster",
            entity_id=roster.id,
        )

    db.commit()
    db.refresh(roster)
    return roster
