from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Employee, EmployeeAvailability, User
from app.schemas.rules import AvailabilityCreate, AvailabilityOut
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api/availability", tags=["Employee Availability"])


@router.get("", response_model=List[AvailabilityOut])
def list_availability(
    employee_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(EmployeeAvailability).options(joinedload(EmployeeAvailability.employee))
    if employee_id is not None:
        q = q.filter(EmployeeAvailability.employee_id == employee_id)
    if start_date is not None:
        q = q.filter(EmployeeAvailability.date >= start_date)
    if end_date is not None:
        q = q.filter(EmployeeAvailability.date <= end_date)
    rows = q.order_by(EmployeeAvailability.date).all()
    return [
        AvailabilityOut(
            id=r.id,
            employee_id=r.employee_id,
            date=r.date,
            availability_status=r.availability_status,
            reason=r.reason,
            employee_name=r.employee.full_name if r.employee else None,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("", response_model=AvailabilityOut, status_code=status.HTTP_201_CREATED)
def upsert_availability(
    payload: AvailabilityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    existing = (
        db.query(EmployeeAvailability)
        .filter(
            EmployeeAvailability.employee_id == payload.employee_id,
            EmployeeAvailability.date == payload.date,
        )
        .first()
    )
    if existing:
        existing.availability_status = payload.availability_status
        existing.reason = payload.reason
        av = existing
    else:
        av = EmployeeAvailability(
            employee_id=payload.employee_id,
            date=payload.date,
            availability_status=payload.availability_status,
            reason=payload.reason,
            created_by_id=current_user.id,
        )
        db.add(av)

    if payload.availability_status in ("UNAVAILABLE", "WEEKLY_OFF_OVERRIDE"):
        create_notification(
            db,
            category="ROSTER_CHANGE",
            title="Employee Availability Change",
            message=f"{emp.full_name} marked {payload.availability_status} on {payload.date}. Revalidate affected rosters.",
            target_role="OPERATIONS_MANAGER",
            entity_type="Employee",
            entity_id=emp.id,
        )

    db.commit()
    db.refresh(av)
    return AvailabilityOut(
        id=av.id,
        employee_id=av.employee_id,
        date=av.date,
        availability_status=av.availability_status,
        reason=av.reason,
        employee_name=emp.full_name,
        created_at=av.created_at,
    )


@router.delete("/{availability_id}")
def delete_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    av = db.query(EmployeeAvailability).filter(EmployeeAvailability.id == availability_id).first()
    if not av:
        raise HTTPException(status_code=404, detail="Availability entry not found")
    db.delete(av)
    db.commit()
    return {"detail": "Availability entry deleted"}
