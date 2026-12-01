from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import math

from sqlalchemy.orm import sessionmaker, Session

from app.services.alarm_engine import record_event
from app.services.ingestion import SensorReadingIn, ingest_sensor_batch

AVAILABLE_SCENARIOS = [
    "normal",
    "warning_only",
    "low_air_pressure",
    "low_hydraulic_oil",
    "low_hydraulic_pressure",
    "low_lube",
    "low_coolant_flow",
    "spindle_overtemp",
    "atc_fault",
    "tool_clamp_fault",
    "door_open",
    "multi_fault",
]


class DemoSimulator:
    """Opt-in synthetic telemetry generator. Strictly disabled unless explicitly enabled."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self.active_scenario: str = "normal"
        self.running: bool = False
        self._task: asyncio.Task[None] | None = None
        self._tick: int = 0

    def build_readings(self, now: datetime) -> list[SensorReadingIn]:
        self._tick += 1
        noise = lambda amp, phase: amp * math.sin(self._tick * 0.6 + phase)
        sc = self.active_scenario
        warning_only = sc == "warning_only"

        air_fault = sc in {"low_air_pressure", "multi_fault"}
        oil_fault = sc in {"low_hydraulic_oil", "multi_fault"}
        hyd_fault = sc in {"low_hydraulic_pressure", "multi_fault"}
        lube_fault = sc in {"low_lube", "multi_fault"}
        coolant_fault = sc in {"low_coolant_flow", "multi_fault"}
        spindle_fault = sc in {"spindle_overtemp", "multi_fault"}
        atc_fault = sc in {"atc_fault", "multi_fault"}
        clamp_fault = sc in {"tool_clamp_fault", "multi_fault"}
        door_fault = sc in {"door_open", "multi_fault"}

        return [
            SensorReadingIn(
                sensor_id="air_pressure",
                value=round(
                    (5.0 if warning_only else (3.8 if air_fault else 6.4))
                    + noise(0.06, 0.1),
                    2,
                ),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="hydraulic_oil_level",
                value=round(
                    (30.0 if warning_only else (18.0 if oil_fault else 76.0))
                    + noise(0.3, 0.4),
                    1,
                ),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="hydraulic_pressure",
                value=round(
                    (44.0 if warning_only else (31.0 if hyd_fault else 64.5))
                    + noise(0.5, 0.8),
                    1,
                ),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="lubrication_level",
                value=0.0 if lube_fault else 1.0,
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="coolant_flow",
                value=round(
                    (8.0 if warning_only else (3.4 if coolant_fault else 18.2))
                    + noise(0.25, 1.2),
                    2,
                ),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="spindle_temp",
                value=round(
                    (65.0 if warning_only else (76.5 if spindle_fault else 42.3))
                    + noise(0.35, 1.7),
                    1,
                ),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="atc_proximity",
                value=0.0 if atc_fault else 1.0,
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="limit_switch",
                value=1.0,
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="tool_clamp",
                value=0.0 if clamp_fault else 1.0,
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="safety_door",
                value=0.0 if door_fault else 1.0,
                timestamp=now,
            ),
        ]

    def step_once(self) -> None:
        now = datetime.now(timezone.utc)
        readings = self.build_readings(now)
        with self._session_factory() as session:
            ingest_sensor_batch(session, readings, source="simulated")

    def set_scenario(self, scenario: str) -> None:
        self.active_scenario = scenario
        with self._session_factory() as session:
            record_event(
                session=session,
                event_type="system",
                message=f"Optional demo simulator scenario changed to '{scenario}'",
                source="simulated",
            )
            session.commit()
        self.step_once()

    async def _loop(self) -> None:
        self.running = True
        try:
            while self.running:
                self.step_once()
                await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            pass
        finally:
            self.running = False

    def start(self) -> None:
        if self._task is None or self._task.done():
            self.step_once()
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

