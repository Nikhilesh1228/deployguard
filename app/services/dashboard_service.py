import json
from contextlib import suppress
from typing import cast

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.deployment import Deployment, DeploymentStatus
from app.models.incident import Incident, IncidentStatus
from app.schemas.deployment import DashboardSummary

CACHE_KEY = "deployguard:dashboard:v1"


def _redis() -> Redis | None:
    url = get_settings().redis_url
    return Redis.from_url(url, decode_responses=True, socket_timeout=0.2) if url else None


def get_dashboard(db: Session) -> DashboardSummary:
    client = _redis()
    if client:
        try:
            cached = cast(str | bytes | bytearray | None, client.get(CACHE_KEY))
            if cached:
                return DashboardSummary.model_validate_json(cached)
        except RedisError:
            pass

    total = int(db.scalar(select(func.count()).select_from(Deployment)) or 0)
    pending = int(
        db.scalar(
            select(func.count())
            .select_from(Deployment)
            .where(Deployment.status == DeploymentStatus.PENDING)
        )
        or 0
    )
    succeeded = int(
        db.scalar(
            select(func.count())
            .select_from(Deployment)
            .where(Deployment.status == DeploymentStatus.SUCCEEDED)
        )
        or 0
    )
    failed = int(
        db.scalar(
            select(func.count())
            .select_from(Deployment)
            .where(Deployment.status == DeploymentStatus.FAILED)
        )
        or 0
    )
    open_incidents = int(
        db.scalar(
            select(func.count())
            .select_from(Incident)
            .where(Incident.status != IncidentStatus.RESOLVED)
        )
        or 0
    )
    completed = succeeded + failed
    summary = DashboardSummary(
        total_deployments=total,
        pending_approvals=pending,
        successful_deployments=succeeded,
        failed_deployments=failed,
        open_incidents=open_incidents,
        deployment_success_rate=round((succeeded / completed) * 100, 2) if completed else 0.0,
    )
    if client:
        with suppress(RedisError):
            client.setex(CACHE_KEY, 30, json.dumps(summary.model_dump()))
    return summary


def invalidate_dashboard() -> None:
    client = _redis()
    if client:
        with suppress(RedisError):
            client.delete(CACHE_KEY)
