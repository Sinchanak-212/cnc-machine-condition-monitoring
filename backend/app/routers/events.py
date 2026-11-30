from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import EventModel
from app.routers.health import get_db_session
from app.schemas.alarms import EventItemOut, EventsResponse

router = APIRouter(tags=["events"])


@router.get("/events", response_model=EventsResponse)
def list_events(
    limit: int = Query(default=20, ge=1, le=200),
    type: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
) -> EventsResponse:
    stmt = select(EventModel)
    if type:
        stmt = stmt.where(EventModel.type == type)
    rows = db.execute(
        stmt.order_by(desc(EventModel.ts)).limit(limit)
    ).scalars().all()

    items = [
        EventItemOut(
            id=r.id,
            ts=(
                r.ts.replace(tzinfo=timezone.utc)
                if r.ts.tzinfo is None
                else r.ts.astimezone(timezone.utc)
            ).isoformat(),
            type=r.type,  # type: ignore[arg-type]
            message=r.message,
            ref_id=r.ref_id,
            source=r.source,  # type: ignore[arg-type]
        )
        for r in rows
    ]
    return EventsResponse(items=items)

