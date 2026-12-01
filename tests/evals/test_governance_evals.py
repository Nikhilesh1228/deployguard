from app.ai.evals import run_eval_suite
from app.core.security import Principal
from app.db.session import SessionLocal
from tests.test_ai_mcp_hitl import _seed_governance_data


def test_automated_governance_eval_suite(client, auth_headers):
    staging, prod_pending, prod_bad, incident = _seed_governance_data(client, auth_headers)

    with SessionLocal() as db:
        report = run_eval_suite(
            db,
            operator=Principal(username="ops-eval", roles=["operator", "incident_manager"]),
            approver=Principal(
                username="admin", roles=["operator", "approver", "incident_manager"]
            ),
            staging_dep_id=staging["id"],
            prod_dep_id=prod_pending["id"],
            prod_failed_id=prod_bad["id"],
            incident_id=incident["id"],
        )

    assert report.passed_cases == report.total_cases
    assert report.tool_accuracy == 1.0
    assert report.rag_groundedness == 1.0
    assert report.hook_block_rate == 1.0
    assert report.hitl_accuracy == 1.0
    assert report.p95_latency_ms < 500.0
