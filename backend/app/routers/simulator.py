from __future__ import annotations

from fastapi import APIRouter, Request

from app.errors import ApiError
from app.schemas.ml import SimulatorScenarioIn, SimulatorStatusResponse
from app.services.simulator import AVAILABLE_SCENARIOS

router = APIRouter(tags=["simulator"])


def _require_simulator(request: Request):
    settings = request.app.state.settings
    simulator = getattr(request.app.state, "simulator", None)
    if not settings.enable_simulator or simulator is None:
        raise ApiError(
            status_code=404,
            code="SIMULATOR_DISABLED",
            message="Demo simulator is disabled. Set CNC_ENABLE_SIMULATOR=true to enable it.",
        )
    return simulator


@router.get("/simulator/status", response_model=SimulatorStatusResponse)
def get_simulator_status(request: Request) -> SimulatorStatusResponse:
    simulator = _require_simulator(request)
    return SimulatorStatusResponse(
        enabled=True,
        running=simulator.running,
        active_scenario=simulator.active_scenario,
        available_scenarios=AVAILABLE_SCENARIOS,
        source="simulated",
    )


@router.post("/simulator/scenario", response_model=SimulatorStatusResponse)
def apply_simulator_scenario(
    payload: SimulatorScenarioIn,
    request: Request,
) -> SimulatorStatusResponse:
    simulator = _require_simulator(request)
    if payload.scenario not in AVAILABLE_SCENARIOS:
        raise ApiError(
            status_code=422,
            code="INVALID_SCENARIO",
            message=f"Unknown scenario '{payload.scenario}'.",
        )
    simulator.set_scenario(payload.scenario)
    return SimulatorStatusResponse(
        enabled=True,
        running=simulator.running,
        active_scenario=simulator.active_scenario,
        available_scenarios=AVAILABLE_SCENARIOS,
        source="simulated",
    )

