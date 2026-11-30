from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SensorModel(Base):
    __tablename__ = "sensors"

    sensor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    subsystem: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # "switch" | "transmitter"
    signal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    range_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    range_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    healthy_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fault_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    plc_address_example: Mapped[str | None] = mapped_column(String(32), nullable=True)
    alarm_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    threshold: Mapped["ThresholdModel | None"] = relationship(
        back_populates="sensor",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ThresholdModel(Base):
    __tablename__ = "thresholds"

    sensor_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sensors.sensor_id", ondelete="CASCADE"),
        primary_key=True,
    )
    comparison: Mapped[str] = mapped_column(String(16), nullable=False)  # below | above | equals
    warning_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    alarm_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    hysteresis: Mapped[float | None] = mapped_column(Float, nullable=True)
    on_delay_s: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.0)
    is_example: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)

    sensor: Mapped[SensorModel] = relationship(back_populates="threshold")


class SensorReadingModel(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("ix_sensor_readings_sensor_ts", "sensor_id", "ts"),
        Index("ix_sensor_readings_source_ts", "source", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sensors.sensor_id", ondelete="CASCADE"),
        nullable=False,
    )
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    display_state: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # normal | warning | alarm | no_data
    quality: Mapped[str] = mapped_column(String(16), nullable=False)  # good | stale | bad
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # simulated | ingested


class AlarmStateTrackerModel(Base):
    """Persists on-delay onset timestamps per sensor & severity for deterministic evaluation."""

    __tablename__ = "alarm_state_trackers"

    sensor_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sensors.sensor_id", ondelete="CASCADE"),
        primary_key=True,
    )
    pending_severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AlarmModel(Base):
    __tablename__ = "alarms"
    __table_args__ = (
        Index("ix_alarms_reset_triggered", "reset", "triggered_at"),
        Index("ix_alarms_code_reset", "code", "reset"),
    )

    alarm_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alarm_number: Mapped[str] = mapped_column(String(24), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # warning | alarm
    sensor_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sensors.sensor_id", ondelete="CASCADE"),
        nullable=False,
    )
    measured_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    measured_is_numeric: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    threshold_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    threshold_is_numeric: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    comparison: Mapped[str | None] = mapped_column(String(16), nullable=True)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    condition_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    acknowledge_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reset: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reset_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    functions_affected_example: Mapped[str | None] = mapped_column(Text, nullable=True)
    threshold_is_example: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)


class EventModel(Base):
    __tablename__ = "events"
    __table_args__ = (Index("ix_events_ts", "ts"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    ref_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)


class DatasetModel(Base):
    __tablename__ = "datasets"

    dataset_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    filename: Mapped[str] = mapped_column(String(256), nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="uploaded")
    validation_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class ModelRegistryModel(Base):
    __tablename__ = "model_registry"

    model_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    task: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(128), nullable=False)
    classes_json: Mapped[str] = mapped_column(Text, nullable=False)
    input_spec_json: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

