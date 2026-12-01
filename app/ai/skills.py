from dataclasses import dataclass

from app.schemas.ai import SkillSummary


@dataclass(frozen=True)
class SkillDefinition:
    name: str
    description: str
    allowed_roles: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    hitl_tools: tuple[str, ...]
    guidance: str


SKILLS: dict[str, SkillDefinition] = {
    "release-governance": SkillDefinition(
        name="release-governance",
        description="Inspect deployments, approve releases, and trigger rollbacks with HITL.",
        allowed_roles=("operator", "approver", "incident_manager"),
        allowed_tools=("get_deployment_status", "approve_deployment", "trigger_rollback"),
        hitl_tools=("approve_deployment", "trigger_rollback"),
        guidance="Production or high-risk changes require HITL approver sign-off.",
    ),
    "incident-triage": SkillDefinition(
        name="incident-triage",
        description="Search SRE runbooks, deployment history, and acknowledge open incidents.",
        allowed_roles=("operator", "approver", "incident_manager"),
        allowed_tools=("query_sre_runbooks", "acknowledge_incident"),
        hitl_tools=(),
        guidance="Always ground incident root causes in real deployment records and runbooks.",
    ),
    "ops-observability": SkillDefinition(
        name="ops-observability",
        description="Summarize active deployment governance metrics and open incidents.",
        allowed_roles=("operator", "approver", "incident_manager"),
        allowed_tools=("get_governance_summary", "query_sre_runbooks"),
        hitl_tools=(),
        guidance="Report live PostgreSQL deployment and incident counts accurately.",
    ),
}


def list_skills() -> list[SkillSummary]:
    return [
        SkillSummary(
            name=skill.name,
            description=skill.description,
            allowed_roles=list(skill.allowed_roles),
            allowed_tools=list(skill.allowed_tools),
            hitl_tools=list(skill.hitl_tools),
        )
        for skill in SKILLS.values()
    ]


def resolve_skill_for_tool(tool_name: str, preferred_skill: str | None = None) -> SkillDefinition:
    if preferred_skill is not None:
        skill = SKILLS.get(preferred_skill)
        if skill is None:
            raise ValueError(f"Unknown skill: {preferred_skill}")
        if tool_name not in skill.allowed_tools:
            raise PermissionError(
                f"Tool '{tool_name}' is not permitted inside skill '{preferred_skill}'"
            )
        return skill

    for skill in SKILLS.values():
        if tool_name in skill.allowed_tools:
            return skill
    raise ValueError(f"No skill owns tool: {tool_name}")
