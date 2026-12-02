from datetime import date, datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class WorkingRuleBase(BaseModel):
    rule_name: str = Field(min_length=2, max_length=150)
    brand_id: int
    process_id: Optional[int] = None
    calendar_type: str = Field(
        default="SUNDAYS_AND_HOLIDAYS_OFF",
        pattern="^(365_DAYS|DAILY_EXCEPT_HOLIDAYS|SUNDAYS_AND_HOLIDAYS_OFF)$",
    )
    min_staff_default: int = Field(default=1, ge=0, le=50)
    day_min_staff_overrides: Optional[Dict[str, int]] = None
    is_active: bool = True
    notes: Optional[str] = None


class WorkingRuleCreate(WorkingRuleBase):
    pass


class WorkingRuleUpdate(BaseModel):
    rule_name: Optional[str] = None
    calendar_type: Optional[str] = Field(
        default=None,
        pattern="^(365_DAYS|DAILY_EXCEPT_HOLIDAYS|SUNDAYS_AND_HOLIDAYS_OFF)$",
    )
    min_staff_default: Optional[int] = Field(default=None, ge=0, le=50)
    day_min_staff_overrides: Optional[Dict[str, int]] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class WorkingRuleOut(WorkingRuleBase):
    id: int
    brand_name: Optional[str] = None
    process_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SpecialOperatingDayCreate(BaseModel):
    brand_id: int
    process_id: Optional[int] = None
    override_date: date
    is_operating: bool = True
    min_staff: int = Field(default=1, ge=0, le=50)
    reason: Optional[str] = None


class SpecialOperatingDayOut(SpecialOperatingDayCreate):
    id: int
    brand_name: Optional[str] = None
    process_name: Optional[str] = None

    model_config = {"from_attributes": True}


class AvailabilityCreate(BaseModel):
    employee_id: int
    date: date
    availability_status: str = Field(
        default="UNAVAILABLE",
        pattern="^(AVAILABLE|UNAVAILABLE|WEEKLY_OFF_OVERRIDE|COMP_OFF_AVAILABLE)$",
    )
    reason: Optional[str] = None


class AvailabilityOut(AvailabilityCreate):
    id: int
    employee_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeaveBase(BaseModel):
    employee_id: int
    leave_type: str = Field(
        default="PLANNED_LEAVE",
        pattern="^(PLANNED_LEAVE|CASUAL_LEAVE|SICK_LEAVE|COMP_OFF|UNPLANNED_LEAVE)$",
    )
    start_date: date
    end_date: date
    reason: Optional[str] = None
    treat_pending_as_unavailable: bool = False


class LeaveCreate(LeaveBase):
    pass


class LeaveUpdate(BaseModel):
    leave_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    reason: Optional[str] = None
    treat_pending_as_unavailable: Optional[bool] = None


class LeaveDecision(BaseModel):
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    reason: Optional[str] = None


class LeaveOut(LeaveBase):
    id: int
    employee_name: Optional[str] = None
    employee_code: Optional[str] = None
    pod_name: Optional[str] = None
    approval_status: str
    approved_by_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class HolidayCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    holiday_date: date
    description: Optional[str] = None
    scope: str = Field(default="COMPANY_WIDE", pattern="^(COMPANY_WIDE|BRAND_SPECIFIC)$")
    brand_ids: List[int] = []


class HolidayUpdate(BaseModel):
    name: Optional[str] = None
    holiday_date: Optional[date] = None
    description: Optional[str] = None
    scope: Optional[str] = Field(default=None, pattern="^(COMPANY_WIDE|BRAND_SPECIFIC)$")
    brand_ids: Optional[List[int]] = None


class HolidayOut(BaseModel):
    id: int
    name: str
    holiday_date: date
    description: Optional[str] = None
    scope: str
    brand_ids: List[int] = []
    brand_names: List[str] = []
    created_at: datetime

    model_config = {"from_attributes": True}
