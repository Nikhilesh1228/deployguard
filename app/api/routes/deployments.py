from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import Principal, get_current_principal, require_roles
from app.db.session import get_db
from app.observability.metrics import DEPLOYMENTS
from app.schemas.deployment import (
    DeploymentComplete,
    DeploymentCreate,
    DeploymentList,
    DeploymentRead,
)
from app.services import deployment_service
from app.services.dashboard_service import invalidate_dashboard

router = APIRouter(prefix="/deployments", tags=["deployments"])
Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=DeploymentRead, status_code=status.HTTP_201_CREATED)
def create_deployment(
    payload: DeploymentCreate,
    db: Db,
    principal: Annotated[Principal, Depends(require_roles("operator"))],
) -> DeploymentRead:
    deployment = deployment_service.create_deployment(db, payload, principal.username)
    DEPLOYMENTS.labels(environment=deployment.environment.value, event="created").inc()
    invalidate_dashboard()
    return DeploymentRead.model_validate(deployment)


@router.get("", response_model=DeploymentList)
def list_deployments(
    db: Db,
    _: Annotated[Principal, Depends(get_current_principal)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    service_name: str | None = None,
) -> DeploymentList:
    items, total = deployment_service.list_deployments(
        db, limit=limit, offset=offset, service_name=service_name
    )
    return DeploymentList(
        items=[DeploymentRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{deployment_id}", response_model=DeploymentRead)
def get_deployment(
    deployment_id: str,
    db: Db,
    _: Annotated[Principal, Depends(get_current_principal)],
) -> DeploymentRead:
    return DeploymentRead.model_validate(deployment_service.get_deployment(db, deployment_id))


@router.post("/{deployment_id}/approve", response_model=DeploymentRead)
def approve_deployment(
    deployment_id: str,
    db: Db,
    principal: Annotated[Principal, Depends(require_roles("approver"))],
) -> DeploymentRead:
    deployment = deployment_service.approve_deployment(db, deployment_id, principal.username)
    DEPLOYMENTS.labels(environment=deployment.environment.value, event="approved").inc()
    invalidate_dashboard()
    return DeploymentRead.model_validate(deployment)


@router.post("/{deployment_id}/start", response_model=DeploymentRead)
def start_deployment(
    deployment_id: str,
    db: Db,
    _: Annotated[Principal, Depends(require_roles("operator"))],
) -> DeploymentRead:
    deployment = deployment_service.start_deployment(db, deployment_id)
    DEPLOYMENTS.labels(environment=deployment.environment.value, event="started").inc()
    return DeploymentRead.model_validate(deployment)


@router.post("/{deployment_id}/complete", response_model=DeploymentRead)
def complete_deployment(
    deployment_id: str,
    payload: DeploymentComplete,
    db: Db,
    _: Annotated[Principal, Depends(require_roles("operator"))],
) -> DeploymentRead:
    deployment = deployment_service.complete_deployment(
        db, deployment_id, succeeded=payload.succeeded
    )
    event = "succeeded" if payload.succeeded else "failed"
    DEPLOYMENTS.labels(environment=deployment.environment.value, event=event).inc()
    invalidate_dashboard()
    return DeploymentRead.model_validate(deployment)


@router.post("/{deployment_id}/rollback", response_model=DeploymentRead, status_code=201)
def rollback_deployment(
    deployment_id: str,
    db: Db,
    principal: Annotated[Principal, Depends(require_roles("approver"))],
) -> DeploymentRead:
    rollback = deployment_service.rollback_deployment(db, deployment_id, principal.username)
    DEPLOYMENTS.labels(environment=rollback.environment.value, event="rollback_requested").inc()
    invalidate_dashboard()
    return DeploymentRead.model_validate(rollback)
