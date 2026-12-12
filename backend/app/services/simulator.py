from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import math
import random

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

# Normal-operation centre values and per-tick random-walk step sizes.
# Walk is clamped to a band around the centre so values look like real trends.
_WALK_DEFAULTS: dict[str, dict] = {
    "air_pressure":       {"centre": 6.4,  "step": 0.04,  "band": 0.5},
    "hydraulic_oil_level":{"centre": 76.0, "step": 0.20,  "band": 3.0},
    "hydraulic_pressure": {"centre": 64.5, "step": 0.30,  "band": 4.0},
    "coolant_flow":       {"centre": 18.2, "step": 0.15,  "band": 2.0},
    "spindle_temp":       {"centre": 42.3, "step": 0.20,  "band": 3.0},
}


class DemoSimulator:
    """Opt-in synthetic telemetry generator. Strictly disabled unless explicitly enabled."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self.active_scenario: str = "normal"
        self.running: bool = False
        self._task: asyncio.Task[None] | None = None
        self._tick: int = 0
        # Bounded random-walk state for each analogue sensor
        self._walk: dict[str, float] = {
            sid: cfg["centre"] for sid, cfg in _WALK_DEFAULTS.items()
        }

    def _walk_step(self, sid: str) -> float:
        cfg = _WALK_DEFAULTS[sid]
        centre, step, band = cfg["centre"], cfg["step"], cfg["band"]
        current = self._walk[sid]
        delta = random.gauss(0.0, step)
        # Soft mean-reversion so the walk stays near centre
        delta += 0.05 * (centre - current)
        new_val = current + delta
        # Hard clamp to [centre - band, centre + band]
        new_val = max(centre - band, min(centre + band, new_val))
        self._walk[sid] = new_val
        return round(new_val, 2)

    def build_readings(self, now: datetime) -> list[SensorReadingIn]:
        self._tick += 1
        sc = self.active_scenario
        warning_only = sc == "warning_only"

        air_fault    = sc in {"low_air_pressure",      "multi_fault"}
        oil_fault    = sc in {"low_hydraulic_oil",     "multi_fault"}
        hyd_fault    = sc in {"low_hydraulic_pressure","multi_fault"}
        lube_fault   = sc in {"low_lube",              "multi_fault"}
        coolant_fault= sc in {"low_coolant_flow",      "multi_fault"}
        spindle_fault= sc in {"spindle_overtemp",      "multi_fault"}
        atc_fault    = sc in {"atc_fault",             "multi_fault"}
        clamp_fault  = sc in {"tool_clamp_fault",      "multi_fault"}
        door_fault   = sc in {"door_open",             "multi_fault"}

        # Fault-mode centres
        air_base     = 5.0 if warning_only else (3.8 if air_fault else None)
        oil_base     = 30.0 if warning_only else (18.0 if oil_fault else None)
        hyd_base     = 44.0 if warning_only else (31.0 if hyd_fault else None)
        coolant_base = 8.0 if warning_only else (3.4 if coolant_fault else None)
        spindle_base = 65.0 if warning_only else (76.5 if spindle_fault else None)

        def _fault_or_walk(sid: str, fault_base: float | None) -> float:
            """Use a fixed fault value (with tiny jitter) or a random walk."""
            if fault_base is not None:
                cfg = _WALK_DEFAULTS[sid]
                jitter = random.gauss(0.0, cfg["step"] * 0.5)
                return round(fault_base + jitter, 2)
            return self._walk_step(sid)

        return [
            SensorReadingIn(
                sensor_id="air_pressure",
                value=_fault_or_walk("air_pressure", air_base),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="hydraulic_oil_level",
                value=_fault_or_walk("hydraulic_oil_level", oil_base),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="hydraulic_pressure",
                value=_fault_or_walk("hydraulic_pressure", hyd_base),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="lubrication_level",
                value=0.0 if lube_fault else 1.0,
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="coolant_flow",
                value=_fault_or_walk("coolant_flow", coolant_base),
                timestamp=now,
            ),
            SensorReadingIn(
                sensor_id="spindle_temp",
                value=_fault_or_walk("spindle_temp", spindle_base),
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
        # Reset walk centres toward fault/normal values when scenario changes
        for sid, cfg in _WALK_DEFAULTS.items():
            self._walk[sid] = cfg["centre"]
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

