from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import ModelRegistryModel
from app.errors import ApiError
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


def get_db_session(request: Request):
    session_factory = request.app.state.session_factory
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@router.get("/health", response_model=HealthResponse)
def health_check(
    request: Request,
    db: Session = Depends(get_db_session),
) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise ApiError(
            status_code=503,
            code="DATABASE_UNAVAILABLE",
            message="SQLite database health check failed.",
            details=str(exc),
        ) from exc

    settings = request.app.state.settings
    active_model = db.execute(
        select(ModelRegistryModel).where(ModelRegistryModel.is_active.is_(True))
    ).scalar_one_or_none()

    simulator_running = bool(
        getattr(request.app.state, "simulator_running", False)
    )

    return HealthResponse(
        status="ok",
        server_time=datetime.now(timezone.utc).isoformat(),
        demo_mode=settings.enable_simulator,
        simulator_running=simulator_running,
        model_loaded=active_model is not None,
        model_version=active_model.version if active_model is not None else None,
    )

