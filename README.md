# DeployGuard: AI-Enabled Cloud Governance & Incident Management API

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-JSON--RPC%202.0-111827?style=flat)](https://modelcontextprotocol.io/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Enabled-326CE5?style=flat&logo=kubernetes&logoColor=white)](https://kubernetes.io/)
[![Terraform](https://img.shields.io/badge/Terraform-IaC-7B42BC?style=flat&logo=terraform&logoColor=white)](https://www.terraform.io/)
[![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)

DeployGuard is a cloud-native deployment governance and incident management API featuring strict rollout state machines, immutable rollbacks, Kubernetes/ArgoCD manifests, AWS Terraform IaC, Prometheus/Grafana observability, and an **SRE Agentic AI layer** with **runbook RAG, an MCP server, modular skills, pre/post execution hooks, Human-in-the-Loop (HITL) approval gates, and automated evals**.

---

## 📌 Project Architecture

```text
Operator / Approver / Incident Manager / MCP Host
  ├── REST Governance & Incidents (/api/v1/deployments/*, /api/v1/incidents/*)
  ├── MCP JSON-RPC 2.0 (/api/v1/mcp or stdio: python -m app.ai.mcp_server)
  └── SRE Copilot & Runbook RAG (/api/v1/ai/*)
         │
         ▼
  [ Skills Registry ] ──▶ [ Pre-Hooks: Injection Guard, RBAC, HITL Gate ]
         │                                   │ (prod / risk >= 70 / prod rollback)
         ▼                                   ▼
  [ Typed Tools & RAG ]             [ PendingAction Queue ]
         │                                   │
         ▼                                   ▼
  [ Post-Hooks: Citation Check + PII-Redacted Audit Log ] ◀── Approver HITL Decision
         │
         ▼
  PostgreSQL (Deployments, Incidents, Audit) │ Redis (Cache) │ Prometheus / Grafana
  Kubernetes (HPA, Ingress, NetworkPolicy, PDB) │ ArgoCD │ AWS Terraform IaC
```

- **Deployment & Incident State Machines:** Enforces `Pending -> Approved -> InProgress -> Succeeded/Failed -> RolledBack` transitions (`409` on invalid moves) and retains incidents across deployment lifecycle changes.
- **Agentic SRE & Governance (`app/ai/`):**
  - **Runbook & Incident RAG (`app/ai/rag.py`):** TF-IDF cosine retrieval across SRE runbooks plus live `Deployment` and `Incident` records with verified citations and calibrated abstention.
  - **Skills & Typed Tool Calling (`app/ai/skills.py`, `app/ai/tools.py`, `app/ai/agent.py`):** 3 skills (`release-governance`, `incident-triage`, `ops-observability`) with 6 Pydantic-validated tools.
  - **Pre/Post Execution Hooks (`app/ai/hooks.py`):** Prompt-injection & SQL blocking, strict role gating (`approver` vs `operator` vs `incident_manager`), HITL gating, citation grounding, and PII/token-redacted audit logs.
  - **Human-in-the-Loop (`PendingAction`):** `production` or `risk_score >= 70` deployment approvals and `production` rollbacks pause in `pending_approval` until explicitly signed off via `/api/v1/ai/hitl/{action_id}/decision`.
  - **MCP Server (`app/ai/mcp_server.py`):** JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`) over `POST /api/v1/mcp` and stdio.

---

## ✨ Key Endpoints

| Area | Endpoint / Interface | Purpose |
| :--- | :--- | :--- |
| **Deployments & Incidents** | `/api/v1/deployments/*`, `/api/v1/incidents/*`, `/api/v1/dashboard` | Rollout approvals, rollbacks, incident triage, metrics |
| **SRE Runbook RAG** | `POST /api/v1/ai/rag/ask` | Grounded answers across runbooks, deployments, and incidents |
| **Copilot & Skills** | `POST /api/v1/ai/copilot`, `GET /api/v1/ai/skills` | Skill-scoped tool calling with pre/post hooks |
| **HITL & Audit** | `GET /api/v1/ai/hitl/pending`, `POST /api/v1/ai/hitl/{id}/decision`, `GET /api/v1/ai/audit` | High-risk approval queue and PII-redacted audit trail |
| **MCP Server** | `POST /api/v1/mcp` / `python -m app.ai.mcp_server` | Model Context Protocol JSON-RPC 2.0 tools & resources |

---

## 🛠️ Tech Stack
- **Backend API:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic
- **SRE AI & Evals:** MCP (JSON-RPC 2.0), TF-IDF RAG, Skills, Pre/Post Hooks, HITL, Pytest Evals
- **Database & Cache:** PostgreSQL, Redis
- **Cloud & Observability:** Docker, Kubernetes, ArgoCD, AWS Terraform IaC, Prometheus, Grafana, GitHub Actions CI
- **Code Quality:** Ruff, Mypy (strict), Pytest

---

## 🚀 Quick Start

```bash
git clone https://github.com/Nikhilesh1228/deployguard.git
cd deployguard
python -m venv .venv
.venv\Scripts\activate  # or: source .venv/bin/activate
pip install -e ".[dev]"

alembic upgrade head
ruff check .
mypy app
pytest
```

### Kubernetes & Docker Compose
```bash
cp .env.example .env
docker compose up --build -d
kubectl apply -f deploy/k8s/
```
