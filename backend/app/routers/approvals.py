from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Roster, RosterApproval, RosterHistory, User
from app.schemas.roster import ApprovalActionRequest, RosterApprovalOut
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api/approvals", tags=["Roster Approvals"])


@router.get("", response_model=List[RosterApprovalOut])
def list_approvals(
    roster_id: Optional[int] = None,
    decision: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(RosterApproval).options(joinedload(RosterApproval.pod), joinedload(RosterApproval.reviewer))
    if roster_id is not None:
        q = q.filter(RosterApproval.roster_id == roster_id)
    if decision:
        q = q.filter(RosterApproval.decision == decision)
    rows = q.order_by(RosterApproval.created_at.desc()).all()
    return [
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
        for ap in rows
    ]


@router.post("/rosters/{roster_id}/review", response_model=RosterApprovalOut)
def submit_pod_review(
    roster_id: int,
    payload: ApprovalActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
):
    roster = db.query(Roster).filter(Roster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")

    ap = (
        db.query(RosterApproval)
        .filter(RosterApproval.roster_id == roster_id, RosterApproval.pod_id == payload.pod_id)
        .first()
    )
    if not ap:
        ap = RosterApproval(
            roster_id=roster_id,
            pod_id=payload.pod_id,
            reviewer_id=current_user.id,
        )
        db.add(ap)

    ap.reviewer_id = current_user.id
    ap.decision = payload.decision
    ap.feedback = payload.feedback
    ap.reviewed_at = datetime.now(timezone.utc)

    db.add(
        RosterHistory(
            roster_id=roster.id,
            action="POD_REVIEW",
            description=f"Pod review decision: {payload.decision}. {payload.feedback or ''}".strip(),
            changed_by_id=current_user.id,
        )
    )
    create_notification(
        db,
        category="ROSTER_APPROVAL",
        title=f"Pod Review: {payload.decision.replace('_', ' ').title()}",
        message=f"{current_user.full_name} reviewed {roster.name}: {payload.decision}.",
        target_role="OPERATIONS_MANAGER",
        entity_type="Roster",
        entity_id=roster.id,
    )

    db.commit()
    db.refresh(ap)
    return RosterApprovalOut(
        id=ap.id,
        roster_id=ap.roster_id,
        pod_id=ap.pod_id,
        pod_name=ap.pod.name if ap.pod else None,
        reviewer_id=ap.reviewer_id,
        reviewer_name=current_user.full_name,
        decision=ap.decision,
        feedback=ap.feedback,
        reviewed_at=ap.reviewed_at,
        created_at=ap.created_at,
    )
