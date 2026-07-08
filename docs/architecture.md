# Architecture

## Purpose

DeployGuard separates transport concerns from business-state transitions. Routes parse
and authorize requests, services enforce lifecycle rules, SQLAlchemy persists state, and
observability components report behavior without owning business decisions.

## Runtime flow

```mermaid
sequenceDiagram
    actor Operator
    actor Approver
    participant API as FastAPI
    participant Policy as JWT role dependency
    participant Service as Deployment service
    participant DB as PostgreSQL
    participant Cache as Redis
    participant Metrics as Prometheus

    Operator->>API: POST /deployments
    API->>Policy: require operator
    Policy-->>API: principal
    API->>Service: create deployment
    Service->>DB: INSERT pending deployment
    Service-->>API: deployment
    API->>Cache: invalidate dashboard
    API->>Metrics: increment created event
    API-->>Operator: 201 Created

    Approver->>API: POST /deployments/{id}/approve
    API->>Policy: require approver
    API->>Service: approve deployment
    Service->>DB: pending → approved
    API-->>Approver: 200 OK
```

## Deployment state machine

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: approver approves
    Approved --> InProgress: operator starts
    InProgress --> Succeeded: complete(true)
    InProgress --> Failed: complete(false)
    Succeeded --> RolledBack: rollback requested
    Failed --> RolledBack: rollback requested
    RolledBack --> Pending: prior version cloned as new request
```

Invalid transitions return HTTP 409. Rollback does not mutate history into a false
success: it marks the completed deployment rolled back and creates a new pending request
for the last known successful version.

## Components

| Layer | Location | Responsibility |
| --- | --- | --- |
| HTTP | `app/api/routes` | Validation, authorization, response models, metrics |
| Policy | `app/core/security.py` | JWT issue/validation and role dependencies |
| Domain services | `app/services` | Lifecycle invariants and dashboard aggregation |
| Persistence | `app/models`, `app/db` | SQLAlchemy mappings, sessions, transactions |
| Contracts | `app/schemas` | Pydantic request and response contracts |
| Migrations | `alembic` | Repeatable database schema evolution |
| Operations | `app/observability` | Prometheus application metrics |

## Data model

`Deployment` records environment, immutable version/commit identity, risk, actor data,
timestamps, and rollback lineage. `Incident` optionally references a deployment and
tracks severity, owner, acknowledgement, and resolution. The foreign key uses `SET NULL`
so an incident record can remain available if deployment retention changes.

## Availability and scaling

API instances are stateless; PostgreSQL and Redis hold shared state. Kubernetes runs at
least two replicas, performs rolling updates with zero planned unavailability, and scales
on CPU. Readiness includes a database query, while liveness only checks the process.
Redis failure degrades dashboard caching but not the source-of-truth calculation.

## Security boundaries

- Routes require authenticated principals except metadata, health, metrics, and token issue.
- Mutating operations require explicit roles.
- The runtime image and Kubernetes pod run without root or Linux capabilities.
- Secrets enter through environment variables/Kubernetes Secrets and are not committed.
- GitHub publishes through short-lived OIDC identity; Terraform grants repository-scoped ECR access.

## Deliberate limitations

The environment-configured admin account keeps local evaluation simple. It is not a user
management system. Production evolution should delegate authentication to an OIDC
provider, store audit events durably, move migrations to a dedicated release job, and
replace example DNS/database values with managed infrastructure outputs.

