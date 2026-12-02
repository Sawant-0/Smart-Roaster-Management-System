from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import (
    Brand,
    Employee,
    Pod,
    Process,
    Roster,
    RosterApproval,
    RosterAssignment,
    RosterHistory,
    SchedulingConflict,
    User,
)
from app.schemas.roster import (
    ConflictOut,
    ManualEditRequest,
    PartialRegenRequest,
    RosterApprovalOut,
    RosterAssignmentOut,
    RosterDetailOut,
    RosterGenerateRequest,
    RosterHistoryOut,
    RosterPlanCompareRequest,
    RosterSummaryOut,
)
from app.services.change_manager import partial_regenerate_roster, preview_or_apply_manual_edit
from app.services.conflict_detector import validate_roster
from app.services.notification_service import create_notification
from app.services.scheduler import generate_and_save_roster, simulate_roster

router = APIRouter(prefix="/api/rosters", tags=["Monthly Rosters"])


def _serialize_assignment(ra: RosterAssignment) -> RosterAssignmentOut:
    return RosterAssignmentOut(
        id=ra.id,
        roster_id=ra.roster_id,
        roster_date=ra.roster_date,
        employee_id=ra.employee_id,
        employee_code=ra.employee.employee_code if ra.employee else None,
        employee_name=ra.employee.full_name if ra.employee else None,
        pod_id=ra.employee.pod_id if ra.employee else None,
        pod_name=ra.employee.pod.name if ra.employee and ra.employee.pod else None,
        brand_id=ra.brand_id,
        brand_name=ra.brand.name if ra.brand else None,
        process_id=ra.process_id,
        process_code=ra.process.process_code if ra.process else None,
        process_name=ra.process.name if ra.process else None,
        status=ra.status,
        is_manual_override=ra.is_manual_override,
        notes=ra.notes,
    )


def _serialize_conflict(c: SchedulingConflict) -> ConflictOut:
    return ConflictOut(
        id=c.id,
        roster_id=c.roster_id,
        conflict_date=c.conflict_date,
        employee_id=c.employee_id,
        employee_name=c.employee.full_name if c.employee else None,
        brand_id=c.brand_id,
        brand_name=c.brand.name if c.brand else None,
        process_id=c.process_id,
        process_code=c.process.process_code if c.process else None,
        process_name=c.process.name if c.process else None,
        conflict_type=c.conflict_type,
        is_mandatory=c.is_mandatory,
        severity=c.severity,
        explanation=c.explanation,
        suggested_resolution=c.suggested_resolution,
        suggested_replacement_employee_id=c.suggested_replacement_employee_id,
        suggested_replacement_name=c.suggested_replacement.full_name if c.suggested_replacement else None,
        resolution_status=c.resolution_status,
        resolved_by_id=c.resolved_by_id,
        resolved_at=c.resolved_at,
        resolution_notes=c.resolution_notes,
        created_at=c.created_at,
    )


@router.get("", response_model=List[RosterSummaryOut])
def list_rosters(
    month: Optional[int] = None,
    year: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Roster)
    if month is not None:
        q = q.filter(Roster.month == month)
    if year is not None:
        q = q.filter(Roster.year == year)
    if status_filter:
        q = q.filter(Roster.status == status_filter)
    return q.order_by(Roster.year.desc(), Roster.month.desc(), Roster.id.desc()).all()


@router.post("/generate")
def generate_roster(
    payload: RosterGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
) -> Dict[str, Any]:
    if not payload.save_draft:
        sim = simulate_roster(
            db,
            year=payload.year,
            month=payload.month,
            plan_strategy=payload.plan_strategy,
            pod_id=payload.pod_id,
            brand_ids=payload.brand_ids,
            employee_ids=payload.employee_ids,
        )
        return {"saved": False, "preview": sim}

    roster = generate_and_save_roster(
        db,
        year=payload.year,
        month=payload.month,
        name=payload.name,
        plan_strategy=payload.plan_strategy,
        pod_id=payload.pod_id,
        brand_ids=payload.brand_ids,
        employee_ids=payload.employee_ids,
        user_id=current_user.id,
    )
    return {"saved": True, "roster": RosterSummaryOut.model_validate(roster)}


@router.post("/compare-plans")
def compare_roster_plans(
    payload: RosterPlanCompareRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
) -> Dict[str, Any]:
    plan_a = simulate_roster(
        db, year=payload.year, month=payload.month, plan_strategy="BALANCED",
        pod_id=payload.pod_id, brand_ids=payload.brand_ids,
    )
    plan_b = simulate_roster(
        db, year=payload.year, month=payload.month, plan_strategy="PREFERENCE_FIRST",
        pod_id=payload.pod_id, brand_ids=payload.brand_ids,
    )

    def summarize(p: Dict[str, Any], label: str) -> Dict[str, Any]:
        return {
            "label": label,
            "plan_strategy": p["plan_strategy"],
            "coverage_percentage": p["coverage_percentage"],
            "total_required_slots": p["total_required_slots"],
            "filled_slots": p["filled_slots"],
            "unfilled_slots": p["unfilled_slots"],
            "mandatory_conflicts_count": p["mandatory_conflicts_count"],
            "preference_violations_count": p["preference_violations_count"],
            "is_valid": p["is_fully_valid"],
            "workload_spread": p["workload_spread"],
            "avg_work_days": p["avg_work_days"],
            "avg_weekly_off_days": p["avg_weekly_off_days"],
        }

    sum_a = summarize(plan_a, "Balanced Fairness Plan")
    sum_b = summarize(plan_b, "Preference-First Plan")

    # Recommend higher coverage, fewer mandatory conflicts, lower workload spread
    score_a = (sum_a["mandatory_conflicts_count"], -sum_a["coverage_percentage"], sum_a["workload_spread"], sum_a["preference_violations_count"])
    score_b = (sum_b["mandatory_conflicts_count"], -sum_b["coverage_percentage"], sum_b["workload_spread"], sum_b["preference_violations_count"])
    recommended = "BALANCED" if score_a <= score_b else "PREFERENCE_FIRST"

    return {
        "plans": [sum_a, sum_b],
        "recommended_strategy": recommended,
        "recommendation_reason": (
            f"{'Balanced Fairness' if recommended == 'BALANCED' else 'Preference-First'} achieves optimal "
            f"coverage with lowest mandatory conflict count and workload spread."
        ),
    }


@router.get("/{roster_id}", response_model=RosterDetailOut)
def get_roster_detail(
    roster_id: int,
    pod_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")

    # If Pod Lead has an assigned pod and didn't request another filter, scope or expose full with pod info
    aq = (
        db.query(RosterAssignment)
        .options(
            joinedload(RosterAssignment.employee).joinedload(Employee.pod),
            joinedload(RosterAssignment.brand),
            joinedload(RosterAssignment.process),
        )
        .filter(RosterAssignment.roster_id == roster_id)
    )
    if brand_id is not None:
        aq = aq.filter(RosterAssignment.brand_id == brand_id)
    if process_id is not None:
        aq = aq.filter(RosterAssignment.process_id == process_id)
    if employee_id is not None:
        aq = aq.filter(RosterAssignment.employee_id == employee_id)
    if status_filter:
        aq = aq.filter(RosterAssignment.status == status_filter)

    all_ras = aq.order_by(RosterAssignment.roster_date, RosterAssignment.employee_id).all()
    if pod_id is not None:
        all_ras = [r for r in all_ras if r.employee and r.employee.pod_id == pod_id]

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

    approvals = (
        db.query(RosterApproval)
        .options(joinedload(RosterApproval.pod), joinedload(RosterApproval.reviewer))
        .filter(RosterApproval.roster_id == roster_id)
        .all()
    )

    daily_map: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"working": 0, "weekly_off": 0, "leave": 0, "holiday": 0, "comp_off": 0, "unassigned": 0}
    )
    for r in all_ras:
        d_key = r.roster_date.isoformat()
        st_key = r.status.lower()
        if st_key in daily_map[d_key]:
            daily_map[d_key][st_key] += 1

    daily_coverage = [{"date": k, **v} for k, v in sorted(daily_map.items())]

    return RosterDetailOut(
        id=roster.id,
        name=roster.name,
        month=roster.month,
        year=roster.year,
        plan_strategy=roster.plan_strategy,
        status=roster.status,
        pod_id=roster.pod_id,
        coverage_percentage=roster.coverage_percentage,
        total_required_slots=roster.total_required_slots,
        filled_slots=roster.filled_slots,
        mandatory_conflicts_count=roster.mandatory_conflicts_count,
        preference_violations_count=roster.preference_violations_count,
        published_at=roster.published_at,
        created_at=roster.created_at,
        updated_at=roster.updated_at,
        assignments=[_serialize_assignment(r) for r in all_ras],
        conflicts=[_serialize_conflict(c) for c in conflicts],
        approvals=[
            RosterApprovalOut(
                id=ap.id,
                roster_id=ap.roster_id,
                pod_id=ap.pod_id,
                pod_name=ap.pod.name if ap.pod else None,
                reviewer_id=ap.reviewer_id,
                reviewer_name=ap.reviewer.full_name if ap.reviewer else None,
                decision=ap.decision,
                feedback=ap.feedback,
                reviewed_at=ap.reviewed_at,
                created_at=ap.created_at,
            )
            for ap in approvals
        ],
        daily_coverage=daily_coverage,
    )


@router.post("/{roster_id}/manual-edit")
def manual_edit_roster(
    roster_id: int,
    payload: ManualEditRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
) -> Dict[str, Any]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    try:
        return preview_or_apply_manual_edit(
            db,
            roster=roster,
            roster_date=payload.roster_date,
            employee_id=payload.employee_id,
            status=payload.status,
            brand_id=payload.brand_id,
            process_id=payload.process_id,
            replace_assignment_id=payload.replace_assignment_id,
            notes=payload.notes,
            confirm_save=payload.confirm_save,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/{roster_id}/partial-regenerate")
def partial_regenerate(
    roster_id: int,
    payload: PartialRegenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
) -> Dict[str, Any]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    try:
        return partial_regenerate_roster(
            db,
            roster=roster,
            start_date=payload.start_date,
            end_date=payload.end_date,
            employee_ids=payload.employee_ids,
            brand_ids=payload.brand_ids,
            reason=payload.reason,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/{roster_id}/revalidate")
def revalidate_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
) -> Dict[str, Any]:
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    result = validate_roster(db, roster, clear_open_conflicts=True)
    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="REVALIDATED",
            description=f"Revalidated roster: {result['coverage_percentage']}% coverage, {result['mandatory_conflicts_count']} mandatory conflicts.",
            changed_by_id=current_user.id,
        )
    )
    db.commit()
    return result


@router.get("/{roster_id}/history", response_model=List[RosterHistoryOut])
def get_roster_history(
    roster_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        db.query(RosterHistory)
        .options(joinedload(RosterHistory.changed_by), joinedload(RosterHistory.affected_employee))
        .filter(RosterHistory.roster_id == roster_id)
        .order_by(RosterHistory.created_at.desc(), RosterHistory.id.desc())
        .all()
    )
    return [
        RosterHistoryOut(
            id=h.id,
            roster_id=h.roster_id,
            action=h.action,
            description=h.description,
            changed_by_id=h.changed_by_id,
            changed_by_name=h.changed_by.full_name if h.changed_by else "System",
            affected_date=h.affected_date,
            affected_employee_id=h.affected_employee_id,
            affected_employee_name=h.affected_employee.full_name if h.affected_employee else None,
            previous_state_json=h.previous_state_json,
            new_state_json=h.new_state_json,
            created_at=h.created_at,
        )
        for h in rows
    ]


@router.post("/{roster_id}/submit-review")
def submit_roster_for_review(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    roster.status = "PENDING_REVIEW"

    # Ensure approval records exist for pod leads
    pods = db.query(Pod).filter(Pod.status == "ACTIVE").all()
    existing_pods = {ap.pod_id for ap in db.query(RosterApproval).filter(RosterApproval.roster_id == roster_id).all()}
    for pod in pods:
        if pod.id not in existing_pods:
            lead_user = db.query(User).filter(User.employee_id == pod.pod_lead_id).first() if pod.pod_lead_id else None
            db.add(
                RosterApproval(
                    roster_id=roster.id,
                    pod_id=pod.id,
                    reviewer_id=lead_user.id if lead_user else current_user.id,
                    decision="PENDING",
                )
            )

    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="SUBMITTED_FOR_REVIEW",
            description="Roster submitted to Pod Leads for review.",
            changed_by_id=current_user.id,
        )
    )
    create_notification(
        db,
        category="ROSTER_APPROVAL",
        title="Roster Pending Pod Review",
        message=f"{roster.name} has been submitted for pod lead review.",
        target_role="POD_LEAD",
        entity_type="Roster",
        entity_id=roster.id,
    )
    db.commit()
    return {"detail": "Submitted for review", "status": roster.status}


@router.post("/{roster_id}/approve")
def approve_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    validate_roster(db, roster, clear_open_conflicts=True)
    if roster.mandatory_conflicts_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve roster with {roster.mandatory_conflicts_count} unresolved mandatory conflicts.",
        )
    roster.status = "APPROVED"
    roster.approved_by_id = current_user.id
    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="APPROVED",
            description="Roster approved by Operations Manager.",
            changed_by_id=current_user.id,
        )
    )
    db.commit()
    return {"detail": "Roster approved", "status": roster.status}


@router.post("/{roster_id}/publish")
def publish_roster(
    roster_id: int,
    force: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    if roster.mandatory_conflicts_count > 0 and not force:
        raise HTTPException(
            status_code=400,
            detail=f"Roster has {roster.mandatory_conflicts_count} mandatory conflicts. Resolve them or pass force=true to publish with acknowledged gaps.",
        )
    roster.status = "PUBLISHED"
    roster.approved_by_id = roster.approved_by_id or current_user.id
    roster.published_at = datetime.now(timezone.utc)
    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="PUBLISHED",
            description="Roster published to operations team.",
            changed_by_id=current_user.id,
        )
    )
    create_notification(
        db,
        category="ROSTER_PUBLISHED",
        title="Monthly Roster Published",
        message=f"{roster.name} is now PUBLISHED ({roster.coverage_percentage}% coverage).",
        target_role="POD_LEAD",
        entity_type="Roster",
        entity_id=roster.id,
    )
    db.commit()
    return {"detail": "Roster published", "status": roster.status, "published_at": roster.published_at}


@router.delete("/{roster_id}")
def delete_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    db.delete(roster)
    db.commit()
    return {"detail": "Roster deleted"}
