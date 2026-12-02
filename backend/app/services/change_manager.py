"""
Manual Roster Editing & Partial Regeneration Service.

Supports:
1. Dry-run validation preview for manual roster edits before saving.
2. Persisting confirmed manual edits with RosterHistory audit trail & full revalidation.
3. Partial regeneration for a specific date range / employees / brands while
   preserving all unaffected roster assignments.
"""
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session

from app.models import (
    Brand,
    Employee,
    Process,
    Roster,
    RosterAssignment,
    RosterHistory,
)
from app.services.conflict_detector import validate_roster
from app.services.notification_service import create_notification
from app.services.scheduler import (
    ROLE_PRIORITY,
    WEEKDAYS,
    build_scheduling_context,
    evaluate_brand_process_demand,
    evaluate_employee_day_status,
)


def preview_or_apply_manual_edit(
    db: Session,
    roster: Roster,
    roster_date: date,
    employee_id: int,
    status: str,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    replace_assignment_id: Optional[int] = None,
    notes: Optional[str] = None,
    confirm_save: bool = False,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise ValueError("Employee not found")

    ctx = build_scheduling_context(db, roster_date, roster_date)
    emp_info = evaluate_employee_day_status(ctx, emp, roster_date)

    existing_emp_rows = (
        db.query(RosterAssignment)
        .filter(
            RosterAssignment.roster_id == roster.id,
            RosterAssignment.roster_date == roster_date,
            RosterAssignment.employee_id == employee_id,
        )
        .all()
    )

    warnings: List[Dict[str, Any]] = []
    affected_brands: List[str] = []

    if status == "WORKING":
        if not brand_id or not process_id:
            raise ValueError("brand_id and process_id are required when status is WORKING")
        brand = db.query(Brand).filter(Brand.id == brand_id).first()
        proc = db.query(Process).filter(Process.id == process_id).first()
        if not brand or not proc:
            raise ValueError("Invalid brand_id or process_id")
        affected_brands.append(brand.name)

        if emp_info["hard_blocked"]:
            warnings.append(
                {
                    "severity": "CRITICAL",
                    "type": "ASSIGNED_ON_WEEKLY_OFF" if emp_info["is_weekly_off"] else "ASSIGNED_ON_LEAVE",
                    "message": f"{emp.full_name} has {emp_info['reason']} on {roster_date}.",
                }
            )

        # Check operating calendar
        matching_bp = [
            bp for bp in ctx["brand_processes"] if bp.brand_id == brand_id and bp.process_id == process_id
        ]
        if matching_bp:
            is_op, min_staff, cal_type, _ = evaluate_brand_process_demand(ctx, matching_bp[0], roster_date)
            if not is_op:
                warnings.append(
                    {
                        "severity": "MEDIUM",
                        "type": "WORKING_RULE_VIOLATION",
                        "message": f"{brand.name} ({proc.process_code}) does not normally operate on {roster_date} ({cal_type}).",
                    }
                )

        # Check overlapping brand count
        current_brands = {r.brand_id for r in existing_emp_rows if r.status == "WORKING" and r.brand_id}
        if brand_id not in current_brands and len(current_brands) >= emp.max_brands_per_day:
            warnings.append(
                {
                    "severity": "HIGH",
                    "type": "OVERLAPPING_ASSIGNMENT",
                    "message": f"{emp.full_name} already works on {len(current_brands)} brand(s) on {roster_date} (limit: {emp.max_brands_per_day}).",
                }
            )
    else:
        # Moving employee off WORKING status: identify which brands lose coverage!
        working_brands = {r.brand_id for r in existing_emp_rows if r.status == "WORKING" and r.brand_id}
        for bid in working_brands:
            b = db.query(Brand).filter(Brand.id == bid).first()
            if b:
                affected_brands.append(b.name)
                warnings.append(
                    {
                        "severity": "HIGH",
                        "type": "COVERAGE_IMPACT",
                        "message": f"Changing {emp.full_name} to {status} removes coverage from {b.name} on {roster_date}.",
                    }
                )

    if not confirm_save:
        return {
            "preview_only": True,
            "is_clean": len(warnings) == 0,
            "warnings": warnings,
            "affected_brands": affected_brands,
        }

    previous_snapshot = [
        {"id": r.id, "status": r.status, "brand_id": r.brand_id, "process_id": r.process_id}
        for r in existing_emp_rows
    ]

    if replace_assignment_id:
        target = db.query(RosterAssignment).filter(
            RosterAssignment.id == replace_assignment_id,
            RosterAssignment.roster_id == roster.id,
        ).first()
        if target:
            target.employee_id = employee_id
            target.status = status
            target.brand_id = brand_id if status == "WORKING" else None
            target.process_id = process_id if status == "WORKING" else None
            target.is_manual_override = True
            target.notes = notes or "Manual assignment replacement"
    elif status == "WORKING":
        # Remove any non-working placeholder row on that date for this employee
        for r in existing_emp_rows:
            if r.status != "WORKING":
                db.delete(r)
        # Avoid duplicate same brand-process row
        dup = next(
            (r for r in existing_emp_rows if r.status == "WORKING" and r.brand_id == brand_id and r.process_id == process_id),
            None,
        )
        if dup:
            dup.is_manual_override = True
            dup.notes = notes or "Manual update"
        else:
            db.add(
                RosterAssignment(
                    roster_id=roster.id,
                    roster_date=roster_date,
                    employee_id=employee_id,
                    brand_id=brand_id,
                    process_id=process_id,
                    status="WORKING",
                    is_manual_override=True,
                    notes=notes or "Manual roster edit",
                )
            )
    else:
        for r in existing_emp_rows:
            db.delete(r)
        db.add(
            RosterAssignment(
                roster_id=roster.id,
                roster_date=roster_date,
                employee_id=employee_id,
                brand_id=None,
                process_id=None,
                status=status,
                is_manual_override=True,
                notes=notes or f"Manual status update to {status}",
            )
        )

    db.flush()
    validation = validate_roster(db, roster, clear_open_conflicts=True)

    if roster.status == "PUBLISHED":
        roster.status = "REVISED"

    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="MANUAL_EDIT",
            description=f"Manually updated {emp.full_name} on {roster_date} to {status}"
            + (f" (Brand #{brand_id}, Process #{process_id})" if status == "WORKING" else ""),
            changed_by_id=user_id,
            affected_date=roster_date,
            affected_employee_id=employee_id,
            previous_state_json={"entries": previous_snapshot},
            new_state_json={
                "status": status,
                "brand_id": brand_id,
                "process_id": process_id,
                "coverage_percentage": validation["coverage_percentage"],
            },
        )
    )

    create_notification(
        db,
        category="ROSTER_CHANGE",
        title="Manual Roster Edit Applied",
        message=f"{emp.full_name} schedule on {roster_date} updated to {status} in {roster.name}.",
        target_role="OPERATIONS_MANAGER",
        entity_type="Roster",
        entity_id=roster.id,
    )

    db.commit()
    db.refresh(roster)
    return {
        "preview_only": False,
        "is_clean": validation["mandatory_conflicts_count"] == 0,
        "warnings": warnings,
        "affected_brands": affected_brands,
        "validation": validation,
    }


def partial_regenerate_roster(
    db: Session,
    roster: Roster,
    start_date: date,
    end_date: date,
    employee_ids: Optional[List[int]] = None,
    brand_ids: Optional[List[int]] = None,
    reason: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Regenerates ONLY the affected dates / brands / employees while preserving
    all unaffected roster entries outside the target scope.
    """
    ctx = build_scheduling_context(db, start_date, end_date, pod_id=roster.pod_id)

    target_emp_set: Optional[Set[int]] = set(employee_ids) if employee_ids else None
    target_brand_set: Optional[Set[int]] = set(brand_ids) if brand_ids else None

    # Expand target brand set if specific employees were requested (find brands they are assigned to)
    if target_emp_set and not target_brand_set:
        target_brand_set = {
            a.brand_id for a in ctx["assignments"] if a.employee_id in target_emp_set
        }

    # Build date list within roster month
    dates_to_regen: List[date] = []
    cur = start_date
    while cur <= end_date:
        if cur.year == roster.year and cur.month == roster.month:
            dates_to_regen.append(cur)
        cur += timedelta(days=1)

    if not dates_to_regen:
        raise ValueError("Selected date range does not overlap with the roster's month and year")

    preserved_count = 0
    replaced_count = 0

    all_entries = (
        db.query(RosterAssignment)
        .filter(
            RosterAssignment.roster_id == roster.id,
            RosterAssignment.roster_date >= dates_to_regen[0],
            RosterAssignment.roster_date <= dates_to_regen[-1],
        )
        .all()
    )
    outside_preserved_count = (
        db.query(RosterAssignment)
        .filter(
            RosterAssignment.roster_id == roster.id,
            (RosterAssignment.roster_date < dates_to_regen[0])
            | (RosterAssignment.roster_date > dates_to_regen[-1]),
        )
        .count()
    )

    # Identify which brand-processes on target dates are being regenerated
    eligible_by_bp = defaultdict(list)
    brand_assigned_emp_ids: Set[int] = set()
    for a in ctx["assignments"]:
        eligible_by_bp[(a.brand_id, a.process_id)].append(a)
        if target_brand_set and a.brand_id in target_brand_set:
            brand_assigned_emp_ids.add(a.employee_id)

    # Delete only targeted entries on dates_to_regen; keep everything else untouched
    kept_working_by_date_bp: Dict[Tuple[date, int, int], Set[int]] = defaultdict(set)
    kept_emp_brands_by_date: Dict[Tuple[date, int], Set[int]] = defaultdict(set)

    for entry in all_entries:
        if target_emp_set is not None and target_brand_set is not None:
            should_replace = (entry.employee_id in target_emp_set) or (
                entry.brand_id is not None and entry.brand_id in target_brand_set
            )
        elif target_brand_set is not None:
            should_replace = (entry.brand_id in target_brand_set) or (
                entry.status != "WORKING" and entry.employee_id in brand_assigned_emp_ids
            )
        elif target_emp_set is not None:
            should_replace = entry.employee_id in target_emp_set
        else:
            should_replace = True

        if should_replace:
            db.delete(entry)
            replaced_count += 1
        else:
            preserved_count += 1
            if entry.status == "WORKING" and entry.brand_id and entry.process_id:
                kept_working_by_date_bp[(entry.roster_date, entry.brand_id, entry.process_id)].add(entry.employee_id)
                kept_emp_brands_by_date[(entry.roster_date, entry.employee_id)].add(entry.brand_id)

    preserved_count += outside_preserved_count

    db.flush()

    emp_day_info = {}
    for emp in ctx["all_active_employees"]:
        for d in dates_to_regen:
            emp_day_info[(emp.id, d)] = evaluate_employee_day_status(ctx, emp, d)

    for d in dates_to_regen:
        emp_brands_today = defaultdict(set, {eid: set(bs) for (dt, eid), bs in kept_emp_brands_by_date.items() if dt == d})
        touched_emps_today: Set[int] = set()

        for bp in ctx["brand_processes"]:
            if target_brand_set is not None and bp.brand_id not in target_brand_set:
                continue
            is_op, min_staff, cal_type, _ = evaluate_brand_process_demand(ctx, bp, d)
            if not is_op or min_staff <= 0:
                continue

            already_emps = kept_working_by_date_bp.get((d, bp.brand_id, bp.process_id), set())
            needed = max(0, min_staff - len(already_emps))
            if needed == 0:
                continue

            elig = [
                a
                for a in eligible_by_bp.get((bp.brand_id, bp.process_id), [])
                if a.start_date <= d and (a.end_date is None or a.end_date >= d)
            ]
            candidates = []
            for a in elig:
                if a.employee_id in already_emps:
                    continue
                emp = ctx["emp_map"].get(a.employee_id)
                if not emp:
                    continue
                info = emp_day_info[(emp.id, d)]
                if info["hard_blocked"]:
                    continue
                cur_brands = emp_brands_today[emp.id]
                if bp.brand_id not in cur_brands and len(cur_brands) >= emp.max_brands_per_day:
                    continue
                already_on_brand = 0 if bp.brand_id in cur_brands else 1
                role_rank = ROLE_PRIORITY.get(a.assignment_role, 2)
                candidates.append((already_on_brand, role_rank, len(cur_brands), emp.id, emp, a))

            candidates.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
            for _, _, _, _, emp, a in candidates[:needed]:
                emp_brands_today[emp.id].add(bp.brand_id)
                touched_emps_today.add(emp.id)
                db.add(
                    RosterAssignment(
                        roster_id=roster.id,
                        roster_date=d,
                        employee_id=emp.id,
                        brand_id=bp.brand_id,
                        process_id=bp.process_id,
                        status="WORKING",
                        is_manual_override=False,
                        notes=f"Partial regen ({a.assignment_role})",
                    )
                )

        # Ensure affected employees without WORKING entries on date `d` get appropriate status row
        employees_to_fill = (
            [ctx["emp_map"][eid] for eid in target_emp_set if eid in ctx["emp_map"]]
            if target_emp_set
            else ctx["employees"]
        )
        for emp in employees_to_fill:
            has_working = len(emp_brands_today.get(emp.id, set())) > 0
            if not has_working:
                existing_any = (
                    db.query(RosterAssignment)
                    .filter(
                        RosterAssignment.roster_id == roster.id,
                        RosterAssignment.roster_date == d,
                        RosterAssignment.employee_id == emp.id,
                    )
                    .first()
                )
                if not existing_any:
                    info = emp_day_info[(emp.id, d)]
                    if info["block_status"] in ("LEAVE", "COMP_OFF", "WEEKLY_OFF"):
                        st, note = info["block_status"], info["reason"]
                    elif d in ctx["company_holidays"]:
                        st, note = "HOLIDAY", ctx["company_holidays"][d].name
                    else:
                        st, note = "UNASSIGNED", "Standby after partial regeneration"
                    db.add(
                        RosterAssignment(
                            roster_id=roster.id,
                            roster_date=d,
                            employee_id=emp.id,
                            brand_id=None,
                            process_id=None,
                            status=st,
                            is_manual_override=False,
                            notes=note,
                        )
                    )

    db.flush()
    validation = validate_roster(db, roster, clear_open_conflicts=True)
    if roster.status == "PUBLISHED":
        roster.status = "REVISED"

    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="PARTIAL_REGENERATION",
            description=(
                f"Partially regenerated {dates_to_regen[0]} to {dates_to_regen[-1]} "
                f"({replaced_count} entries refreshed, {preserved_count} unaffected entries preserved). "
                f"Reason: {reason or 'Schedule change'}"
            ),
            changed_by_id=user_id,
            affected_date=dates_to_regen[0],
            new_state_json={
                "start_date": dates_to_regen[0].isoformat(),
                "end_date": dates_to_regen[-1].isoformat(),
                "coverage_percentage": validation["coverage_percentage"],
                "mandatory_conflicts": validation["mandatory_conflicts_count"],
            },
        )
    )

    create_notification(
        db,
        category="ROSTER_CHANGE",
        title="Partial Roster Regeneration Complete",
        message=f"Updated {dates_to_regen[0]}..{dates_to_regen[-1]} in {roster.name}. Coverage: {validation['coverage_percentage']}%.",
        target_role="OPERATIONS_MANAGER",
        entity_type="Roster",
        entity_id=roster.id,
    )

    db.commit()
    db.refresh(roster)
    return {
        "dates_regenerated": len(dates_to_regen),
        "entries_replaced": replaced_count,
        "entries_preserved": preserved_count,
        "validation": validation,
    }
