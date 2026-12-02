from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Employee, Pod, User
from app.schemas.organization import PodCreate, PodOut, PodUpdate

router = APIRouter(prefix="/api/pods", tags=["Pods"])


class PodMemberAction(BaseModel):
    employee_id: int


def _serialize_pod(pod: Pod) -> PodOut:
    return PodOut(
        id=pod.id,
        pod_code=pod.pod_code,
        name=pod.name,
        description=pod.description,
        pod_lead_id=pod.pod_lead_id,
        status=pod.status,
        pod_lead_name=pod.pod_lead.full_name if pod.pod_lead else None,
        member_count=len([e for e in pod.employees if e.employment_status == "ACTIVE"]),
        created_at=pod.created_at,
    )


@router.get("", response_model=List[PodOut])
def list_pods(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    pods = (
        db.query(Pod)
        .options(joinedload(Pod.pod_lead), joinedload(Pod.employees))
        .order_by(Pod.id)
        .all()
    )
    return [_serialize_pod(p) for p in pods]


@router.get("/{pod_id}")
def get_pod_detail(
    pod_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    pod = (
        db.query(Pod)
        .options(joinedload(Pod.pod_lead), joinedload(Pod.employees).joinedload(Employee.assignments))
        .filter(Pod.id == pod_id)
        .first()
    )
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    return {
        "pod": _serialize_pod(pod),
        "members": [
            {
                "id": e.id,
                "employee_code": e.employee_code,
                "full_name": e.full_name,
                "designation": e.designation,
                "employment_status": e.employment_status,
                "weekly_off_day": e.weekly_off_day,
                "active_assignments_count": len([a for a in e.assignments if a.status == "ACTIVE"]),
            }
            for e in pod.employees
        ],
    }


@router.post("", response_model=PodOut, status_code=status.HTTP_201_CREATED)
def create_pod(
    payload: PodCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    if db.query(Pod).filter((Pod.pod_code == payload.pod_code) | (Pod.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Pod code or name already exists")
    if payload.pod_lead_id is not None:
        if not db.query(Employee).filter(Employee.id == payload.pod_lead_id).first():
            raise HTTPException(status_code=404, detail="Pod lead employee not found")
    pod = Pod(**payload.model_dump())
    db.add(pod)
    db.flush()
    if payload.pod_lead_id:
        lead = db.query(Employee).filter(Employee.id == payload.pod_lead_id).first()
        if lead:
            lead.pod_id = pod.id
    db.commit()
    db.refresh(pod)
    return _serialize_pod(pod)


@router.put("/{pod_id}", response_model=PodOut)
@router.patch("/{pod_id}", response_model=PodOut)
def update_pod(
    pod_id: int,
    payload: PodUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    pod = db.query(Pod).filter(Pod.id == pod_id).first()
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    data = payload.model_dump(exclude_unset=True)
    if "pod_lead_id" in data and data["pod_lead_id"] is not None:
        lead = db.query(Employee).filter(Employee.id == data["pod_lead_id"]).first()
        if not lead:
            raise HTTPException(status_code=404, detail="Pod lead employee not found")
        lead.pod_id = pod.id
    for k, v in data.items():
        setattr(pod, k, v)
    db.commit()
    db.refresh(pod)
    return _serialize_pod(pod)


@router.post("/{pod_id}/members")
def add_member_to_pod(
    pod_id: int,
    payload: PodMemberAction,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    pod = db.query(Pod).filter(Pod.id == pod_id).first()
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not pod or not emp:
        raise HTTPException(status_code=404, detail="Pod or Employee not found")
    emp.pod_id = pod.id
    db.commit()
    return {"detail": f"{emp.full_name} added to {pod.name}"}


@router.delete("/{pod_id}/members/{employee_id}")
def remove_member_from_pod(
    pod_id: int,
    employee_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.pod_id == pod_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found in this pod")
    emp.pod_id = None
    db.commit()
    return {"detail": "Employee removed from pod"}


@router.delete("/{pod_id}")
def deactivate_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    pod = db.query(Pod).filter(Pod.id == pod_id).first()
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    pod.status = "INACTIVE"
    db.commit()
    return {"detail": "Pod deactivated", "id": pod.id}
