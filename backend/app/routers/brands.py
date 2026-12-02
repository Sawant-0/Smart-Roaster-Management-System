from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Brand, BrandProcess, EmployeeAssignment, Process, User, WorkingRule
from app.schemas.organization import BrandCreate, BrandOut, BrandProcessCreate, BrandProcessOut, BrandUpdate

router = APIRouter(prefix="/api/brands", tags=["Brands"])


def _serialize_brand(b: Brand) -> BrandOut:
    active_assigns = [a for a in b.assignments if a.status == "ACTIVE"]
    active_emp_ids = {a.employee_id for a in active_assigns}
    primary_emp_ids = {a.employee_id for a in active_assigns if a.assignment_role == "PRIMARY"}
    backup_emp_ids = active_emp_ids - primary_emp_ids
    bps = [
        BrandProcessOut(
            id=bp.id,
            brand_id=bp.brand_id,
            process_id=bp.process_id,
            process_code=bp.process.process_code if bp.process else None,
            process_name=bp.process.name if bp.process else None,
            calendar_type=bp.calendar_type,
            min_staff_required=bp.min_staff_required,
            is_active=bp.is_active,
        )
        for bp in b.brand_processes
    ]
    return BrandOut(
        id=b.id,
        brand_code=b.brand_code,
        name=b.name,
        description=b.description,
        status=b.status,
        default_calendar_type=b.default_calendar_type,
        min_daily_coverage=b.min_daily_coverage,
        assigned_employees_count=len(active_emp_ids),
        primary_employees_count=len(primary_emp_ids),
        backup_employees_count=len(backup_emp_ids),
        brand_processes=bps,
        created_at=b.created_at,
    )


@router.get("", response_model=List[BrandOut])
def list_brands(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Brand).options(
        joinedload(Brand.brand_processes).joinedload(BrandProcess.process),
        joinedload(Brand.assignments),
    )
    if status_filter:
        q = q.filter(Brand.status == status_filter)
    brands = q.order_by(Brand.name).all()
    return [_serialize_brand(b) for b in brands]


@router.post("", response_model=BrandOut, status_code=status.HTTP_201_CREATED)
def create_brand(
    payload: BrandCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    if db.query(Brand).filter((Brand.brand_code == payload.brand_code) | (Brand.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Brand code or name already exists")

    data = payload.model_dump(exclude={"processes"})
    brand = Brand(**data)
    db.add(brand)
    db.flush()

    if payload.processes:
        for bp_in in payload.processes:
            proc = db.query(Process).filter(Process.id == bp_in.process_id).first()
            if not proc:
                raise HTTPException(status_code=404, detail=f"Process {bp_in.process_id} not found")
            db.add(BrandProcess(brand_id=brand.id, **bp_in.model_dump()))
            db.add(
                WorkingRule(
                    rule_name=f"{brand.name} - {proc.process_code} Rule",
                    brand_id=brand.id,
                    process_id=proc.id,
                    calendar_type=bp_in.calendar_type,
                    min_staff_default=bp_in.min_staff_required,
                    is_active=True,
                )
            )
    db.commit()
    db.refresh(brand)
    return _serialize_brand(brand)


@router.get("/{brand_id}")
def get_brand_detail(
    brand_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    brand = (
        db.query(Brand)
        .options(
            joinedload(Brand.brand_processes).joinedload(BrandProcess.process),
            joinedload(Brand.assignments).joinedload(EmployeeAssignment.employee),
            joinedload(Brand.assignments).joinedload(EmployeeAssignment.process),
        )
        .filter(Brand.id == brand_id)
        .first()
    )
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    return {
        "brand": _serialize_brand(brand),
        "assignments": [
            {
                "id": a.id,
                "employee_id": a.employee_id,
                "employee_name": a.employee.full_name if a.employee else None,
                "employee_code": a.employee.employee_code if a.employee else None,
                "weekly_off_day": a.employee.weekly_off_day if a.employee else None,
                "process_id": a.process_id,
                "process_code": a.process.process_code if a.process else None,
                "process_name": a.process.name if a.process else None,
                "assignment_role": a.assignment_role,
                "workload_percentage": a.workload_percentage,
                "status": a.status,
            }
            for a in brand.assignments
        ],
    }


@router.put("/{brand_id}", response_model=BrandOut)
@router.patch("/{brand_id}", response_model=BrandOut)
def update_brand(
    brand_id: int,
    payload: BrandUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(brand, k, v)
    db.commit()
    db.refresh(brand)
    return _serialize_brand(brand)


@router.post("/{brand_id}/processes", response_model=BrandProcessOut)
def attach_process_to_brand(
    brand_id: int,
    payload: BrandProcessCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    proc = db.query(Process).filter(Process.id == payload.process_id).first()
    if not brand or not proc:
        raise HTTPException(status_code=404, detail="Brand or Process not found")

    existing = (
        db.query(BrandProcess)
        .filter(BrandProcess.brand_id == brand_id, BrandProcess.process_id == payload.process_id)
        .first()
    )
    if existing:
        existing.calendar_type = payload.calendar_type
        existing.min_staff_required = payload.min_staff_required
        existing.is_active = payload.is_active
        bp = existing
    else:
        bp = BrandProcess(brand_id=brand_id, **payload.model_dump())
        db.add(bp)

    rule = (
        db.query(WorkingRule)
        .filter(WorkingRule.brand_id == brand_id, WorkingRule.process_id == payload.process_id)
        .first()
    )
    if rule:
        rule.calendar_type = payload.calendar_type
        rule.min_staff_default = payload.min_staff_required
    else:
        db.add(
            WorkingRule(
                rule_name=f"{brand.name} - {proc.process_code} Rule",
                brand_id=brand_id,
                process_id=payload.process_id,
                calendar_type=payload.calendar_type,
                min_staff_default=payload.min_staff_required,
                is_active=True,
            )
        )

    db.commit()
    db.refresh(bp)
    return BrandProcessOut(
        id=bp.id,
        brand_id=bp.brand_id,
        process_id=bp.process_id,
        process_code=proc.process_code,
        process_name=proc.name,
        calendar_type=bp.calendar_type,
        min_staff_required=bp.min_staff_required,
        is_active=bp.is_active,
    )


@router.delete("/{brand_id}/processes/{process_id}")
def detach_process_from_brand(
    brand_id: int,
    process_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    bp = (
        db.query(BrandProcess)
        .filter(BrandProcess.brand_id == brand_id, BrandProcess.process_id == process_id)
        .first()
    )
    if not bp:
        raise HTTPException(status_code=404, detail="Brand process link not found")
    db.delete(bp)
    db.commit()
    return {"detail": "Process detached from brand"}


@router.delete("/{brand_id}")
def deactivate_brand(
    brand_id: int,
    hard_delete: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    if hard_delete:
        db.delete(brand)
        db.commit()
        return {"detail": "Brand deleted"}
    brand.status = "INACTIVE"
    db.commit()
    return {"detail": "Brand deactivated", "id": brand.id}
