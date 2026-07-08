# Operations runbook

## Service indicators

Monitor request rate, error status distribution, p95 latency, deployment failures, open
incidents, database readiness, and pod restarts. The included Grafana dashboard covers
the core application metrics and should be paired with cluster/database metrics.

## Health checks

```bash
curl -f https://deployguard.example.com/api/v1/health/live
curl -f https://deployguard.example.com/api/v1/health/ready
```

Liveness failure indicates a process/runtime problem. Readiness failure indicates the API
cannot query its database and should be removed from traffic while investigated.

## High API latency

1. Compare request rate and p95 latency in Grafana.
2. Check pod CPU/memory throttling and HPA events.
3. Check PostgreSQL connections, slow queries, locks, and storage latency.
4. Confirm Redis health; cache failure increases dashboard database work.
5. Scale only after identifying whether the bottleneck is stateless API capacity or a
   constrained dependency.

## Elevated 5xx responses

1. Confirm scope by path/status in Prometheus.
2. Inspect structured application logs using request time and path.
3. Check `/health/ready`, database state, and recent configuration/deployment changes.
4. If correlated with a release, stop promotion and use the DeployGuard rollback workflow
   or roll back the Kubernetes revision.
5. Open an incident, assign an owner, record mitigation, and resolve only after recovery.

## Kubernetes rollback

```bash
kubectl -n deployguard rollout status deployment/deployguard-api
kubectl -n deployguard rollout history deployment/deployguard-api
kubectl -n deployguard rollout undo deployment/deployguard-api
```

Argo CD may reapply Git state. Revert or pin the image in Git as part of the rollback so
the declared state agrees with the emergency action.

## Database migration failure

1. Stop the release before new pods receive traffic.
2. Capture migration and database logs.
3. Determine whether the migration transaction rolled back cleanly.
4. Use `alembic current` and `alembic history` to verify actual state.
5. Apply `alembic downgrade -1` only when the migration's downgrade is safe and reviewed.
6. Restore from a tested backup for destructive/partially committed failures.

## Secret rotation

Rotate the JWT secret during a maintenance window because existing tokens become invalid.
Update the external secret source/Kubernetes Secret, restart the deployment, verify token
issue, then revoke the prior secret. Rotate database and Redis credentials using each
provider's overlap procedure to avoid downtime.

## Backup and recovery expectations

Use managed PostgreSQL point-in-time recovery and regularly test restores in an isolated
environment. Redis is a cache and is not the system of record. Infrastructure state must
use a versioned, encrypted remote backend with locking before production use.

