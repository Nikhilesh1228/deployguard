# DeployGuard: Cloud-Native Deployment Governance & Incident Management API

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Enabled-326CE5?style=flat&logo=kubernetes&logoColor=white)](https://kubernetes.io/)
[![Terraform](https://img.shields.io/badge/Terraform-IaC-7B42BC?style=flat&logo=terraform&logoColor=white)](https://www.terraform.io/)
[![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)

DeployGuard is a production-grade cloud-native API service engineered for deployment governance, automated incident tracking, compliance monitoring, and infrastructure deployment safety.

## 📌 Project Architecture
DeployGuard provides automated checks, audit logging, policy enforcement, and infrastructure management across cloud environments.

```
                  ┌────────────────────────────────────────┐
                  │          FastAPI Gateway               │
                  └──────────────────┬─────────────────────┘
                                     │
       ┌─────────────────────────────┼─────────────────────────────┐
       ▼                             ▼                             ▼
[ Postgres DB ]              [ Redis Cache ]              [ Celery Workers ]
 (State Audit)               (Rate Limiting)              (Async Tasks)
       │                             │                             │
       └─────────────────────────────┼─────────────────────────────┘
                                     ▼
                      [ K8s Deployment Engine ]
                      [ Terraform IaC Modules ]
```

---

## ✨ Key Features
- **Deployment Governance API:** Enforces rollout policies, automated checks, and deployment approvals.
- **Incident Response Management:** Tracks cloud incidents, severity logs, and escalation triggers.
- **Infrastructure as Code (IaC):** Modular Terraform templates for AWS cloud provisioning.
- **Kubernetes Native Manifests:** Fully configured K8s deployments, services, ingress, and secret handling.
- **CI/CD Pipeline Integration:** Automated build and test workflows using GitHub Actions.

---

## 🛠️ Tech Stack
- **Backend API:** Python 3.11, FastAPI, Pydantic, SQLAlchemy, Alembic
- **Database & Cache:** PostgreSQL, Redis
- **DevOps & Infrastructure:** Docker, Docker Compose, Kubernetes, Terraform, GitHub Actions
- **Code Quality:** Pytest, Pre-commit hooks, Ruff / Black

---

## 🚀 Quick Start with Docker Compose

### Prerequisites
- Docker & Docker Compose installed
- Git

### Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/Nikhilesh1228/deployguard.git
   cd deployguard
   ```

2. Configure environment variables:
   ```bash
   cp .env.example .env
   ```

3. Launch the containerized application stack:
   ```bash
   docker compose up --build -d
   ```

4. Access API Documentation:
   Navigate to `http://localhost:8000/docs` to test endpoints via Swagger UI.

---

## ☸️ Kubernetes Deployment
DeployGuard includes production-ready Kubernetes manifests:
```bash
kubectl apply -f deploy/k8s/
```

---

## 🧪 Running Tests
```bash
pytest
```
