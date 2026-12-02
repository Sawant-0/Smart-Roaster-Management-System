from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import (
    Employee,
    Roster,
    RosterAssignment,
    RosterHistory,
    SchedulingConflict,
    User,
)
from app.routers.rosters import _serialize_conflict
from app.schemas.roster import ConflictOut, ConflictResolveRequest
from app.services.conflict_detector import validate_roster

router = APIRouter(prefix="/api/conflicts", tags=["Conflict Management"])


@router.get("", response_model=List[ConflictOut])
def list_conflicts(
    roster_id: Optional[int] = None,
    severity: Optional[str] = None,
    conflict_type: Optional[str] = None,
    resolution_status: Optional[str] = None,
    is_mandatory: Optional[bool] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(SchedulingConflict).options(
        joinedload(SchedulingConflict.employee),
        joinedload(SchedulingConflict.brand),
        joinedload(SchedulingConflict.process),
        joinedload(SchedulingConflict.suggested_replacement),
    )
    if roster_id is not None:
        q = q.filter(SchedulingConflict.roster_id == roster_id)
    if severity:
        q = q.filter(SchedulingConflict.severity == severity)
    if conflict_type:
        q = q.filter(SchedulingConflict.conflict_type == conflict_type)
    if resolution_status:
        q = q.filter(SchedulingConflict.resolution_status == resolution_status)
    if is_mandatory is not None:
        q = q.filter(SchedulingConflict.is_mandatory == is_mandatory)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                SchedulingConflict.explanation.ilike(term),
                SchedulingConflict.suggested_resolution.ilike(term),
            )
        )
    rows = q.order_by(SchedulingConflict.conflict_date, SchedulingConflict.is_mandatory.desc()).all()
    return [_serialize_conflict(c) for c in rows]


@router.post("/{conflict_id}/resolve")
def resolve_conflict(
    conflict_id: int,
    payload: ConflictResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
):
    conflict = (
        db.query(SchedulingConflict)
        .filter(SchedulingConflict.id == conflict_id)
        .first()
    )
    if not conflict:
        raise HTTPException(status_code=404, detail="Conflict not found")

    roster = db.query(Roster).filter(Roster.id == conflict.roster_id).first()
    replacement_id = payload.replacement_employee_id or conflict.suggested_replacement_employee_id

    if (
        payload.apply_replacement
        and payload.resolution_status == "RESOLVED"
        and replacement_id
        and conflict.brand_id
        and conflict.process_id
        and roster
    ):
        rep_emp = db.query(Employee).filter(Employee.id == replacement_id).first()
        if not rep_emp:
            raise HTTPException(status_code=404, detail="Replacement employee not found")

        # Remove non-working placeholder row if present
        placeholders = (
            db.query(RosterAssignment)
            .filter(
                RosterAssignment.roster_id == roster.id,
                RosterAssignment.roster_date == conflict.conflict_date,
                RosterAssignment.employee_id == replacement_id,
                RosterAssignment.status != "WORKING",
            )
            .all()
        )
        for p in placeholders:
            db.delete(p)

        db.add(
            RosterAssignment(
                roster_id=roster.id,
                roster_date=conflict.conflict_date,
                employee_id=replacement_id,
                brand_id=conflict.brand_id,
                process_id=conflict.process_id,
                status="WORKING",
                is_manual_override=True,
                notes=f"Conflict #{conflict.id} replacement coverage",
            )
        )
        db.flush()

    conflict.resolution_status = payload.resolution_status
    conflict.resolved_by_id = current_user.id
    conflict.resolved_at = datetime.now(timezone.utc)
    conflict.resolution_notes = payload.resolution_notes or (
        f"Assigned replacement employee #{replacement_id}" if replacement_id else "Resolved by manager"
    )

    if roster:
        db.add(
            RosterHistory(
                roster_id=roster.id,
                action="CONFLICT_RESOLVED",
                description=f"Conflict #{conflict.id} ({conflict.conflict_type}) marked {payload.resolution_status}. {conflict.resolution_notes}",
                changed_by_id=current_user.id,
                affected_date=conflict.conflict_date,
                affected_employee_id=replacement_id or conflict.employee_id,
            )
        )
        # Recompute coverage & remaining open conflicts
        validation = validate_roster(db, roster, clear_open_conflicts=True)
    else:
        validation = None

    db.commit()
    return {"detail": "Conflict updated", "validation": validation}
