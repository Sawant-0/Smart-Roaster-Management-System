from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import BrandProcess, EmployeeAssignment, Process, User
from app.schemas.organization import ProcessCreate, ProcessOut, ProcessUpdate

router = APIRouter(prefix="/api/processes", tags=["Processes"])


@router.get("")
def list_processes(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    procs = (
        db.query(Process)
        .options(
            joinedload(Process.brand_processes).joinedload(BrandProcess.brand),
            joinedload(Process.assignments),
        )
        .order_by(Process.id)
        .all()
    )
    result = []
    for p in procs:
        active_emp_ids = {a.employee_id for a in p.assignments if a.status == "ACTIVE"}
        result.append(
            {
                "id": p.id,
                "process_code": p.process_code,
                "name": p.name,
                "description": p.description,
                "is_active": p.is_active,
                "brands_count": len([bp for bp in p.brand_processes if bp.is_active]),
                "employees_count": len(active_emp_ids),
                "brand_links": [
                    {
                        "brand_id": bp.brand_id,
                        "brand_name": bp.brand.name if bp.brand else None,
                        "calendar_type": bp.calendar_type,
                        "min_staff_required": bp.min_staff_required,
                    }
                    for bp in p.brand_processes
                    if bp.is_active
                ],
                "created_at": p.created_at,
            }
        )
    return result


@router.post("", response_model=ProcessOut, status_code=status.HTTP_201_CREATED)
def create_process(
    payload: ProcessCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    if (
        db.query(Process)
        .filter((Process.process_code == payload.process_code) | (Process.name == payload.name))
        .first()
    ):
        raise HTTPException(status_code=400, detail="Process code or name already exists")
    proc = Process(**payload.model_dump())
    db.add(proc)
    db.commit()
    db.refresh(proc)
    return proc


@router.put("/{process_id}", response_model=ProcessOut)
@router.patch("/{process_id}", response_model=ProcessOut)
def update_process(
    process_id: int,
    payload: ProcessUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    proc = db.query(Process).filter(Process.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(proc, k, v)
    db.commit()
    db.refresh(proc)
    return proc


@router.delete("/{process_id}")
def delete_process(
    process_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    proc = db.query(Process).filter(Process.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    proc.is_active = False
    db.commit()
    return {"detail": "Process deactivated", "id": proc.id}
