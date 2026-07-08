from fastapi import APIRouter

from app.api.routes import auth, dashboard, deployments, health, incidents

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(deployments.router)
api_router.include_router(incidents.router)
api_router.include_router(dashboard.router)
