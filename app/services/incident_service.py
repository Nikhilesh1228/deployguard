from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.incident import Incident, IncidentStatus
from app.schemas.incident import IncidentCreate


def create_incident(db: Session, payload: IncidentCreate) -> Incident:
    incident = Incident(**payload.model_dump())
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


def get_incident(db: Session, incident_id: str) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


def list_incidents(
    db: Session, *, limit: int, offset: int, incident_status: IncidentStatus | None
) -> tuple[list[Incident], int]:
    filters = [Incident.status == incident_status] if incident_status else []
    query = select(Incident).where(*filters).order_by(Incident.created_at.desc())
    count_query = select(func.count()).select_from(Incident).where(*filters)
    return list(db.scalars(query.limit(limit).offset(offset))), int(db.scalar(count_query) or 0)


def acknowledge_incident(db: Session, incident_id: str, owner: str) -> Incident:
    incident = get_incident(db, incident_id)
    if incident.status != IncidentStatus.OPEN:
        raise HTTPException(status_code=409, detail="Only open incidents can be acknowledged")
    incident.status = IncidentStatus.ACKNOWLEDGED
    incident.owner = owner
    incident.acknowledged_at = datetime.now(UTC)
    db.commit()
    db.refresh(incident)
    return incident


def resolve_incident(db: Session, incident_id: str) -> Incident:
    incident = get_incident(db, incident_id)
    if incident.status == IncidentStatus.RESOLVED:
        raise HTTPException(status_code=409, detail="Incident is already resolved")
    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(incident)
    return incident
