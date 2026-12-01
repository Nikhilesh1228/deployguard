import re
from typing import Any

from sqlalchemy.orm import Session

from app.ai.hooks import contains_prompt_injection, run_post_hooks
from app.ai.skills import SKILLS
from app.ai.tools import execute_tool
from app.core.security import Principal
from app.schemas.ai import CopilotResponse, HookEvent, ToolCallRecord

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)


def route_intent(message: str) -> tuple[str, dict[str, Any]]:
    lowered = message.lower()
    ids = _UUID_RE.findall(message)

    if any(word in lowered for word in ("rollback", "roll back")) and ids:
        return "trigger_rollback", {"deployment_id": ids[0]}

    if "approve" in lowered and ids:
        return "approve_deployment", {"deployment_id": ids[0]}

    if "acknowledge" in lowered and ids:
        return "acknowledge_incident", {"incident_id": ids[0]}

    if any(word in lowered for word in ("deployment status", "check deployment", "inspect")) and (
        ids
    ):
        return "get_deployment_status", {"deployment_id": ids[0]}

    if any(word in lowered for word in ("summary", "overview", "open incidents", "dashboard")):
        return "get_governance_summary", {}

    return "query_sre_runbooks", {"query": message, "limit": 3}


def run_copilot(
    db: Session,
    *,
    principal: Principal,
    message: str,
    preferred_skill: str | None = None,
) -> CopilotResponse:
    if contains_prompt_injection(message):
        skill = SKILLS["incident-triage"]
        reason = "Blocked by prompt-injection security hook"
        hook_ev = HookEvent(
            stage="pre",
            hook="pii_and_injection_guard",
            allowed=False,
            detail=reason,
        )
        post = run_post_hooks(
            db,
            principal=principal,
            skill=skill,
            tool_name="copilot_router",
            arguments={"message": message},
            result={"blocked": True},
            allowed=False,
            reason=reason,
            latency_ms=0.1,
        )
        return CopilotResponse(
            answer=reason,
            tool_call=ToolCallRecord(
                skill=skill.name,
                tool="copilot_router",
                arguments={"message": "[REDACTED_INJECTION]"},
                status="blocked",
                latency_ms=0.1,
            ),
            hooks=[hook_ev, *post],
            result={"blocked": True, "reason": reason},
        )

    tool_name, args = route_intent(message)
    execution = execute_tool(
        db,
        principal=principal,
        tool_name=tool_name,
        raw_arguments=args,
        preferred_skill=preferred_skill,
    )

    if execution.tool_call.status == "blocked":
        answer = str(execution.result.get("reason", "Action blocked by policy hook."))
    elif execution.tool_call.status == "pending_approval":
        answer = (
            "Release action queued for Human-in-the-Loop approval "
            f"(pending_action_id={execution.pending_action_id})."
        )
    elif tool_name == "query_sre_runbooks":
        answer = str(execution.result.get("answer", "Retrieved grounded SRE runbook guidance."))
    else:
        answer = f"Executed '{tool_name}' successfully."

    return CopilotResponse(
        answer=answer,
        tool_call=execution.tool_call,
        hooks=execution.hooks,
        result=execution.result,
        pending_action_id=execution.pending_action_id,
    )
