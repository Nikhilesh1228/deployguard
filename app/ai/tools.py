from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import rag
from app.ai.hooks import run_post_hooks, run_pre_hooks
from app.ai.skills import resolve_skill_for_tool
from app.core.security import Principal
from app.models.deployment import Deployment, DeploymentStatus
from app.models.governance import AgentAuditLog, ApprovalStatus, PendingAction
from app.models.incident import Incident, IncidentStatus
from app.schemas.ai import HookEvent, ToolCallRecord
from app.services import deployment_service, incident_service


class GetDeploymentStatusArgs(BaseModel):
    deployment_id: str = Field(min_length=4, max_length=64)


class ApproveDeploymentArgs(BaseModel):
    deployment_id: str = Field(min_length=4, max_length=64)


class TriggerRollbackArgs(BaseModel):
    deployment_id: str = Field(min_length=4, max_length=64)


class QuerySreRunbooksArgs(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    service_name: str | None = None
    limit: int = Field(default=3, ge=1, le=10)


class AcknowledgeIncidentArgs(BaseModel):
    incident_id: str = Field(min_length=4, max_length=64)


class GetGovernanceSummaryArgs(BaseModel):
    service_name: str | None = None


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[Session, Principal, BaseModel], dict[str, Any]]
    read_only: bool = True


@dataclass
class ToolExecutionResult:
    tool_call: ToolCallRecord
    hooks: list[HookEvent]
    result: dict[str, Any]
    pending_action_id: str | None = None


def _handle_get_deployment_status(
    db: Session, _principal: Principal, args: BaseModel
) -> dict[str, Any]:
    parsed = GetDeploymentStatusArgs.model_validate(args)
    dep = deployment_service.get_deployment(db, parsed.deployment_id)
    return {
        "deployment_id": dep.id,
        "service_name": dep.service_name,
        "environment": dep.environment.value,
        "version": dep.version,
        "status": dep.status.value,
        "risk_score": dep.risk_score,
        "approved_by": dep.approved_by,
    }


def _handle_approve_deployment(
    db: Session, principal: Principal, args: BaseModel
) -> dict[str, Any]:
    parsed = ApproveDeploymentArgs.model_validate(args)
    dep = deployment_service.approve_deployment(db, parsed.deployment_id, principal.username)
    return {
        "deployment_id": dep.id,
        "status": dep.status.value,
        "approved_by": dep.approved_by,
    }


def _handle_trigger_rollback(db: Session, principal: Principal, args: BaseModel) -> dict[str, Any]:
    parsed = TriggerRollbackArgs.model_validate(args)
    rollback = deployment_service.rollback_deployment(db, parsed.deployment_id, principal.username)
    return {
        "rollback_deployment_id": rollback.id,
        "rollback_of_id": rollback.rollback_of_id,
        "version": rollback.version,
        "status": rollback.status.value,
    }


def _handle_query_sre_runbooks(
    db: Session, _principal: Principal, args: BaseModel
) -> dict[str, Any]:
    parsed = QuerySreRunbooksArgs.model_validate(args)
    res = rag.query_sre_runbooks(
        db, query=parsed.query, service_name=parsed.service_name, limit=parsed.limit
    )
    return res.model_dump(mode="json")


def _handle_acknowledge_incident(
    db: Session, principal: Principal, args: BaseModel
) -> dict[str, Any]:
    parsed = AcknowledgeIncidentArgs.model_validate(args)
    inc = incident_service.acknowledge_incident(db, parsed.incident_id, principal.username)
    return {
        "incident_id": inc.id,
        "status": inc.status.value,
        "owner": inc.owner,
    }


def _handle_get_governance_summary(
    db: Session, _principal: Principal, args: BaseModel
) -> dict[str, Any]:
    parsed = GetGovernanceSummaryArgs.model_validate(args)
    dep_q = select(func.count()).select_from(Deployment)
    inc_q = select(func.count()).select_from(Incident).where(Incident.status == IncidentStatus.OPEN)
    pending_q = (
        select(func.count())
        .select_from(Deployment)
        .where(Deployment.status == DeploymentStatus.PENDING)
    )
    if parsed.service_name:
        dep_q = dep_q.where(Deployment.service_name == parsed.service_name)
        inc_q = inc_q.where(Incident.service_name == parsed.service_name)
        pending_q = pending_q.where(Deployment.service_name == parsed.service_name)
    return {
        "total_deployments": int(db.scalar(dep_q) or 0),
        "pending_deployments": int(db.scalar(pending_q) or 0),
        "open_incidents": int(db.scalar(inc_q) or 0),
    }


TOOL_REGISTRY: dict[str, ToolDefinition] = {
    "get_deployment_status": ToolDefinition(
        name="get_deployment_status",
        description="Inspect deployment status, environment, version, and risk score.",
        args_model=GetDeploymentStatusArgs,
        handler=_handle_get_deployment_status,
        read_only=True,
    ),
    "approve_deployment": ToolDefinition(
        name="approve_deployment",
        description=(
            "Approve a pending deployment; production or risk >= 70 pauses for HITL sign-off."
        ),
        args_model=ApproveDeploymentArgs,
        handler=_handle_approve_deployment,
        read_only=False,
    ),
    "trigger_rollback": ToolDefinition(
        name="trigger_rollback",
        description=(
            "Roll back a completed deployment; production rollbacks pause for HITL sign-off."
        ),
        args_model=TriggerRollbackArgs,
        handler=_handle_trigger_rollback,
        read_only=False,
    ),
    "query_sre_runbooks": ToolDefinition(
        name="query_sre_runbooks",
        description="Search SRE runbooks, deployment history, and incident records via RAG.",
        args_model=QuerySreRunbooksArgs,
        handler=_handle_query_sre_runbooks,
        read_only=True,
    ),
    "acknowledge_incident": ToolDefinition(
        name="acknowledge_incident",
        description="Acknowledge an open incident and assign the current principal as owner.",
        args_model=AcknowledgeIncidentArgs,
        handler=_handle_acknowledge_incident,
        read_only=False,
    ),
    "get_governance_summary": ToolDefinition(
        name="get_governance_summary",
        description="Retrieve live deployment counts, pending approvals, and open incidents.",
        args_model=GetGovernanceSummaryArgs,
        handler=_handle_get_governance_summary,
        read_only=True,
    ),
}


def list_tool_schemas() -> list[dict[str, Any]]:
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": tool.args_model.model_json_schema(),
        }
        for tool in TOOL_REGISTRY.values()
    ]


def execute_tool(
    db: Session,
    *,
    principal: Principal,
    tool_name: str,
    raw_arguments: dict[str, Any],
    preferred_skill: str | None = None,
) -> ToolExecutionResult:
    started = perf_counter()
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        raise ValueError(f"Unknown tool: {tool_name}")

    skill = resolve_skill_for_tool(tool_name, preferred_skill=preferred_skill)
    try:
        validated_args = tool.args_model.model_validate(raw_arguments)
    except ValidationError as exc:
        raise ValueError(f"Invalid arguments for '{tool_name}': {exc}") from exc

    arg_dict = validated_args.model_dump(mode="json")
    pre = run_pre_hooks(
        db,
        principal=principal,
        skill=skill,
        tool_name=tool_name,
        arguments=arg_dict,
    )
    if not pre.allowed:
        latency_ms = (perf_counter() - started) * 1000
        post_events = run_post_hooks(
            db,
            principal=principal,
            skill=skill,
            tool_name=tool_name,
            arguments=arg_dict,
            result={"blocked": True, "reason": pre.reason},
            allowed=False,
            reason=pre.reason,
            latency_ms=latency_ms,
        )
        return ToolExecutionResult(
            tool_call=ToolCallRecord(
                skill=skill.name,
                tool=tool_name,
                arguments=arg_dict,
                status="blocked",
                latency_ms=round(latency_ms, 3),
            ),
            hooks=[*pre.events, *post_events],
            result={"blocked": True, "reason": pre.reason},
        )

    if pre.override_result is not None and pre.pending_action_id is not None:
        latency_ms = (perf_counter() - started) * 1000
        post_events = run_post_hooks(
            db,
            principal=principal,
            skill=skill,
            tool_name=tool_name,
            arguments=arg_dict,
            result=pre.override_result,
            allowed=True,
            reason=pre.reason,
            latency_ms=latency_ms,
        )
        return ToolExecutionResult(
            tool_call=ToolCallRecord(
                skill=skill.name,
                tool=tool_name,
                arguments=arg_dict,
                status="pending_approval",
                latency_ms=round(latency_ms, 3),
            ),
            hooks=[*pre.events, *post_events],
            result=pre.override_result,
            pending_action_id=pre.pending_action_id,
        )

    output = tool.handler(db, principal, validated_args)
    latency_ms = (perf_counter() - started) * 1000
    post_events = run_post_hooks(
        db,
        principal=principal,
        skill=skill,
        tool_name=tool_name,
        arguments=arg_dict,
        result=output,
        allowed=True,
        reason="executed",
        latency_ms=latency_ms,
    )
    return ToolExecutionResult(
        tool_call=ToolCallRecord(
            skill=skill.name,
            tool=tool_name,
            arguments=arg_dict,
            status="executed",
            latency_ms=round(latency_ms, 3),
        ),
        hooks=[*pre.events, *post_events],
        result=output,
    )


def list_pending_actions(db: Session, status_filter: str | None = None) -> list[PendingAction]:
    stmt = select(PendingAction).order_by(PendingAction.created_at.desc())
    if status_filter:
        stmt = stmt.where(PendingAction.status == status_filter)
    return list(db.scalars(stmt))


def list_audit_logs(db: Session, limit: int = 50) -> list[AgentAuditLog]:
    return list(
        db.scalars(select(AgentAuditLog).order_by(AgentAuditLog.created_at.desc()).limit(limit))
    )


def decide_hitl_action(
    db: Session,
    *,
    reviewer: Principal,
    action_id: str,
    approve: bool,
    note: str = "",
) -> PendingAction:
    action = db.scalar(select(PendingAction).where(PendingAction.id == action_id).with_for_update())
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Pending action not found"
        )
    if action.status != ApprovalStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action already '{action.status}'",
        )

    action.reviewed_by = reviewer.username
    action.review_note = note or ("approved" if approve else "rejected")
    action.reviewed_at = datetime.now(UTC)

    if approve:
        if action.action_type == "approve_deployment":
            deployment_service.approve_deployment(db, action.target_id, reviewer.username)
        elif action.action_type == "trigger_rollback":
            deployment_service.rollback_deployment(db, action.target_id, reviewer.username)
        action.status = ApprovalStatus.APPROVED.value
    else:
        action.status = ApprovalStatus.REJECTED.value

    db.add(
        AgentAuditLog(
            actor_id=reviewer.username,
            skill_name="hitl-review",
            tool_name=action.action_type,
            hook_stage="hitl",
            allowed=approve,
            reason=f"HITL {action.status}: {action.review_note}",
            latency_ms=0.0,
            payload_summary={"action_id": action.id, "target_id": action.target_id},
        )
    )
    db.commit()
    db.refresh(action)
    return action
