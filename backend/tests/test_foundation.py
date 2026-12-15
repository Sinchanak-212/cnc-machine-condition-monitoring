from __future__ import annotations

from datetime import datetime

import h5py
from sqlalchemy import inspect, text

from app.db.models import AlarmModel, SensorModel, SensorReadingModel, ThresholdModel
from app.db.seed import seed_database


def test_h5py_available() -> None:
    assert h5py.__version__


def test_sqlite_schema_and_pragmas(client) -> None:
    engine = client.app.state.engine
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "sensors",
        "thresholds",
        "sensor_readings",
        "alarm_state_trackers",
        "alarms",
        "events",
        "datasets",
        "model_registry",
    }
    assert expected.issubset(tables)

    with engine.connect() as conn:
        journal_mode = conn.execute(text("PRAGMA journal_mode;")).scalar_one()
        foreign_keys = conn.execute(text("PRAGMA foreign_keys;")).scalar_one()
        assert str(journal_mode).lower() == "wal"
        assert foreign_keys == 1


def test_seed_is_idempotent_and_no_fake_telemetry(client) -> None:
    session_factory = client.app.state.session_factory
    with session_factory() as session:
        # Calling seed again must remain idempotent
        seed_database(session)
        sensors = session.query(SensorModel).all()
        thresholds = session.query(ThresholdModel).all()
        readings_count = session.query(SensorReadingModel).count()
        alarms_count = session.query(AlarmModel).count()

        assert len(sensors) == 10
        assert len(thresholds) == 10
        assert all(t.is_example is True for t in thresholds)
        assert readings_count == 0
        assert alarms_count == 1


def test_health_endpoint_defaults(client) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["demo_mode"] is False
    assert body["simulator_running"] is False
    assert body["model_loaded"] is False
    assert body["model_version"] is None
    # Verify ISO-8601 timestamp parses cleanly
    parsed_dt = datetime.fromisoformat(body["server_time"])
    assert parsed_dt.tzinfo is not None


def test_cors_allows_vite_origin(client) -> None:
    resp = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_rejects_unconfigured_origin(client) -> None:
    resp = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5174",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.headers.get("access-control-allow-origin") is None


def test_http_error_is_normalized(client) -> None:
    resp = client.get("/api/v1/nonexistent-route")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"] == "HTTP_404"
    assert isinstance(body["error"]["message"], str)

