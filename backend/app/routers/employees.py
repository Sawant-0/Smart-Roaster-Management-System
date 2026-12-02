from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import (
    Employee,
    EmployeeAssignment,
    EmployeePreference,
    Leave,
    Pod,
    Roster,
    RosterAssignment,
    User,
)
from app.schemas.organization import (
    EmployeeCreate,
    EmployeeOut,
    EmployeePreferenceOut,
    EmployeePreferenceUpdate,
    EmployeeUpdate,
)

router = APIRouter(prefix="/api/employees", tags=["Employees"])


def _serialize_employee(emp: Employee) -> EmployeeOut:
    active_assigns = [a for a in emp.assignments if a.status == "ACTIVE"]
    brand_ids = {a.brand_id for a in active_assigns}
    proc_ids = {a.process_id for a in active_assigns}
    pod_lead_name = emp.pod.pod_lead.full_name if emp.pod and emp.pod.pod_lead else None
    return EmployeeOut(
        id=emp.id,
        employee_code=emp.employee_code,
        full_name=emp.full_name,
        email=emp.email,
        phone=emp.phone,
        department=emp.department,
        designation=emp.designation,
        pod_id=emp.pod_id,
        date_of_joining=emp.date_of_joining,
        employment_status=emp.employment_status,
        weekly_off_day=emp.weekly_off_day,
        preferred_weekly_off=emp.preferred_weekly_off,
        max_brands_per_day=emp.max_brands_per_day,
        notes=emp.notes,
        pod_name=emp.pod.name if emp.pod else None,
        pod_lead_name=pod_lead_name,
        assigned_brands_count=len(brand_ids),
        assigned_processes_count=len(proc_ids),
        created_at=emp.created_at,
    )


@router.get("")
def list_employees(
    search: Optional[str] = None,
    pod_id: Optional[int] = None,
    designation: Optional[str] = None,
    employment_status: Optional[str] = None,
    sort_by: str = Query(default="employee_code"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    q = db.query(Employee).options(
        joinedload(Employee.pod).joinedload(Pod.pod_lead),
        joinedload(Employee.assignments),
    )
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Employee.full_name.ilike(term),
                Employee.employee_code.ilike(term),
                Employee.email.ilike(term),
                Employee.designation.ilike(term),
            )
        )
    if pod_id is not None:
        q = q.filter(Employee.pod_id == pod_id)
    if designation:
        q = q.filter(Employee.designation == designation)
    if employment_status:
        q = q.filter(Employee.employment_status == employment_status)

    sort_col = getattr(Employee, sort_by, Employee.employee_code)
    q = q.order_by(asc(sort_col) if sort_dir == "asc" else desc(sort_col))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "items": [_serialize_employee(e) for e in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    if db.query(Employee).filter(Employee.employee_code == payload.employee_code).first():
        raise HTTPException(status_code=400, detail="Employee ID already exists")
    if db.query(Employee).filter(Employee.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email address already exists")
    if payload.pod_id is not None and not db.query(Pod).filter(Pod.id == payload.pod_id).first():
        raise HTTPException(status_code=404, detail="Pod not found")

    emp = Employee(**payload.model_dump())
    db.add(emp)
    db.flush()
    db.add(
        EmployeePreference(
            employee_id=emp.id,
            preferred_weekly_off=emp.preferred_weekly_off or emp.weekly_off_day,
            workload_preference="BALANCED",
            max_consecutive_work_days=6,
            avoid_holiday_work=True,
        )
    )
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp)


@router.get("/{employee_id}")
def get_employee_detail(
    employee_id: int,
    month: Optional[int] = None,
    year: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    emp = (
        db.query(Employee)
        .options(
            joinedload(Employee.pod).joinedload(Pod.pod_lead),
            joinedload(Employee.preferences),
            joinedload(Employee.assignments).joinedload(EmployeeAssignment.brand),
            joinedload(Employee.assignments).joinedload(EmployeeAssignment.process),
            joinedload(Employee.leaves),
        )
        .filter(Employee.id == employee_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    roster_q = db.query(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.id.desc())
    if month and year:
        roster_q = roster_q.filter(Roster.month == month, Roster.year == year)
    latest_roster = roster_q.first()

    monthly_roster = []
    if latest_roster:
        ras = (
            db.query(RosterAssignment)
            .options(joinedload(RosterAssignment.brand), joinedload(RosterAssignment.process))
            .filter(
                RosterAssignment.roster_id == latest_roster.id,
                RosterAssignment.employee_id == emp.id,
            )
            .order_by(RosterAssignment.roster_date)
            .all()
        )
        monthly_roster = [
            {
                "id": r.id,
                "roster_date": r.roster_date.isoformat(),
                "status": r.status,
                "brand_name": r.brand.name if r.brand else None,
                "process_code": r.process.process_code if r.process else None,
                "notes": r.notes,
                "is_manual_override": r.is_manual_override,
            }
            for r in ras
        ]

    return {
        "employee": _serialize_employee(emp),
        "preferences": EmployeePreferenceOut.model_validate(emp.preferences) if emp.preferences else None,
        "assignments": [
            {
                "id": a.id,
                "brand_id": a.brand_id,
                "brand_name": a.brand.name if a.brand else None,
                "process_id": a.process_id,
                "process_code": a.process.process_code if a.process else None,
                "process_name": a.process.name if a.process else None,
                "assignment_role": a.assignment_role,
                "workload_percentage": a.workload_percentage,
                "start_date": a.start_date.isoformat(),
                "end_date": a.end_date.isoformat() if a.end_date else None,
                "status": a.status,
            }
            for a in emp.assignments
        ],
        "leaves": [
            {
                "id": lv.id,
                "leave_type": lv.leave_type,
                "start_date": lv.start_date.isoformat(),
                "end_date": lv.end_date.isoformat(),
                "reason": lv.reason,
                "approval_status": lv.approval_status,
                "created_at": lv.created_at.isoformat(),
            }
            for lv in sorted(emp.leaves, key=lambda x: x.start_date, reverse=True)
        ],
        "roster_info": {"id": latest_roster.id, "name": latest_roster.name} if latest_roster else None,
        "monthly_roster": monthly_roster,
    }


@router.put("/{employee_id}", response_model=EmployeeOut)
@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"] != emp.email:
        if db.query(Employee).filter(Employee.email == data["email"], Employee.id != employee_id).first():
            raise HTTPException(status_code=400, detail="Email address already in use")
    if "pod_id" in data and data["pod_id"] is not None:
        if not db.query(Pod).filter(Pod.id == data["pod_id"]).first():
            raise HTTPException(status_code=404, detail="Pod not found")
    for k, v in data.items():
        setattr(emp, k, v)
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp)


@router.delete("/{employee_id}")
def deactivate_or_delete_employee(
    employee_id: int,
    hard_delete: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if hard_delete:
        db.delete(emp)
        db.commit()
        return {"detail": "Employee permanently deleted"}
    emp.employment_status = "INACTIVE"
    db.commit()
    return {"detail": "Employee deactivated", "id": emp.id}


@router.get("/{employee_id}/preferences", response_model=EmployeePreferenceOut)
def get_preferences(
    employee_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    pref = db.query(EmployeePreference).filter(EmployeePreference.employee_id == employee_id).first()
    if not pref:
        raise HTTPException(status_code=404, detail="Preferences not found")
    return pref


@router.put("/{employee_id}/preferences", response_model=EmployeePreferenceOut)
def upsert_preferences(
    employee_id: int,
    payload: EmployeePreferenceUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER", "POD_LEAD")),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    pref = db.query(EmployeePreference).filter(EmployeePreference.employee_id == employee_id).first()
    if not pref:
        pref = EmployeePreference(employee_id=employee_id, **payload.model_dump())
        db.add(pref)
    else:
        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(pref, k, v)
    if payload.preferred_weekly_off:
        emp.preferred_weekly_off = payload.preferred_weekly_off
    db.commit()
    db.refresh(pref)
    return pref
