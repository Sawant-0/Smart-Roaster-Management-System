from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Brand, BrandProcess, Employee, EmployeeAssignment, Process, User
from app.schemas.organization import AssignmentCreate, AssignmentOut, AssignmentUpdate

router = APIRouter(prefix="/api/assignments", tags=["Resource Allocations"])


def _serialize_assignment(a: EmployeeAssignment) -> AssignmentOut:
    return AssignmentOut(
        id=a.id,
        employee_id=a.employee_id,
        brand_id=a.brand_id,
        process_id=a.process_id,
        assignment_role=a.assignment_role,
        workload_percentage=a.workload_percentage,
        start_date=a.start_date,
        end_date=a.end_date,
        status=a.status,
        employee_name=a.employee.full_name if a.employee else None,
        employee_code=a.employee.employee_code if a.employee else None,
        brand_name=a.brand.name if a.brand else None,
        process_name=a.process.name if a.process else None,
        process_code=a.process.process_code if a.process else None,
        created_at=a.created_at,
    )


@router.get("", response_model=List[AssignmentOut])
def list_assignments(
    employee_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(EmployeeAssignment).options(
        joinedload(EmployeeAssignment.employee),
        joinedload(EmployeeAssignment.brand),
        joinedload(EmployeeAssignment.process),
    )
    if employee_id is not None:
        q = q.filter(EmployeeAssignment.employee_id == employee_id)
    if brand_id is not None:
        q = q.filter(EmployeeAssignment.brand_id == brand_id)
    if process_id is not None:
        q = q.filter(EmployeeAssignment.process_id == process_id)
    if status_filter:
        q = q.filter(EmployeeAssignment.status == status_filter)
    return [_serialize_assignment(a) for a in q.order_by(EmployeeAssignment.id.desc()).all()]


@router.post("", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: AssignmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    brand = db.query(Brand).filter(Brand.id == payload.brand_id).first()
    proc = db.query(Process).filter(Process.id == payload.process_id).first()
    if not emp or not brand or not proc:
        raise HTTPException(status_code=404, detail="Employee, Brand, or Process not found")
    if emp.employment_status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Cannot assign an inactive employee")
    if brand.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Cannot assign to an inactive brand")
    if payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot precede start date")

    bp = (
        db.query(BrandProcess)
        .filter(
            BrandProcess.brand_id == payload.brand_id,
            BrandProcess.process_id == payload.process_id,
            BrandProcess.is_active == True,  # noqa: E712
        )
        .first()
    )
    if not bp:
        raise HTTPException(
            status_code=400,
            detail=f"{brand.name} does not have process {proc.name} configured as active.",
        )

    dup = (
        db.query(EmployeeAssignment)
        .filter(
            EmployeeAssignment.employee_id == payload.employee_id,
            EmployeeAssignment.brand_id == payload.brand_id,
            EmployeeAssignment.process_id == payload.process_id,
            EmployeeAssignment.status == "ACTIVE",
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail="Active assignment already exists for this employee, brand, and process")

    assign = EmployeeAssignment(**payload.model_dump())
    db.add(assign)
    db.commit()
    db.refresh(assign)
    return _serialize_assignment(assign)


@router.put("/{assignment_id}", response_model=AssignmentOut)
@router.patch("/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    assign = db.query(EmployeeAssignment).filter(EmployeeAssignment.id == assignment_id).first()
    if not assign:
        raise HTTPException(status_code=404, detail="Assignment not found")
    data = payload.model_dump(exclude_unset=True)
    new_start = data.get("start_date", assign.start_date)
    new_end = data.get("end_date", assign.end_date)
    if new_end and new_end < new_start:
        raise HTTPException(status_code=400, detail="End date cannot precede start date")
    for k, v in data.items():
        setattr(assign, k, v)
    db.commit()
    db.refresh(assign)
    return _serialize_assignment(assign)


@router.delete("/{assignment_id}")
def delete_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    assign = db.query(EmployeeAssignment).filter(EmployeeAssignment.id == assignment_id).first()
    if not assign:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.delete(assign)
    db.commit()
    return {"detail": "Assignment removed"}
