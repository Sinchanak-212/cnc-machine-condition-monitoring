from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

DataSource = Literal["simulated", "ingested", "uploaded", "model", "none"]
SensorStatus = Literal["normal", "warning", "alarm", "no_data"]
SignalQuality = Literal["good", "stale", "bad"]
ComparisonDirection = Literal["below", "above", "equals"]


class HealthResponse(BaseModel):
    status: str
    server_time: str
    demo_mode: bool
    simulator_running: bool
    model_loaded: bool
    model_version: str | None = None

