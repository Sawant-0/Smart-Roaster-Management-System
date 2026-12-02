from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Brand, BrandProcess, Process, SpecialOperatingDay, User, WorkingRule
from app.schemas.rules import (
    SpecialOperatingDayCreate,
    SpecialOperatingDayOut,
    WorkingRuleCreate,
    WorkingRuleOut,
    WorkingRuleUpdate,
)

router = APIRouter(prefix="/api/working-rules", tags=["Working Rules"])


def _serialize_rule(r: WorkingRule) -> WorkingRuleOut:
    return WorkingRuleOut(
        id=r.id,
        rule_name=r.rule_name,
        brand_id=r.brand_id,
        process_id=r.process_id,
        calendar_type=r.calendar_type,
        min_staff_default=r.min_staff_default,
        day_min_staff_overrides=r.day_min_staff_overrides,
        is_active=r.is_active,
        notes=r.notes,
        brand_name=r.brand.name if r.brand else None,
        process_name=r.process.name if r.process else None,
        created_at=r.created_at,
    )


@router.get("", response_model=List[WorkingRuleOut])
def list_working_rules(
    brand_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(WorkingRule).options(joinedload(WorkingRule.brand), joinedload(WorkingRule.process))
    if brand_id is not None:
        q = q.filter(WorkingRule.brand_id == brand_id)
    return [_serialize_rule(r) for r in q.order_by(WorkingRule.brand_id, WorkingRule.id).all()]


@router.post("", response_model=WorkingRuleOut, status_code=status.HTTP_201_CREATED)
def create_working_rule(
    payload: WorkingRuleCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    if not db.query(Brand).filter(Brand.id == payload.brand_id).first():
        raise HTTPException(status_code=404, detail="Brand not found")
    if payload.process_id is not None and not db.query(Process).filter(Process.id == payload.process_id).first():
        raise HTTPException(status_code=404, detail="Process not found")
    rule = WorkingRule(**payload.model_dump())
    db.add(rule)
    if payload.process_id is not None:
        bp = (
            db.query(BrandProcess)
            .filter(BrandProcess.brand_id == payload.brand_id, BrandProcess.process_id == payload.process_id)
            .first()
        )
        if bp:
            bp.calendar_type = payload.calendar_type
            bp.min_staff_required = payload.min_staff_default
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.put("/{rule_id}", response_model=WorkingRuleOut)
@router.patch("/{rule_id}", response_model=WorkingRuleOut)
def update_working_rule(
    rule_id: int,
    payload: WorkingRuleUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    rule = db.query(WorkingRule).filter(WorkingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Working rule not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    if rule.process_id is not None:
        bp = (
            db.query(BrandProcess)
            .filter(BrandProcess.brand_id == rule.brand_id, BrandProcess.process_id == rule.process_id)
            .first()
        )
        if bp:
            bp.calendar_type = rule.calendar_type
            bp.min_staff_required = rule.min_staff_default
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.delete("/{rule_id}")
def delete_working_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    rule = db.query(WorkingRule).filter(WorkingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Working rule not found")
    db.delete(rule)
    db.commit()
    return {"detail": "Working rule deleted"}


# --- Special Operating Days ---
@router.get("/special-days", response_model=List[SpecialOperatingDayOut])
def list_special_days(
    brand_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(SpecialOperatingDay).options(
        joinedload(SpecialOperatingDay.brand),
        joinedload(SpecialOperatingDay.process),
    )
    if brand_id is not None:
        q = q.filter(SpecialOperatingDay.brand_id == brand_id)
    items = q.order_by(SpecialOperatingDay.override_date).all()
    return [
        SpecialOperatingDayOut(
            id=s.id,
            brand_id=s.brand_id,
            process_id=s.process_id,
            override_date=s.override_date,
            is_operating=s.is_operating,
            min_staff=s.min_staff,
            reason=s.reason,
            brand_name=s.brand.name if s.brand else None,
            process_name=s.process.name if s.process else None,
        )
        for s in items
    ]


@router.post("/special-days", response_model=SpecialOperatingDayOut, status_code=status.HTTP_201_CREATED)
def create_special_day(
    payload: SpecialOperatingDayCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    existing = (
        db.query(SpecialOperatingDay)
        .filter(
            SpecialOperatingDay.brand_id == payload.brand_id,
            SpecialOperatingDay.process_id == payload.process_id,
            SpecialOperatingDay.override_date == payload.override_date,
        )
        .first()
    )
    if existing:
        existing.is_operating = payload.is_operating
        existing.min_staff = payload.min_staff
        existing.reason = payload.reason
        sod = existing
    else:
        sod = SpecialOperatingDay(**payload.model_dump())
        db.add(sod)
    db.commit()
    db.refresh(sod)
    return SpecialOperatingDayOut(
        id=sod.id,
        brand_id=sod.brand_id,
        process_id=sod.process_id,
        override_date=sod.override_date,
        is_operating=sod.is_operating,
        min_staff=sod.min_staff,
        reason=sod.reason,
        brand_name=sod.brand.name if sod.brand else None,
        process_name=sod.process.name if sod.process else None,
    )


@router.delete("/special-days/{special_id}")
def delete_special_day(
    special_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    sod = db.query(SpecialOperatingDay).filter(SpecialOperatingDay.id == special_id).first()
    if not sod:
        raise HTTPException(status_code=404, detail="Special operating day not found")
    db.delete(sod)
    db.commit()
    return {"detail": "Special operating day deleted"}
