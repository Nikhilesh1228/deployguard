from fastapi import APIRouter

from app.api.routes import ai, auth, dashboard, deployments, health, incidents, mcp

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(deployments.router)
api_router.include_router(incidents.router)
api_router.include_router(dashboard.router)
api_router.include_router(ai.router)
api_router.include_router(mcp.router)
