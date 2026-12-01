from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.db.database import create_session_factory, create_sqlite_engine, init_db
from app.db.seed import seed_database
from app.errors import register_exception_handlers
from app.routers.alarms import router as alarms_router
from app.routers.datasets import router as datasets_router
from app.routers.events import router as events_router
from app.routers.health import router as health_router
from app.routers.machine import router as machine_router
from app.routers.sensors import router as sensors_router
from app.routers.simulator import router as simulator_router
from app.routers.thresholds import router as thresholds_router
from app.routers.troubleshooting import router as troubleshooting_router
from app.routers.ml import router as ml_router
from app.routers.hydraulic import router as hydraulic_router
from app.services.simulator import DemoSimulator


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.datasets_dir.mkdir(parents=True, exist_ok=True)
        settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
        init_db(app.state.engine)
        with app.state.session_factory() as session:
            seed_database(session)
        if settings.enable_simulator:
            simulator = DemoSimulator(app.state.session_factory)
            app.state.simulator = simulator
            simulator.start()
            app.state.simulator_running = True
        else:
            app.state.simulator = None
            app.state.simulator_running = False
        yield
        if getattr(app.state, "simulator", None) is not None:
            await app.state.simulator.stop()
        app.state.engine.dispose()

    app = FastAPI(
        title="CNC Condition Monitor API",
        version="1.0.0",
        description=(
            "Monitoring backend for CNC industrial sensor ingestion, rule-based "
            "threshold alarms, Bosch vibration analytics, and separate UCI "
            "hydraulic multi-output condition classification."
        ),
        lifespan=lifespan,
    )

    engine = create_sqlite_engine(settings.db_path)
    session_factory = create_session_factory(engine)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.simulator_running = False

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            *settings.cors_origins,
            "http://127.0.0.1:5174",
            "http://localhost:5174",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(sensors_router, prefix=settings.api_prefix)
    app.include_router(machine_router, prefix=settings.api_prefix)
    app.include_router(thresholds_router, prefix=settings.api_prefix)
    app.include_router(alarms_router, prefix=settings.api_prefix)
    app.include_router(events_router, prefix=settings.api_prefix)
    app.include_router(troubleshooting_router, prefix=settings.api_prefix)
    app.include_router(datasets_router, prefix=settings.api_prefix)
    app.include_router(simulator_router, prefix=settings.api_prefix)
    app.include_router(ml_router, prefix=settings.api_prefix)
    app.include_router(hydraulic_router, prefix=settings.api_prefix)

    return app


app = create_app()

