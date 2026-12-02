from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Pods ---
class PodBase(BaseModel):
    pod_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    pod_lead_id: Optional[int] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE)$")


class PodCreate(PodBase):
    pass


class PodUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    pod_lead_id: Optional[int] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")


class PodOut(PodBase):
    id: int
    pod_lead_name: Optional[str] = None
    member_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Preferences ---
class EmployeePreferenceBase(BaseModel):
    preferred_weekly_off: Optional[str] = None
    preferred_working_days: Optional[List[str]] = None
    workload_preference: str = Field(default="BALANCED", pattern="^(BALANCED|LIGHT|HEAVY)$")
    max_consecutive_work_days: int = Field(default=6, ge=1, le=7)
    avoid_holiday_work: bool = True
    notes: Optional[str] = None


class EmployeePreferenceUpdate(EmployeePreferenceBase):
    pass


class EmployeePreferenceOut(EmployeePreferenceBase):
    id: int
    employee_id: int

    model_config = {"from_attributes": True}


# --- Employees ---
class EmployeeBase(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    department: str = "Operations"
    designation: str = Field(min_length=2, max_length=100)
    pod_id: Optional[int] = None
    date_of_joining: date
    employment_status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE|ON_NOTICE)$")
    weekly_off_day: str = Field(default="SUNDAY")
    preferred_weekly_off: Optional[str] = None
    max_brands_per_day: int = Field(default=3, ge=1, le=10)
    notes: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    pod_id: Optional[int] = None
    date_of_joining: Optional[date] = None
    employment_status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|ON_NOTICE)$")
    weekly_off_day: Optional[str] = None
    preferred_weekly_off: Optional[str] = None
    max_brands_per_day: Optional[int] = Field(default=None, ge=1, le=10)
    notes: Optional[str] = None


class EmployeeOut(EmployeeBase):
    id: int
    pod_name: Optional[str] = None
    pod_lead_name: Optional[str] = None
    assigned_brands_count: int = 0
    assigned_processes_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Processes ---
class ProcessBase(BaseModel):
    process_code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    is_active: bool = True


class ProcessCreate(ProcessBase):
    pass


class ProcessUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProcessOut(ProcessBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Brands & BrandProcesses ---
class BrandProcessCreate(BaseModel):
    process_id: int
    calendar_type: str = Field(
        default="SUNDAYS_AND_HOLIDAYS_OFF",
        pattern="^(365_DAYS|DAILY_EXCEPT_HOLIDAYS|SUNDAYS_AND_HOLIDAYS_OFF)$",
    )
    min_staff_required: int = Field(default=1, ge=1, le=50)
    is_active: bool = True


class BrandProcessOut(BaseModel):
    id: int
    brand_id: int
    process_id: int
    process_code: Optional[str] = None
    process_name: Optional[str] = None
    calendar_type: str
    min_staff_required: int
    is_active: bool

    model_config = {"from_attributes": True}


class BrandBase(BaseModel):
    brand_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE)$")
    default_calendar_type: str = Field(
        default="SUNDAYS_AND_HOLIDAYS_OFF",
        pattern="^(365_DAYS|DAILY_EXCEPT_HOLIDAYS|SUNDAYS_AND_HOLIDAYS_OFF)$",
    )
    min_daily_coverage: int = Field(default=1, ge=1, le=50)


class BrandCreate(BrandBase):
    processes: Optional[List[BrandProcessCreate]] = None


class BrandUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")
    default_calendar_type: Optional[str] = Field(
        default=None,
        pattern="^(365_DAYS|DAILY_EXCEPT_HOLIDAYS|SUNDAYS_AND_HOLIDAYS_OFF)$",
    )
    min_daily_coverage: Optional[int] = Field(default=None, ge=1, le=50)


class BrandOut(BrandBase):
    id: int
    assigned_employees_count: int = 0
    primary_employees_count: int = 0
    backup_employees_count: int = 0
    brand_processes: List[BrandProcessOut] = []
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Assignments ---
class AssignmentBase(BaseModel):
    employee_id: int
    brand_id: int
    process_id: int
    assignment_role: str = Field(default="PRIMARY", pattern="^(PRIMARY|SECONDARY|BACKUP)$")
    workload_percentage: int = Field(default=100, ge=5, le=100)
    start_date: date
    end_date: Optional[date] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE|PAUSED)$")


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(BaseModel):
    assignment_role: Optional[str] = Field(default=None, pattern="^(PRIMARY|SECONDARY|BACKUP)$")
    workload_percentage: Optional[int] = Field(default=None, ge=5, le=100)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|PAUSED)$")


class AssignmentOut(AssignmentBase):
    id: int
    employee_name: Optional[str] = None
    employee_code: Optional[str] = None
    brand_name: Optional[str] = None
    process_name: Optional[str] = None
    process_code: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
