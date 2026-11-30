from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import (
    ComparisonDirection,
    DataSource,
    SensorStatus,
    SignalQuality,
)


class SensorThresholdsOut(BaseModel):
    comparison: ComparisonDirection
    warning_value: float | None = None
    alarm_value: float | None = None
    hysteresis: float | None = None
    on_delay_s: float | None = None
    is_example: bool = True


class SensorMetadataOut(BaseModel):
    sensor_id: str
    name: str
    subsystem: str
    kind: Literal["switch", "transmitter"]
    signal_type: str
    unit: str | None = None
    range_min: float | None = None
    range_max: float | None = None
    healthy_state: str | None = None
    plc_address_example: str | None = None
    thresholds: SensorThresholdsOut


class SensorsResponse(BaseModel):
    machine_id: str
    items: list[SensorMetadataOut]


class SensorLimitsSummaryOut(BaseModel):
    comparison: ComparisonDirection | None = None
    warning_value: float | None = None
    alarm_value: float | None = None
    is_example: bool | None = None


class SensorCurrentItemOut(BaseModel):
    sensor_id: str
    name: str
    subsystem: str
    kind: Literal["switch", "transmitter"]
    unit: str | None = None
    value: float | None
    raw_value: float | None = None
    display_state: str
    status: SensorStatus
    quality: SignalQuality
    timestamp: str
    limits: SensorLimitsSummaryOut | None = None


class SensorsCurrentResponse(BaseModel):
    machine_id: str
    as_of: str
    source: DataSource
    items: list[SensorCurrentItemOut]


class SensorHistoryResponse(BaseModel):
    sensor_id: str
    unit: str | None = None
    source: DataSource
    points: list[tuple[str, float | None]]


class SubsystemStatusOut(BaseModel):
    key: str
    label: str
    status: SensorStatus
    sensor_ids: list[str]


class DiscreteSignalStatusOut(BaseModel):
    sensor_id: str
    name: str
    plc_address_example: str
    raw_bit: Literal[0, 1] | None
    healthy_state: str
    interpreted_state: str
    status: SensorStatus


class MachineStatusCountsOut(BaseModel):
    active_alarms: int
    active_warnings: int
    unacknowledged: int
    awaiting_reset: int


class MachineStatusResponse(BaseModel):
    machine_id: str
    as_of: str
    data_source: DataSource
    overall: SensorStatus
    counts: MachineStatusCountsOut
    subsystems: list[SubsystemStatusOut]
    discrete_signals: list[DiscreteSignalStatusOut]
    note: str


class ThresholdItemOut(BaseModel):
    sensor_id: str
    name: str
    subsystem: str
    kind: Literal["switch", "transmitter"]
    unit: str | None = None
    comparison: ComparisonDirection
    warning_value: float | None
    alarm_value: float | None
    hysteresis: float | None = None
    on_delay_s: float | None = None
    is_example: bool
    updated_at: str | None = None
    updated_by: str | None = None


class ThresholdsResponse(BaseModel):
    items: list[ThresholdItemOut]


class ThresholdUpdateIn(BaseModel):
    warning_value: float | None = None
    alarm_value: float | None = None
    hysteresis: float | None = None
    on_delay_s: float | None = None
    updated_by: str

