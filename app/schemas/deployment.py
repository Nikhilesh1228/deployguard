from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.deployment import DeploymentStatus, Environment


class DeploymentCreate(BaseModel):
    service_name: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]+$")
    environment: Environment
    version: str = Field(min_length=1, max_length=80)
    commit_sha: str = Field(min_length=7, max_length=64)
    change_summary: str = Field(min_length=5, max_length=2000)
    risk_score: int = Field(default=0, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DeploymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    service_name: str
    environment: Environment
    version: str
    commit_sha: str
    status: DeploymentStatus
    requested_by: str
    approved_by: str | None
    change_summary: str
    risk_score: int
    rollback_of_id: str | None
    extra_metadata: dict[str, Any] = Field(serialization_alias="metadata")
    created_at: datetime
    approved_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None


class DeploymentComplete(BaseModel):
    succeeded: bool


class DeploymentList(BaseModel):
    items: list[DeploymentRead]
    total: int
    limit: int
    offset: int


class DashboardSummary(BaseModel):
    total_deployments: int
    pending_approvals: int
    successful_deployments: int
    failed_deployments: int
    open_incidents: int
    deployment_success_rate: float
