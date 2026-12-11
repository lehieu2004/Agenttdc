from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=128)


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    code: str
    name: str
    created_at: datetime


class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    display_name: str = Field(..., min_length=2, max_length=128)
    role: str
    department_id: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    display_name: str
    role: str
    department_id: str | None
    is_active: bool


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = ""
    department_id: str
    target_scope: str = Field(..., min_length=2, max_length=64)
    assigned_agent_code: str | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    description: str
    department_id: str
    target_scope: str
    status: str
    created_by_id: str
    assigned_agent_code: str | None
    created_at: datetime
    updated_at: datetime


class AssetVersionCreate(BaseModel):
    approval_scope: str = Field(..., min_length=2, max_length=64)
    artifact_uri: str = Field(..., min_length=1, max_length=512)
    summary: str = ""


class AssetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    task_id: str
    version_number: int
    version_id: str
    approval_scope: str
    artifact_uri: str
    summary: str
    created_by_id: str
    created_at: datetime


class ApprovalRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    task_id: str
    asset_version_id: str
    version_id: str
    approval_scope: str
    approval_status: str
    submitted_by_id: str
    approved_by_id: str | None
    approved_at: datetime | None
    decision_note: str
    created_at: datetime
    updated_at: datetime


class VersionWithApprovalOut(BaseModel):
    asset_version: AssetVersionOut
    approval_request: ApprovalRequestOut


class SubmitReviewIn(BaseModel):
    note: str = ""


class DecideApprovalIn(BaseModel):
    decision: str
    note: str = ""


class ReleaseAssetIn(BaseModel):
    requested_scope: str


class ApprovalHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    approval_request_id: str
    version_id: str
    from_status: str | None
    to_status: str
    actor_id: str
    actor_role: str
    note: str
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_id: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    detail: str
    created_at: datetime
