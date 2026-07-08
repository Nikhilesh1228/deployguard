from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import Principal, get_current_principal, require_roles
from app.db.session import get_db
from app.models.incident import IncidentStatus
from app.observability.metrics import OPEN_INCIDENTS
from app.schemas.incident import IncidentCreate, IncidentList, IncidentRead
from app.services import incident_service
from app.services.dashboard_service import invalidate_dashboard

router = APIRouter(prefix="/incidents", tags=["incidents"])
Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    db: Db,
    _: Annotated[Principal, Depends(require_roles("operator", "incident_manager"))],
) -> IncidentRead:
    incident = incident_service.create_incident(db, payload)
    OPEN_INCIDENTS.inc()
    invalidate_dashboard()
    return IncidentRead.model_validate(incident)


@router.get("", response_model=IncidentList)
def list_incidents(
    db: Db,
    _: Annotated[Principal, Depends(get_current_principal)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    incident_status: IncidentStatus | None = None,
) -> IncidentList:
    items, total = incident_service.list_incidents(
        db, limit=limit, offset=offset, incident_status=incident_status
    )
    return IncidentList(
        items=[IncidentRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/{incident_id}/acknowledge", response_model=IncidentRead)
def acknowledge_incident(
    incident_id: str,
    db: Db,
    principal: Annotated[Principal, Depends(require_roles("incident_manager"))],
) -> IncidentRead:
    incident = incident_service.acknowledge_incident(db, incident_id, principal.username)
    return IncidentRead.model_validate(incident)


@router.post("/{incident_id}/resolve", response_model=IncidentRead)
def resolve_incident(
    incident_id: str,
    db: Db,
    _: Annotated[Principal, Depends(require_roles("incident_manager"))],
) -> IncidentRead:
    incident = incident_service.resolve_incident(db, incident_id)
    OPEN_INCIDENTS.dec()
    invalidate_dashboard()
    return IncidentRead.model_validate(incident)
