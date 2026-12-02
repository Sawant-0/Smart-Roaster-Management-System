from datetime import date, datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Employee, Leave, User
from app.schemas.rules import LeaveCreate, LeaveDecision, LeaveOut, LeaveUpdate
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api/leaves", tags=["Leave Management"])


def _serialize_leave(lv: Leave) -> LeaveOut:
    return LeaveOut(
        id=lv.id,
        employee_id=lv.employee_id,
        leave_type=lv.leave_type,
        start_date=lv.start_date,
        end_date=lv.end_date,
        reason=lv.reason,
        treat_pending_as_unavailable=lv.treat_pending_as_unavailable,
        approval_status=lv.approval_status,
        approved_by_id=lv.approved_by_id,
        approved_at=lv.approved_at,
        employee_name=lv.employee.full_name if lv.employee else None,
        employee_code=lv.employee.employee_code if lv.employee else None,
        pod_name=lv.employee.pod.name if lv.employee and lv.employee.pod else None,
        created_at=lv.created_at,
    )


@router.get("", response_model=List[LeaveOut])
def list_leaves(
    employee_id: Optional[int] = None,
    approval_status: Optional[str] = None,
    leave_type: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Leave).options(joinedload(Leave.employee).joinedload(Employee.pod))
    if employee_id is not None:
        q = q.filter(Leave.employee_id == employee_id)
    if approval_status:
        q = q.filter(Leave.approval_status == approval_status)
    if leave_type:
        q = q.filter(Leave.leave_type == leave_type)
    if start_date is not None:
        q = q.filter(Leave.end_date >= start_date)
    if end_date is not None:
        q = q.filter(Leave.start_date <= end_date)
    return [_serialize_leave(lv) for lv in q.order_by(Leave.start_date.desc(), Leave.id.desc()).all()]


@router.post("", response_model=LeaveOut, status_code=status.HTTP_201_CREATED)
def create_leave(
    payload: LeaveCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be before start date")

    lv = Leave(**payload.model_dump(), approval_status="PENDING")
    db.add(lv)
    db.flush()

    create_notification(
        db,
        category="LEAVE_REQUEST",
        title="New Leave Request Submitted",
        message=f"{emp.full_name} requested {payload.leave_type.replace('_', ' ')} ({payload.start_date} to {payload.end_date}).",
        target_role="OPERATIONS_MANAGER",
        entity_type="Leave",
        entity_id=lv.id,
    )

    db.commit()
    db.refresh(lv)
    return _serialize_leave(lv)


@router.put("/{leave_id}", response_model=LeaveOut)
@router.patch("/{leave_id}", response_model=LeaveOut)
def update_leave(
    leave_id: int,
    payload: LeaveUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
):
    lv = db.query(Leave).filter(Leave.id == leave_id).first()
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    data = payload.model_dump(exclude_unset=True)
    new_start = data.get("start_date", lv.start_date)
    new_end = data.get("end_date", lv.end_date)
    if new_end < new_start:
        raise HTTPException(status_code=400, detail="End date cannot be before start date")
    for k, v in data.items():
        setattr(lv, k, v)
    db.commit()
    db.refresh(lv)
    return _serialize_leave(lv)


@router.post("/{leave_id}/decision", response_model=LeaveOut)
def decide_leave(
    leave_id: int,
    payload: LeaveDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    lv = db.query(Leave).options(joinedload(Leave.employee)).filter(Leave.id == leave_id).first()
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    lv.approval_status = payload.decision
    lv.approved_by_id = current_user.id
    lv.approved_at = datetime.now(timezone.utc)
    if payload.reason:
        lv.reason = f"{lv.reason or ''} | Decision note: {payload.reason}".strip(" |")

    create_notification(
        db,
        category="LEAVE_DECISION",
        title=f"Leave Request {payload.decision.title()}",
        message=f"{lv.employee.full_name if lv.employee else 'Employee'} leave ({lv.start_date} to {lv.end_date}) was {payload.decision.lower()}.",
        target_role="POD_LEAD",
        entity_type="Leave",
        entity_id=lv.id,
    )

    db.commit()
    db.refresh(lv)
    return _serialize_leave(lv)


@router.delete("/{leave_id}")
def delete_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    lv = db.query(Leave).filter(Leave.id == leave_id).first()
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    db.delete(lv)
    db.commit()
    return {"detail": "Leave record deleted"}
