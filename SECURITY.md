# Security policy

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability. Report it privately
through GitHub Security Advisories. Include affected endpoints, reproduction steps,
impact, and any proposed mitigation.

## Security controls

- JWT bearer authentication and endpoint-level role checks
- Secret injection through environment variables or Kubernetes Secrets
- Non-root runtime container and minimal image
- Security headers on API responses
- Automated dependency updates and Trivy container scanning
- Pinned deployment permissions in GitHub Actions

The credentials in `.env.example`, `compose.yaml`, and `deploy/k8s/secret.example.yaml`
are development placeholders and must never be used in production.

