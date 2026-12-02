"""
CSV & Excel (.xlsx) Report Export Service.
"""
import csv
import io
from typing import Tuple
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy.orm import Session, joinedload

from app.models import Roster, RosterAssignment, SchedulingConflict


def export_roster_csv(db: Session, roster_id: int) -> Tuple[str, str]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise ValueError("Roster not found")

    assignments = (
        db.query(RosterAssignment)
        .options(
            joinedload(RosterAssignment.employee),
            joinedload(RosterAssignment.brand),
            joinedload(RosterAssignment.process),
        )
        .filter(RosterAssignment.roster_id == roster_id)
        .order_by(RosterAssignment.roster_date, RosterAssignment.employee_id)
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Date", "Employee Code", "Employee Name", "Brand", "Process", "Status", "Manual Override", "Notes"]
    )
    for a in assignments:
        writer.writerow(
            [
                a.roster_date.isoformat(),
                a.employee.employee_code if a.employee else "",
                a.employee.full_name if a.employee else "",
                a.brand.name if a.brand else "-",
                a.process.process_code if a.process else "-",
                a.status,
                "Yes" if a.is_manual_override else "No",
                a.notes or "",
            ]
        )

    filename = f"roster_{roster.year}_{roster.month:02d}_{roster.id}.csv"
    return filename, output.getvalue()


def export_conflicts_csv(db: Session, roster_id: int) -> Tuple[str, str]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise ValueError("Roster not found")

    conflicts = (
        db.query(SchedulingConflict)
        .options(
            joinedload(SchedulingConflict.employee),
            joinedload(SchedulingConflict.brand),
            joinedload(SchedulingConflict.process),
            joinedload(SchedulingConflict.suggested_replacement),
        )
        .filter(SchedulingConflict.roster_id == roster_id)
        .order_by(SchedulingConflict.conflict_date, SchedulingConflict.severity)
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Conflict ID",
            "Date",
            "Severity",
            "Mandatory",
            "Type",
            "Employee",
            "Brand",
            "Process",
            "Explanation",
            "Suggested Resolution",
            "Suggested Replacement",
            "Status",
        ]
    )
    for c in conflicts:
        writer.writerow(
            [
                c.id,
                c.conflict_date.isoformat(),
                c.severity,
                "Yes" if c.is_mandatory else "No",
                c.conflict_type,
                c.employee.full_name if c.employee else "-",
                c.brand.name if c.brand else "-",
                c.process.process_code if c.process else "-",
                c.explanation,
                c.suggested_resolution or "",
                c.suggested_replacement.full_name if c.suggested_replacement else "-",
                c.resolution_status,
            ]
        )
    filename = f"conflicts_{roster.year}_{roster.month:02d}_{roster.id}.csv"
    return filename, output.getvalue()


def export_roster_excel(db: Session, roster_id: int) -> Tuple[str, bytes]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise ValueError("Roster not found")

    assignments = (
        db.query(RosterAssignment)
        .options(
            joinedload(RosterAssignment.employee),
            joinedload(RosterAssignment.brand),
            joinedload(RosterAssignment.process),
        )
        .filter(RosterAssignment.roster_id == roster_id)
        .order_by(RosterAssignment.roster_date, RosterAssignment.employee_id)
        .all()
    )
    conflicts = (
        db.query(SchedulingConflict)
        .options(
            joinedload(SchedulingConflict.employee),
            joinedload(SchedulingConflict.brand),
            joinedload(SchedulingConflict.process),
        )
        .filter(SchedulingConflict.roster_id == roster_id)
        .order_by(SchedulingConflict.conflict_date)
        .all()
    )

    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="1E3A8A")
    header_font = Font(color="FFFFFF", bold=True)

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Metric", "Value"])
    for cell in ws_sum[1]:
        cell.fill = header_fill
        cell.font = header_font
    ws_sum.append(["Roster Name", roster.name])
    ws_sum.append(["Month / Year", f"{roster.month}/{roster.year}"])
    ws_sum.append(["Status", roster.status])
    ws_sum.append(["Strategy", roster.plan_strategy])
    ws_sum.append(["Coverage %", roster.coverage_percentage])
    ws_sum.append(["Filled / Required Slots", f"{roster.filled_slots} / {roster.total_required_slots}"])
    ws_sum.append(["Mandatory Conflicts", roster.mandatory_conflicts_count])
    ws_sum.append(["Preference Alerts", roster.preference_violations_count])

    # Sheet 2: Schedule
    ws_sched = wb.create_sheet("Schedule")
    ws_sched.append(["Date", "Emp Code", "Employee", "Brand", "Process", "Status", "Manual Override", "Notes"])
    for cell in ws_sched[1]:
        cell.fill = header_fill
        cell.font = header_font
    for a in assignments:
        ws_sched.append(
            [
                a.roster_date.isoformat(),
                a.employee.employee_code if a.employee else "",
                a.employee.full_name if a.employee else "",
                a.brand.name if a.brand else "-",
                a.process.process_code if a.process else "-",
                a.status,
                "Yes" if a.is_manual_override else "No",
                a.notes or "",
            ]
        )

    # Sheet 3: Conflicts
    ws_conf = wb.create_sheet("Conflicts")
    ws_conf.append(["Date", "Severity", "Mandatory", "Type", "Employee", "Brand", "Process", "Explanation", "Resolution", "Status"])
    for cell in ws_conf[1]:
        cell.fill = header_fill
        cell.font = header_font
    for c in conflicts:
        ws_conf.append(
            [
                c.conflict_date.isoformat(),
                c.severity,
                "Yes" if c.is_mandatory else "No",
                c.conflict_type,
                c.employee.full_name if c.employee else "-",
                c.brand.name if c.brand else "-",
                c.process.process_code if c.process else "-",
                c.explanation,
                c.suggested_resolution or "",
                c.resolution_status,
            ]
        )

    stream = io.BytesIO()
    wb.save(stream)
    filename = f"smart_roster_{roster.year}_{roster.month:02d}_{roster.id}.xlsx"
    return filename, stream.getvalue()
