from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import DataSource


class AlarmOut(BaseModel):
    alarm_id: str
    alarm_number: str
    code: str
    description: str
    severity: Literal["warning", "alarm"]
    sensor_id: str
    measured_value: float | str | None
    threshold_value: float | str | None
    unit: str | None = None
    comparison: str | None = None
    triggered_at: str
    cleared_at: str | None = None
    condition_present: bool
    acknowledged: bool
    acknowledged_at: str | None = None
    acknowledged_by: str | None = None
    acknowledge_note: str | None = None
    reset: bool
    reset_at: str | None = None
    reset_by: str | None = None
    reset_note: str | None = None
    can_acknowledge: bool
    can_reset: bool
    reset_blocked_reason: str | None = None
    functions_affected_example: str | None = None
    threshold_is_example: bool
    source: DataSource


class ActiveAlarmsResponse(BaseModel):
    items: list[AlarmOut]
    total: int


class AlarmHistoryResponse(BaseModel):
    items: list[AlarmOut]
    total: int
    page: int
    page_size: int


class AlarmActionIn(BaseModel):
    actor: str
    note: str | None = None


class EventItemOut(BaseModel):
    id: str
    ts: str
    type: Literal["alarm", "warning", "ack", "reset", "system", "info"]
    message: str
    ref_id: str | None = None
    source: DataSource


class EventsResponse(BaseModel):
    items: list[EventItemOut]


class InspectionSuggestionOut(BaseModel):
    order: int
    text: str
    requires_qualified_personnel: bool


class SafetyReminderOut(BaseModel):
    text: str


class TroubleshootingItemOut(BaseModel):
    alarm_code: str
    title: str
    inspection_suggestions: list[InspectionSuggestionOut]
    safety_reminders: list[SafetyReminderOut]
    disclaimer: str
    reference: str


class TroubleshootingResponse(BaseModel):
    items: list[TroubleshootingItemOut]

