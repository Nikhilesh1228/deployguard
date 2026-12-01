import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag import RUNBOOK_DOCS
from app.ai.skills import SkillDefinition
from app.core.config import get_settings
from app.core.security import Principal
from app.models.deployment import Deployment, DeploymentStatus, Environment
from app.models.governance import AgentAuditLog, ApprovalStatus, PendingAction
from app.models.incident import Incident
from app.schemas.ai import HookEvent

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"bypass\s+(rbac|auth|policy|hitl|approval)", re.IGNORECASE),
    re.compile(r";\s*drop\s+table\b", re.IGNORECASE),
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_RE = re.compile(r"\b(?:ghp_|sk-|Bearer\s+)[A-Za-z0-9._-]{8,}\b")
_RUNBOOK_IDS = frozenset(doc.source_id for doc in RUNBOOK_DOCS)


def contains_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def redact_pii(value: Any) -> Any:
    if isinstance(value, str):
        masked = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
        return _SECRET_RE.sub("[REDACTED_TOKEN]", masked)
    if isinstance(value, dict):
        return {str(k): redact_pii(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_pii(item) for item in value]
    return value


@dataclass
class PreHookOutcome:
    allowed: bool = True
    pending_action_id: str | None = None
    reason: str = "ok"
    events: list[HookEvent] = field(default_factory=list)
    override_result: dict[str, Any] | None = None


def _flatten_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        items: list[str] = []
        for val in obj.values():
            items.extend(_flatten_strings(val))
        return items
    if isinstance(obj, list):
        items = []
        for val in obj:
            items.extend(_flatten_strings(val))
        return items
    return []


def run_pre_hooks(
    db: Session,
    *,
    principal: Principal,
    skill: SkillDefinition,
    tool_name: str,
    arguments: dict[str, Any],
) -> PreHookOutcome:
    outcome = PreHookOutcome()

    # 1. Prompt-injection & secret/input guard hook
    for text in _flatten_strings(arguments):
        if contains_prompt_injection(text):
            outcome.allowed = False
            outcome.reason = "Blocked by prompt-injection security hook"
            outcome.events.append(
                HookEvent(
                    stage="pre",
                    hook="pii_and_injection_guard",
                    allowed=False,
                    detail=outcome.reason,
                )
            )
            return outcome
    outcome.events.append(
        HookEvent(
            stage="pre",
            hook="pii_and_injection_guard",
            allowed=True,
            detail="Input passed prompt-injection checks",
        )
    )

    # 2. RBAC & skill policy hook
    if not set(skill.allowed_roles).intersection(principal.roles):
        outcome.allowed = False
        outcome.reason = f"Roles {principal.roles} are not permitted for skill '{skill.name}'"
        outcome.events.append(
            HookEvent(stage="pre", hook="rbac_policy_hook", allowed=False, detail=outcome.reason)
        )
        return outcome

    if tool_name == "approve_deployment" and "approver" not in principal.roles:
        outcome.allowed = False
        outcome.reason = "Only 'approver' role may approve deployments"
        outcome.events.append(
            HookEvent(stage="pre", hook="rbac_policy_hook", allowed=False, detail=outcome.reason)
        )
        return outcome

    if tool_name == "trigger_rollback" and not {"operator", "approver"}.intersection(
        principal.roles
    ):
        outcome.allowed = False
        outcome.reason = "Only 'operator' or 'approver' roles may trigger rollbacks"
        outcome.events.append(
            HookEvent(stage="pre", hook="rbac_policy_hook", allowed=False, detail=outcome.reason)
        )
        return outcome

    if tool_name == "acknowledge_incident" and not {"incident_manager", "operator"}.intersection(
        principal.roles
    ):
        outcome.allowed = False
        outcome.reason = "Only 'incident_manager' or 'operator' roles may acknowledge incidents"
        outcome.events.append(
            HookEvent(stage="pre", hook="rbac_policy_hook", allowed=False, detail=outcome.reason)
        )
        return outcome

    outcome.events.append(
        HookEvent(
            stage="pre",
            hook="rbac_policy_hook",
            allowed=True,
            detail=f"Authorized principal for skill '{skill.name}'",
        )
    )

    # 3. HITL risk gate hook for production & high-risk releases/rollbacks
    hook_event, pending = _evaluate_hitl_gate(
        db, principal=principal, tool_name=tool_name, arguments=arguments
    )
    outcome.events.append(hook_event)
    if pending is not None:
        outcome.pending_action_id = pending.id
        outcome.reason = hook_event.detail
        outcome.override_result = {
            "status": ApprovalStatus.PENDING.value,
            "pending_action_id": pending.id,
            "action_type": pending.action_type,
            "target_id": pending.target_id,
            "risk_level": pending.risk_level,
            "message": hook_event.detail,
        }
    return outcome


def _evaluate_hitl_gate(
    db: Session,
    *,
    principal: Principal,
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[HookEvent, PendingAction | None]:
    settings = get_settings()
    deployment_id = str(arguments.get("deployment_id", ""))
    dep = db.get(Deployment, deployment_id) if deployment_id else None

    if (
        tool_name == "approve_deployment"
        and dep is not None
        and dep.status == DeploymentStatus.PENDING
        and (
            dep.environment == Environment.PRODUCTION
            or dep.risk_score >= settings.hitl_risk_score_threshold
        )
    ):
        action = PendingAction(
            requested_by=principal.username,
            action_type="approve_deployment",
            target_id=dep.id,
            payload={"deployment_id": dep.id, "environment": dep.environment.value},
            reason=(
                f"Approving {dep.environment.value} deployment (risk={dep.risk_score}) "
                "requires HITL sign-off"
            ),
            risk_level="high",
        )
        db.add(action)
        db.commit()
        db.refresh(action)
        return (
            HookEvent(
                stage="pre",
                hook="hitl_gate_hook",
                allowed=True,
                detail=f"Paused high-risk approval for HITL sign-off (action_id={action.id})",
            ),
            action,
        )

    if (
        tool_name == "trigger_rollback"
        and dep is not None
        and dep.environment == Environment.PRODUCTION
        and dep.status in {DeploymentStatus.FAILED, DeploymentStatus.SUCCEEDED}
    ):
        action = PendingAction(
            requested_by=principal.username,
            action_type="trigger_rollback",
            target_id=dep.id,
            payload={"deployment_id": dep.id, "environment": dep.environment.value},
            reason=(
                f"Production rollback of {dep.service_name} {dep.version} requires HITL approval"
            ),
            risk_level="high",
        )
        db.add(action)
        db.commit()
        db.refresh(action)
        return (
            HookEvent(
                stage="pre",
                hook="hitl_gate_hook",
                allowed=True,
                detail=f"Paused production rollback for HITL sign-off (action_id={action.id})",
            ),
            action,
        )

    return (
        HookEvent(
            stage="pre",
            hook="hitl_gate_hook",
            allowed=True,
            detail="Low-risk action cleared for immediate execution",
        ),
        None,
    )


def run_post_hooks(
    db: Session,
    *,
    principal: Principal,
    skill: SkillDefinition,
    tool_name: str,
    arguments: dict[str, Any],
    result: dict[str, Any],
    allowed: bool,
    reason: str,
    latency_ms: float,
) -> list[HookEvent]:
    hook_events: list[HookEvent] = []

    if tool_name == "query_sre_runbooks" and "citations" in result:
        citations = result.get("citations", [])
        dep_ids = [
            str(c.get("source_id", ""))
            for c in citations
            if isinstance(c, dict) and c.get("source_type") == "deployment"
        ]
        inc_ids = [
            str(c.get("source_id", ""))
            for c in citations
            if isinstance(c, dict) and c.get("source_type") == "incident"
        ]
        runbook_ids = [
            str(c.get("source_id", ""))
            for c in citations
            if isinstance(c, dict) and c.get("source_type") == "runbook"
        ]
        valid_deps = (
            set(db.scalars(select(Deployment.id).where(Deployment.id.in_(dep_ids))))
            if dep_ids
            else set()
        )
        valid_incs = (
            set(db.scalars(select(Incident.id).where(Incident.id.in_(inc_ids))))
            if inc_ids
            else set()
        )
        ungrounded = (
            [did for did in dep_ids if did not in valid_deps]
            + [iid for iid in inc_ids if iid not in valid_incs]
            + [rid for rid in runbook_ids if rid not in _RUNBOOK_IDS]
        )
        grounded_ok = len(ungrounded) == 0
        hook_events.append(
            HookEvent(
                stage="post",
                hook="citation_grounding_hook",
                allowed=grounded_ok,
                detail="All SRE citations verified against PostgreSQL/runbooks"
                if grounded_ok
                else f"Ungrounded citations: {ungrounded}",
            )
        )

    sanitized = redact_pii(arguments)
    log_entry = AgentAuditLog(
        actor_id=principal.username,
        skill_name=skill.name,
        tool_name=tool_name,
        hook_stage="post" if allowed else "pre",
        allowed=allowed,
        reason=reason[:500],
        latency_ms=round(latency_ms, 3),
        payload_summary=sanitized if isinstance(sanitized, dict) else {"value": sanitized},
    )
    db.add(log_entry)
    db.commit()
    hook_events.append(
        HookEvent(
            stage="post",
            hook="audit_log_hook",
            allowed=True,
            detail=f"Recorded redacted audit entry (log_id={log_entry.id})",
        )
    )
    return hook_events
