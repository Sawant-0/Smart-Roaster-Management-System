"""
Conflict Detection & Roster Validation Engine.

Validates an existing saved Roster against current database rules, leaves,
weekly offs, holidays, availability overrides, employee assignments, and
soft preferences without altering unaffected roster entries.
"""
from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Set, Tuple
from sqlalchemy.orm import Session

from app.models import (
    EmployeeAssignment,
    Roster,
    RosterAssignment,
    SchedulingConflict,
)
from app.services.scheduler import (
    WEEKDAYS,
    build_scheduling_context,
    evaluate_brand_process_demand,
    evaluate_employee_day_status,
    find_backup_candidate,
    get_month_dates,
)


def validate_roster(db: Session, roster: Roster, clear_open_conflicts: bool = True) -> Dict[str, Any]:
    dates = get_month_dates(roster.year, roster.month)
    start_date, end_date = dates[0], dates[-1]

    ctx = build_scheduling_context(db, start_date, end_date, pod_id=roster.pod_id)
    existing_entries = (
        db.query(RosterAssignment)
        .filter(RosterAssignment.roster_id == roster.id)
        .all()
    )

    # Index active eligible (employee, brand, process) pairs
    eligible_emp_bp: Set[Tuple[int, int, int]] = {
        (a.employee_id, a.brand_id, a.process_id) for a in ctx["assignments"]
    }
    emp_day_info: Dict[Tuple[int, date], Dict[str, Any]] = {}
    for emp in ctx["all_active_employees"]:
        for d in dates:
            emp_day_info[(emp.id, d)] = evaluate_employee_day_status(ctx, emp, d)

    # Group roster entries by date
    working_by_date_bp: Dict[Tuple[date, int, int], List[RosterAssignment]] = defaultdict(list)
    working_by_emp_date: Dict[Tuple[int, date], List[RosterAssignment]] = defaultdict(list)
    all_by_emp_date: Dict[Tuple[int, date], List[RosterAssignment]] = defaultdict(list)

    for ra in existing_entries:
        all_by_emp_date[(ra.employee_id, ra.roster_date)].append(ra)
        if ra.status == "WORKING" and ra.brand_id and ra.process_id:
            working_by_date_bp[(ra.roster_date, ra.brand_id, ra.process_id)].append(ra)
            working_by_emp_date[(ra.employee_id, ra.roster_date)].append(ra)

    detected_conflicts: List[Dict[str, Any]] = []
    total_required_slots = 0
    filled_slots = 0

    # Track employee brands per date for backup search & overlap checks
    emp_brands_by_date: Dict[date, Dict[int, Set[int]]] = defaultdict(lambda: defaultdict(set))
    for (eid, d), items in working_by_emp_date.items():
        for it in items:
            if it.brand_id:
                emp_brands_by_date[d][eid].add(it.brand_id)

    # 1. Check employee-level violations (leave, weekly off, overlapping/ineligible assignments, preferences)
    for (eid, d), items in working_by_emp_date.items():
        emp = ctx["emp_map"].get(eid)
        if not emp:
            continue
        info = emp_day_info.get((eid, d)) or evaluate_employee_day_status(ctx, emp, d)

        if info["hard_blocked"]:
            ctype = "ASSIGNED_ON_WEEKLY_OFF" if info["is_weekly_off"] else "ASSIGNED_ON_LEAVE"
            first_item = items[0]
            detected_conflicts.append(
                {
                    "conflict_date": d,
                    "employee_id": eid,
                    "brand_id": first_item.brand_id,
                    "process_id": first_item.process_id,
                    "conflict_type": ctype,
                    "is_mandatory": True,
                    "severity": "CRITICAL",
                    "explanation": f"{emp.full_name} is scheduled WORKING on {d}, but has {info['reason']}.",
                    "suggested_resolution": "Remove shift or replace with an available backup employee.",
                    "suggested_replacement_employee_id": None,
                }
            )

        distinct_brands = {it.brand_id for it in items if it.brand_id}
        if len(distinct_brands) > emp.max_brands_per_day:
            detected_conflicts.append(
                {
                    "conflict_date": d,
                    "employee_id": eid,
                    "brand_id": items[0].brand_id,
                    "process_id": items[0].process_id,
                    "conflict_type": "OVERLAPPING_ASSIGNMENT",
                    "is_mandatory": True,
                    "severity": "HIGH",
                    "explanation": f"{emp.full_name} is assigned to {len(distinct_brands)} brands on {d}, exceeding max {emp.max_brands_per_day} brands/day.",
                    "suggested_resolution": "Reassign one brand-process slot to a secondary or backup employee.",
                    "suggested_replacement_employee_id": None,
                }
            )

        # Duplicate (brand, process) on same day
        seen_bp = set()
        for it in items:
            bp_key = (it.brand_id, it.process_id)
            if bp_key in seen_bp:
                detected_conflicts.append(
                    {
                        "conflict_date": d,
                        "employee_id": eid,
                        "brand_id": it.brand_id,
                        "process_id": it.process_id,
                        "conflict_type": "OVERLAPPING_ASSIGNMENT",
                        "is_mandatory": True,
                        "severity": "HIGH",
                        "explanation": f"{emp.full_name} has duplicate entries for the same brand & process on {d}.",
                        "suggested_resolution": "Remove duplicate roster entry.",
                        "suggested_replacement_employee_id": None,
                    }
                )
            seen_bp.add(bp_key)

            if (eid, it.brand_id, it.process_id) not in eligible_emp_bp and not it.is_manual_override:
                detected_conflicts.append(
                    {
                        "conflict_date": d,
                        "employee_id": eid,
                        "brand_id": it.brand_id,
                        "process_id": it.process_id,
                        "conflict_type": "WORKING_RULE_VIOLATION",
                        "is_mandatory": True,
                        "severity": "HIGH",
                        "explanation": f"{emp.full_name} is not assigned/eligible for this brand-process on {d}.",
                        "suggested_resolution": "Create an active assignment or replace with an eligible employee.",
                        "suggested_replacement_employee_id": None,
                    }
                )

    # 2. Check brand-process coverage & operating calendar compliance per date
    for d in dates:
        for bp in ctx["brand_processes"]:
            is_op, min_staff, cal_type, is_hol = evaluate_brand_process_demand(ctx, bp, d)
            assigned_items = working_by_date_bp.get((d, bp.brand_id, bp.process_id), [])
            brand = ctx["brand_map"][bp.brand_id]
            proc = ctx["process_map"][bp.process_id]

            if not is_op:
                if assigned_items:
                    for it in assigned_items:
                        emp = ctx["emp_map"].get(it.employee_id)
                        detected_conflicts.append(
                            {
                                "conflict_date": d,
                                "employee_id": it.employee_id,
                                "brand_id": bp.brand_id,
                                "process_id": bp.process_id,
                                "conflict_type": "WORKING_RULE_VIOLATION",
                                "is_mandatory": True,
                                "severity": "MEDIUM",
                                "explanation": (
                                    f"{emp.full_name if emp else 'Employee'} scheduled on {d} for {brand.name} ({proc.process_code}), "
                                    f"which does not operate on this date ({cal_type})."
                                ),
                                "suggested_resolution": "Mark employee as Holiday/Weekly Off or reassign to an operating brand.",
                                "suggested_replacement_employee_id": None,
                            }
                        )
                continue

            total_required_slots += min_staff
            valid_working = [
                it
                for it in assigned_items
                if not (emp_day_info.get((it.employee_id, d)) or {}).get("hard_blocked", False)
            ]
            effective_count = min(len(valid_working), min_staff)
            filled_slots += effective_count

            if len(valid_working) < min_staff:
                shortfall = min_staff - len(valid_working)
                assigned_emp_ids = {it.employee_id for it in valid_working}
                backup = find_backup_candidate(
                    ctx,
                    d,
                    bp.brand_id,
                    bp.process_id,
                    assigned_emp_ids,
                    emp_brands_by_date[d],
                    emp_day_info,
                )

                elig_for_bp = [
                    a for a in ctx["assignments"] if a.brand_id == bp.brand_id and a.process_id == bp.process_id
                ]
                blocked_emp_id = None
                reason_detail = "No active employees configured for this brand-process."
                if elig_for_bp:
                    for a in elig_for_bp:
                        info = emp_day_info.get((a.employee_id, d), {})
                        if info.get("hard_blocked"):
                            blocked_emp_id = a.employee_id
                            emp = ctx["emp_map"].get(a.employee_id)
                            reason_detail = f"{emp.full_name if emp else 'Assigned employee'} — {info.get('reason')}."
                            break
                    else:
                        reason_detail = "Eligible employees are at capacity or unassigned."

                ctype = (
                    "UNASSIGNED_PROCESS_REQUIREMENT"
                    if not elig_for_bp
                    else ("NO_AVAILABLE_EMPLOYEE" if len(valid_working) == 0 else "INSUFFICIENT_STAFFING")
                )
                sev = "CRITICAL" if len(valid_working) == 0 else "HIGH"
                suggestion = (
                    f"Assign {backup.full_name} ({backup.employee_code}) to cover {brand.name} ({proc.process_code}) on {d}."
                    if backup
                    else f"No available backup found for {brand.name} ({proc.process_code}) on {d}; requires manual staffing adjustment."
                )
                detected_conflicts.append(
                    {
                        "conflict_date": d,
                        "employee_id": blocked_emp_id,
                        "brand_id": bp.brand_id,
                        "process_id": bp.process_id,
                        "conflict_type": ctype,
                        "is_mandatory": True,
                        "severity": sev,
                        "explanation": (
                            f"{brand.name} ({proc.process_code}) requires {min_staff} staff on {d}, "
                            f"covered by {len(valid_working)} (gap: {shortfall}). {reason_detail}"
                        ),
                        "suggested_resolution": suggestion,
                        "suggested_replacement_employee_id": backup.id if backup else None,
                    }
                )

    # 3. Multi-brand impact aggregation
    gaps_by_emp_date: Dict[Tuple[int, date], List[Dict[str, Any]]] = defaultdict(list)
    for c in detected_conflicts:
        if c["is_mandatory"] and c["employee_id"] and c["conflict_type"] in ("NO_AVAILABLE_EMPLOYEE", "INSUFFICIENT_STAFFING"):
            gaps_by_emp_date[(c["employee_id"], c["conflict_date"])].append(c)

    for (eid, cdate), items in gaps_by_emp_date.items():
        if len({x["brand_id"] for x in items}) >= 2 or len(items) >= 2:
            emp = ctx["emp_map"].get(eid)
            detected_conflicts.append(
                {
                    "conflict_date": cdate,
                    "employee_id": eid,
                    "brand_id": items[0]["brand_id"],
                    "process_id": items[0]["process_id"],
                    "conflict_type": "MULTI_BRAND_UNAVAILABILITY",
                    "is_mandatory": True,
                    "severity": "CRITICAL",
                    "explanation": f"{emp.full_name if emp else 'Employee'} unavailability on {cdate} affects {len(items)} brand/process slots.",
                    "suggested_resolution": "Rebalance pod backups or run partial regeneration for affected dates.",
                    "suggested_replacement_employee_id": None,
                }
            )

    # 4. Soft preferences (consecutive work days & pending leave)
    for emp in ctx["employees"]:
        consec = 0
        max_consec = emp.preferences.max_consecutive_work_days if emp.preferences else 6
        for d in dates:
            if (emp.id, d) in working_by_emp_date:
                consec += 1
                if consec > max_consec:
                    first = working_by_emp_date[(emp.id, d)][0]
                    detected_conflicts.append(
                        {
                            "conflict_date": d,
                            "employee_id": emp.id,
                            "brand_id": first.brand_id,
                            "process_id": first.process_id,
                            "conflict_type": "PREFERENCE_VIOLATION",
                            "is_mandatory": False,
                            "severity": "LOW",
                            "explanation": f"{emp.full_name} works {consec} consecutive days (preferred max {max_consec}).",
                            "suggested_resolution": "Rotate weekly off or assign backup for rest compliance.",
                            "suggested_replacement_employee_id": None,
                        }
                    )
                info = emp_day_info.get((emp.id, d), {})
                if info.get("pending_leave"):
                    first = working_by_emp_date[(emp.id, d)][0]
                    detected_conflicts.append(
                        {
                            "conflict_date": d,
                            "employee_id": emp.id,
                            "brand_id": first.brand_id,
                            "process_id": first.process_id,
                            "conflict_type": "PREFERENCE_VIOLATION",
                            "is_mandatory": False,
                            "severity": "MEDIUM",
                            "explanation": f"{emp.full_name} has a PENDING leave request on {d}.",
                            "suggested_resolution": "Approve or reject pending leave request.",
                            "suggested_replacement_employee_id": None,
                        }
                    )
            else:
                consec = 0

    if clear_open_conflicts:
        db.query(SchedulingConflict).filter(
            SchedulingConflict.roster_id == roster.id,
            SchedulingConflict.resolution_status == "OPEN",
        ).delete(synchronize_session=False)

    for c in detected_conflicts:
        db.add(SchedulingConflict(roster_id=roster.id, **c))

    coverage_pct = round((filled_slots / total_required_slots * 100) if total_required_slots > 0 else 100.0, 2)
    mandatory_cnt = sum(1 for c in detected_conflicts if c["is_mandatory"])
    pref_cnt = sum(1 for c in detected_conflicts if not c["is_mandatory"])

    roster.total_required_slots = total_required_slots
    roster.filled_slots = filled_slots
    roster.coverage_percentage = coverage_pct
    roster.mandatory_conflicts_count = mandatory_cnt
    roster.preference_violations_count = pref_cnt
    db.flush()

    return {
        "coverage_percentage": coverage_pct,
        "total_required_slots": total_required_slots,
        "filled_slots": filled_slots,
        "mandatory_conflicts_count": mandatory_cnt,
        "preference_violations_count": pref_cnt,
        "conflicts": detected_conflicts,
    }
