# API guide

Base path: `/api/v1`. OpenAPI JSON is available at `/openapi.json` and interactive docs
at `/docs`.

## Authentication and roles

`POST /auth/token` accepts OAuth2 form fields `username` and `password`, then returns a
JWT bearer token. The demonstration administrator receives all three roles:

- `operator`: request/start/complete deployments and create incidents
- `approver`: approve deployments and request rollbacks
- `incident_manager`: create, acknowledge, and resolve incidents

Pass the token as `Authorization: Bearer <token>`.

## Endpoints

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| GET | `/health/live` | Public | Process liveness |
| GET | `/health/ready` | Public | Database readiness |
| POST | `/auth/token` | Public | Issue a development JWT |
| POST | `/deployments` | operator | Create pending deployment |
| GET | `/deployments` | authenticated | Paginated list; optional `service_name` |
| GET | `/deployments/{id}` | authenticated | Deployment detail |
| POST | `/deployments/{id}/approve` | approver | Pending → approved |
| POST | `/deployments/{id}/start` | operator | Approved → in progress |
| POST | `/deployments/{id}/complete` | operator | Mark success/failure |
| POST | `/deployments/{id}/rollback` | approver | Request prior successful version |
| POST | `/incidents` | operator or incident_manager | Open incident |
| GET | `/incidents` | authenticated | Paginated/filterable list |
| POST | `/incidents/{id}/acknowledge` | incident_manager | Assign owner |
| POST | `/incidents/{id}/resolve` | incident_manager | Resolve incident |
| GET | `/dashboard` | authenticated | Cached operational summary |

List endpoints accept `limit` (1–100) and `offset`. Incidents also accept
`incident_status=open|acknowledged|resolved`.

## Error model

FastAPI returns a JSON `detail` field. Common statuses are:

- `401`: absent, invalid, or expired credentials
- `403`: authenticated principal lacks a required role
- `404`: deployment or incident identifier does not exist
- `409`: requested lifecycle transition is invalid
- `422`: request validation failed

## Compatibility

The API is versioned at `/api/v1`. Additive response fields are considered compatible.
Breaking contract changes should use a new versioned prefix and a documented migration
window.

