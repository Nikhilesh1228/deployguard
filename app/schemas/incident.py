from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.incident import IncidentSeverity, IncidentStatus


class IncidentCreate(BaseModel):
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=5, max_length=4000)
    severity: IncidentSeverity
    service_name: str = Field(min_length=2, max_length=120)
    deployment_id: str | None = None


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    severity: IncidentSeverity
    status: IncidentStatus
    service_name: str
    owner: str | None
    deployment_id: str | None
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None


class IncidentList(BaseModel):
    items: list[IncidentRead]
    total: int
    limit: int
    offset: int
