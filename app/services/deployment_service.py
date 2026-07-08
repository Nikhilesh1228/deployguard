from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.deployment import Deployment, DeploymentStatus
from app.schemas.deployment import DeploymentCreate


def create_deployment(db: Session, payload: DeploymentCreate, requested_by: str) -> Deployment:
    deployment = Deployment(
        service_name=payload.service_name,
        environment=payload.environment,
        version=payload.version,
        commit_sha=payload.commit_sha,
        change_summary=payload.change_summary,
        risk_score=payload.risk_score,
        extra_metadata=payload.metadata,
        requested_by=requested_by,
    )
    db.add(deployment)
    db.commit()
    db.refresh(deployment)
    return deployment


def get_deployment(db: Session, deployment_id: str) -> Deployment:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found")
    return deployment


def list_deployments(
    db: Session, *, limit: int, offset: int, service_name: str | None
) -> tuple[list[Deployment], int]:
    filters = []
    if service_name:
        filters.append(Deployment.service_name == service_name)
    query = select(Deployment).where(*filters).order_by(Deployment.created_at.desc())
    count_query = select(func.count()).select_from(Deployment).where(*filters)
    return list(db.scalars(query.limit(limit).offset(offset))), int(db.scalar(count_query) or 0)


def approve_deployment(db: Session, deployment_id: str, approved_by: str) -> Deployment:
    deployment = get_deployment(db, deployment_id)
    if deployment.status != DeploymentStatus.PENDING:
        raise HTTPException(status_code=409, detail="Only pending deployments can be approved")
    deployment.status = DeploymentStatus.APPROVED
    deployment.approved_by = approved_by
    deployment.approved_at = datetime.now(UTC)
    db.commit()
    db.refresh(deployment)
    return deployment


def start_deployment(db: Session, deployment_id: str) -> Deployment:
    deployment = get_deployment(db, deployment_id)
    if deployment.status != DeploymentStatus.APPROVED:
        raise HTTPException(status_code=409, detail="Deployment must be approved before start")
    deployment.status = DeploymentStatus.IN_PROGRESS
    deployment.started_at = datetime.now(UTC)
    db.commit()
    db.refresh(deployment)
    return deployment


def complete_deployment(db: Session, deployment_id: str, *, succeeded: bool) -> Deployment:
    deployment = get_deployment(db, deployment_id)
    if deployment.status != DeploymentStatus.IN_PROGRESS:
        raise HTTPException(status_code=409, detail="Only in-progress deployments can complete")
    deployment.status = DeploymentStatus.SUCCEEDED if succeeded else DeploymentStatus.FAILED
    deployment.finished_at = datetime.now(UTC)
    db.commit()
    db.refresh(deployment)
    return deployment


def rollback_deployment(db: Session, deployment_id: str, requested_by: str) -> Deployment:
    failed = get_deployment(db, deployment_id)
    if failed.status not in {DeploymentStatus.FAILED, DeploymentStatus.SUCCEEDED}:
        raise HTTPException(status_code=409, detail="Only completed deployments can be rolled back")

    previous = db.scalar(
        select(Deployment)
        .where(
            Deployment.service_name == failed.service_name,
            Deployment.environment == failed.environment,
            Deployment.status == DeploymentStatus.SUCCEEDED,
            Deployment.id != failed.id,
            Deployment.created_at < failed.created_at,
        )
        .order_by(Deployment.created_at.desc())
        .limit(1)
    )
    if previous is None:
        raise HTTPException(status_code=409, detail="No previous successful version is available")

    failed.status = DeploymentStatus.ROLLED_BACK
    rollback = Deployment(
        service_name=failed.service_name,
        environment=failed.environment,
        version=previous.version,
        commit_sha=previous.commit_sha,
        requested_by=requested_by,
        change_summary=f"Rollback {failed.version} to {previous.version}",
        risk_score=failed.risk_score,
        rollback_of_id=failed.id,
        extra_metadata={"source_deployment_id": previous.id},
    )
    db.add(rollback)
    db.commit()
    db.refresh(rollback)
    return rollback
