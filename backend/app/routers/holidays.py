from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import Brand, Holiday, User
from app.schemas.rules import HolidayCreate, HolidayOut, HolidayUpdate

router = APIRouter(prefix="/api/holidays", tags=["Holidays"])


def _serialize_holiday(h: Holiday) -> HolidayOut:
    return HolidayOut(
        id=h.id,
        name=h.name,
        holiday_date=h.holiday_date,
        description=h.description,
        scope=h.scope,
        brand_ids=[b.id for b in h.applicable_brands],
        brand_names=[b.name for b in h.applicable_brands],
        created_at=h.created_at,
    )


@router.get("", response_model=List[HolidayOut])
def list_holidays(
    year: Optional[int] = None,
    month: Optional[int] = None,
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    holidays = (
        db.query(Holiday)
        .options(joinedload(Holiday.applicable_brands))
        .order_by(Holiday.holiday_date)
        .all()
    )
    filtered = []
    for h in holidays:
        if year and h.holiday_date.year != year:
            continue
        if month and h.holiday_date.month != month:
            continue
        if scope and h.scope != scope:
            continue
        filtered.append(_serialize_holiday(h))
    return filtered


@router.post("", response_model=HolidayOut, status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    brands = []
    if payload.scope == "BRAND_SPECIFIC":
        if not payload.brand_ids:
            raise HTTPException(status_code=400, detail="Select at least one brand for brand-specific holiday")
        brands = db.query(Brand).filter(Brand.id.in_(payload.brand_ids)).all()
    hol = Holiday(
        name=payload.name,
        holiday_date=payload.holiday_date,
        description=payload.description,
        scope=payload.scope,
        applicable_brands=brands,
    )
    db.add(hol)
    db.commit()
    db.refresh(hol)
    return _serialize_holiday(hol)


@router.put("/{holiday_id}", response_model=HolidayOut)
@router.patch("/{holiday_id}", response_model=HolidayOut)
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    hol = db.query(Holiday).options(joinedload(Holiday.applicable_brands)).filter(Holiday.id == holiday_id).first()
    if not hol:
        raise HTTPException(status_code=404, detail="Holiday not found")
    data = payload.model_dump(exclude_unset=True)
    brand_ids = data.pop("brand_ids", None)
    for k, v in data.items():
        setattr(hol, k, v)
    if hol.scope == "COMPANY_WIDE":
        hol.applicable_brands = []
    elif brand_ids is not None:
        hol.applicable_brands = db.query(Brand).filter(Brand.id.in_(brand_ids)).all()
    db.commit()
    db.refresh(hol)
    return _serialize_holiday(hol)


@router.delete("/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OPERATIONS_MANAGER")),
):
    hol = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not hol:
        raise HTTPException(status_code=404, detail="Holiday not found")
    db.delete(hol)
    db.commit()
    return {"detail": "Holiday deleted"}
