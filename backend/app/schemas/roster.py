from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RosterGenerateRequest(BaseModel):
    name: Optional[str] = None
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2024, le=2035)
    pod_id: Optional[int] = None
    brand_ids: Optional[List[int]] = None
    employee_ids: Optional[List[int]] = None
    plan_strategy: str = Field(default="BALANCED", pattern="^(BALANCED|PREFERENCE_FIRST)$")
    save_draft: bool = True


class RosterPlanCompareRequest(BaseModel):
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2024, le=2035)
    pod_id: Optional[int] = None
    brand_ids: Optional[List[int]] = None


class RosterAssignmentOut(BaseModel):
    id: int
    roster_id: int
    roster_date: date
    employee_id: int
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    pod_id: Optional[int] = None
    pod_name: Optional[str] = None
    brand_id: Optional[int] = None
    brand_name: Optional[str] = None
    process_id: Optional[int] = None
    process_code: Optional[str] = None
    process_name: Optional[str] = None
    status: str
    is_manual_override: bool
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class ConflictOut(BaseModel):
    id: int
    roster_id: int
    conflict_date: date
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    brand_id: Optional[int] = None
    brand_name: Optional[str] = None
    process_id: Optional[int] = None
    process_code: Optional[str] = None
    process_name: Optional[str] = None
    conflict_type: str
    is_mandatory: bool
    severity: str
    explanation: str
    suggested_resolution: Optional[str] = None
    suggested_replacement_employee_id: Optional[int] = None
    suggested_replacement_name: Optional[str] = None
    resolution_status: str
    resolved_by_id: Optional[int] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConflictResolveRequest(BaseModel):
    resolution_status: str = Field(default="RESOLVED", pattern="^(RESOLVED|ACKNOWLEDGED|IGNORED)$")
    replacement_employee_id: Optional[int] = None
    resolution_notes: Optional[str] = None
    apply_replacement: bool = True


class ManualEditRequest(BaseModel):
    roster_date: date
    employee_id: int
    status: str = Field(pattern="^(WORKING|WEEKLY_OFF|LEAVE|HOLIDAY|COMP_OFF|UNASSIGNED)$")
    brand_id: Optional[int] = None
    process_id: Optional[int] = None
    replace_assignment_id: Optional[int] = None
    notes: Optional[str] = None
    confirm_save: bool = False


class PartialRegenRequest(BaseModel):
    start_date: date
    end_date: date
    employee_ids: Optional[List[int]] = None
    brand_ids: Optional[List[int]] = None
    reason: Optional[str] = "Availability or working rule change"


class RosterApprovalOut(BaseModel):
    id: int
    roster_id: int
    pod_id: Optional[int] = None
    pod_name: Optional[str] = None
    reviewer_id: int
    reviewer_name: Optional[str] = None
    decision: str
    feedback: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalActionRequest(BaseModel):
    pod_id: Optional[int] = None
    decision: str = Field(pattern="^(APPROVED|CHANGES_REQUESTED)$")
    feedback: Optional[str] = None


class RosterHistoryOut(BaseModel):
    id: int
    roster_id: int
    action: str
    description: str
    changed_by_id: Optional[int] = None
    changed_by_name: Optional[str] = None
    affected_date: Optional[date] = None
    affected_employee_id: Optional[int] = None
    affected_employee_name: Optional[str] = None
    previous_state_json: Optional[Dict[str, Any]] = None
    new_state_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RosterSummaryOut(BaseModel):
    id: int
    name: str
    month: int
    year: int
    plan_strategy: str
    status: str
    pod_id: Optional[int] = None
    coverage_percentage: float
    total_required_slots: int
    filled_slots: int
    mandatory_conflicts_count: int
    preference_violations_count: int
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RosterDetailOut(RosterSummaryOut):
    assignments: List[RosterAssignmentOut] = []
    conflicts: List[ConflictOut] = []
    approvals: List[RosterApprovalOut] = []
    daily_coverage: List[Dict[str, Any]] = []


class NotificationOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    target_role: Optional[str] = None
    category: str
    title: str
    message: str
    related_entity_type: Optional[str] = None
    related_entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}
