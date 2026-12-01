from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models import AlarmModel
from app.errors import ApiError
from app.routers.health import get_db_session
from app.schemas.alarms import (
    ActiveAlarmsResponse,
    AlarmActionIn,
    AlarmHistoryResponse,
    AlarmOut,
)
from app.services.alarm_engine import (
    acknowledge_alarm_record,
    alarm_model_to_out,
    reset_alarm_record,
)

router = APIRouter(tags=["alarms"])


def _parse_filter_date(val: str | None, end_of_day: bool = False) -> datetime | None:
    if not val:
        return None
    try:
        if len(val) == 10:
            # YYYY-MM-DD
            dt = datetime.fromisoformat(f"{val}T{'23:59:59.999999' if end_of_day else '00:00:00'}+00:00")
            return dt
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_FILTER",
            message=f"Invalid date filter: {val}",
        ) from exc


@router.get("/alarms/active", response_model=ActiveAlarmsResponse)
def get_active_alarms(db: Session = Depends(get_db_session)) -> ActiveAlarmsResponse:
    rows = db.execute(
        select(AlarmModel)
        .where(
            AlarmModel.reset.is_(False),
            AlarmModel.condition_present.is_(True),
        )
        .order_by(desc(AlarmModel.triggered_at))
    ).scalars().all()
    items = [alarm_model_to_out(r) for r in rows]
    return ActiveAlarmsResponse(items=items, total=len(items))


@router.get("/alarms/history", response_model=AlarmHistoryResponse)
def get_alarm_history(
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    code: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    acknowledged: str | None = Query(default=None),
    reset: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=200),
    db: Session = Depends(get_db_session),
) -> AlarmHistoryResponse:
    stmt = select(AlarmModel)
    count_stmt = select(func.count()).select_from(AlarmModel)

    start_dt = _parse_filter_date(from_date, end_of_day=False)
    end_dt = _parse_filter_date(to_date, end_of_day=True)

    filters = []
    if start_dt is not None:
        filters.append(AlarmModel.triggered_at >= start_dt)
    if end_dt is not None:
        filters.append(AlarmModel.triggered_at <= end_dt)
    if code:
        filters.append(AlarmModel.code == code)
    if severity in {"warning", "alarm"}:
        filters.append(AlarmModel.severity == severity)
    if acknowledged == "true":
        filters.append(AlarmModel.acknowledged.is_(True))
    elif acknowledged == "false":
        filters.append(AlarmModel.acknowledged.is_(False))
    if reset == "true":
        filters.append(AlarmModel.reset.is_(True))
    elif reset == "false":
        filters.append(AlarmModel.reset.is_(False))

    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    total = int(db.execute(count_stmt).scalar_one())
    rows = db.execute(
        stmt.order_by(desc(AlarmModel.triggered_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).scalars().all()

    return AlarmHistoryResponse(
        items=[alarm_model_to_out(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/alarms/{alarm_id}/acknowledge", response_model=AlarmOut)
def acknowledge_alarm(
    alarm_id: str,
    payload: AlarmActionIn,
    db: Session = Depends(get_db_session),
) -> AlarmOut:
    return acknowledge_alarm_record(
        session=db,
        alarm_id=alarm_id,
        actor=payload.actor,
        note=payload.note,
    )


@router.post("/alarms/{alarm_id}/reset", response_model=AlarmOut)
def reset_alarm(
    alarm_id: str,
    payload: AlarmActionIn,
    db: Session = Depends(get_db_session),
) -> AlarmOut:
    return reset_alarm_record(
        session=db,
        alarm_id=alarm_id,
        actor=payload.actor,
        note=payload.note,
    )

