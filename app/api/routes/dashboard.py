from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import Principal, get_current_principal
from app.db.session import get_db
from app.schemas.deployment import DashboardSummary
from app.services.dashboard_service import get_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummary)
def dashboard(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Principal, Depends(get_current_principal)],
) -> DashboardSummary:
    return get_dashboard(db)
