# Learning guide for the project owner

Use this sequence before discussing DeployGuard in an interview.

1. Run the tests and read each lifecycle test alongside its service implementation.
2. Start the API locally and complete one successful and one failed deployment in Swagger.
3. Explain why invalid state transitions return 409 and why rollback creates a new record.
4. Run Compose, inspect Prometheus metrics, and open the Grafana dashboard.
5. Build the image and explain the builder/runtime stages and non-root user.
6. Trace a pull request through lint, types, tests, migration validation, image build, and scan.
7. Read every Kubernetes probe/resource/security setting and describe its failure behavior.
8. Run `terraform plan` in a sandbox AWS account and explain OIDC versus static access keys.

## Interview-ready explanation

“DeployGuard is a FastAPI service I built to model safe deployment approvals, rollbacks,
and incident response. The API enforces transitions in domain services, persists through
SQLAlchemy/PostgreSQL, and caches dashboard aggregates in Redis with graceful fallback.
I tested the lifecycle at the HTTP boundary, instrumented it with Prometheus, packaged it
as a non-root container, and created CI, Kubernetes/GitOps, and Terraform delivery paths.”

Do not claim production traffic or AWS deployment until you have actually run those
environments. A strong explanation of verified local behavior is better than an inflated
claim.
