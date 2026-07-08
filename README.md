# DeployGuard

[![CI](https://github.com/Nikhilesh1228/deployguard/actions/workflows/ci.yml/badge.svg)](https://github.com/Nikhilesh1228/deployguard/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

DeployGuard is an original cloud-native backend for controlling application deployments
and coordinating incidents. It models approval gates, state-safe deployment transitions,
version rollback, incident ownership, operational dashboards, and role-based access in a
single documented REST API.

The repository demonstrates Python backend engineering together with the delivery and
operational practices expected around the service: migrations, caching, metrics, tests,
containers, CI/CD, Kubernetes, GitOps, and Terraform.

## Highlights

- Deployment lifecycle: pending → approved → in progress → succeeded/failed
- Guarded rollback to the most recent successful version
- Incident lifecycle with severity, ownership, acknowledgement, and resolution
- JWT authentication with operator, approver, and incident-manager roles
- Paginated/filterable endpoints and Redis-cached dashboard aggregates
- PostgreSQL persistence with SQLAlchemy 2 and Alembic migrations
- Prometheus metrics, JSON logs, health probes, and a provisioned Grafana dashboard
- 10 automated API tests with 94%+ measured coverage
- Multi-stage non-root Docker image and local Compose environment
- GitHub Actions quality, migration, container build, Trivy scan, SBOM, and GHCR release
- Kubernetes rolling deployment, HPA, PDB, network policy, and Argo CD application
- Terraform-managed ECR, CloudWatch logs, and least-privilege GitHub OIDC role

## Architecture

```mermaid
flowchart LR
    Client["API client / Swagger UI"] -->|JWT + JSON| API["FastAPI routes"]
    API --> Auth["JWT and role policies"]
    API --> Services["Deployment and incident services"]
    Services --> ORM["SQLAlchemy repositories"]
    ORM --> DB[(PostgreSQL)]
    Services --> Cache[(Redis cache)]
    API --> Metrics["Prometheus metrics"]
    Metrics --> Prom[(Prometheus)]
    Prom --> Grafana["Grafana dashboard"]
    Actions["GitHub Actions"] --> Image["OCI image / GHCR"]
    Image --> K8s["Kubernetes"]
    Argo["Argo CD"] --> K8s
    Terraform["Terraform"] --> AWS["ECR + CloudWatch + IAM"]
```

More detail is in [Architecture](docs/architecture.md), [API guide](docs/api.md), and
[Operations runbook](docs/runbook.md).

## Quick start with Docker

Requirements: Docker Engine with Compose v2.

```bash
docker compose up --build -d
docker compose ps
```

Open:

- Swagger UI: <http://localhost:8000/docs>
- API health: <http://localhost:8000/api/v1/health/ready>
- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000> (`admin` / `admin` locally)

The Compose credentials are intentionally local-only. Stop the environment with:

```bash
docker compose down
```

## Local Python development

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -e ".[dev]"
copy .env.example .env  # use `cp` on Linux/macOS
alembic upgrade head
uvicorn app.main:app --reload
```

Without `DATABASE_URL`, the application uses a local SQLite database for convenience.
PostgreSQL remains the intended service database.

## API example

Get an access token using the local administrator configured through environment
variables:

```bash
curl -X POST http://localhost:8000/api/v1/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=change-me"
```

Use the returned token to request a deployment:

```bash
curl -X POST http://localhost:8000/api/v1/deployments \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "service_name": "payments-api",
    "environment": "staging",
    "version": "1.4.0",
    "commit_sha": "a1b2c3d4e5f6a7b8",
    "change_summary": "Introduce idempotent payment capture",
    "risk_score": 35,
    "metadata": {"team": "platform"}
  }'
```

The interactive Swagger UI can authorize and exercise the complete lifecycle without
additional tooling.

## Quality gates

```bash
python -m ruff check .
python -m ruff format --check .
python -m mypy app
python -m pytest
```

Pull requests run these checks, validate the Alembic migration, build the container, and
scan it for high/critical vulnerabilities. Version tags such as `v0.1.0` publish a
multi-architecture image with provenance and SBOM metadata to GHCR.

## Repository map

```text
app/                    FastAPI application, models, schemas, and services
alembic/                Versioned database migrations
tests/                  API and lifecycle tests
monitoring/             Prometheus and provisioned Grafana configuration
deploy/k8s/             Kubernetes/Kustomize production baseline
deploy/argocd/          GitOps application definition
infra/terraform/aws/    AWS registry, logging, and CI identity foundation
.github/workflows/      CI and release pipelines
docs/                   Architecture, API, operations, and learning notes
```

## Security and production notes

Development defaults are not production secrets. Supply credentials using a secret
manager, replace the example host/TLS values, and review the Kubernetes network policy
for the chosen database topology. The current token endpoint intentionally provides a
single environment-configured administrator for portfolio demonstration; a production
identity provider and user store are documented as future work.

See [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

- OIDC integration with short-lived organization identities
- Webhook-driven deployment provider adapters
- OpenTelemetry traces and service-level objective alerts
- Durable event/outbox processing for notifications and audit events
- Policy-as-code evaluation for environment-specific promotion rules

## Author

Created and maintained by [Nikhilesh1228](https://github.com/Nikhilesh1228).

Licensed under the [MIT License](LICENSE).

