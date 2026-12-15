from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import h5py
import numpy as np
from sqlalchemy import select

from app.config import Settings
from app.db.models import SensorReadingModel, ThresholdModel
from app.main import create_app


def _simulator_app(tmp_path: Path, machine_id: str = "CNC-SIM-TEST"):
    return create_app(
        Settings(
            machine_id=machine_id,
            db_path=tmp_path / "sim_test.db",
            datasets_dir=tmp_path / "datasets",
            artifacts_dir=tmp_path / "artifacts",
            enable_simulator=True,
            stale_after_seconds=15,
            cors_origins=["http://localhost:5173"],
        )
    )


def _remove_simulator_delays(client: TestClient) -> None:
    with client.app.state.session_factory() as session:
        thresholds = session.execute(select(ThresholdModel)).scalars().all()
        for threshold in thresholds:
            threshold.on_delay_s = 0
        session.commit()


def test_h5_dataset_upload_and_isolation_from_live_sensors(client, tmp_path: Path) -> None:
    h5_path = tmp_path / "sample_vib.h5"
    arr = np.random.default_rng(42).normal(0, 0.2, size=(4096, 3)).astype(np.float32)
    with h5py.File(h5_path, "w") as hf:
        ds = hf.create_dataset("vibration_data", data=arr)
        ds.attrs["sampling_rate_hz"] = 2000.0

    with h5_path.open("rb") as fh:
        resp = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("sample_vib.h5", fh, "application/octet-stream")},
            data={"name": "Sample H5", "description": "Test 3-axis window"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["dataset"]["source"] == "uploaded"
    assert body["validation"]["columns"] == ["X", "Y", "Z"]
    assert body["validation"]["row_count"] == 4096
    assert body["validation"]["estimated_sampling_rate_hz"] == 2000.0

    listed = client.get("/api/v1/datasets").json()
    assert len(listed["items"]) == 1

    # Uploaded datasets must NOT leak into live sensor readings
    with client.app.state.session_factory() as session:
        assert session.query(SensorReadingModel).count() == 0


def test_csv_dataset_upload_estimates_sampling_rate_and_rejects_bad_files(client) -> None:
    # Build 2 kHz CSV
    lines = ["time_s,X,Y,Z"]
    for i in range(100):
        lines.append(f"{i * 0.0005:.6f},{0.01 * i},{0.02 * i},{-0.01 * i}")
    csv_bytes = "\n".join(lines).encode("utf-8")

    ok = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("vib_2khz.csv", csv_bytes, "text/csv")},
        data={"name": "CSV 2kHz"},
    )
    assert ok.status_code == 200
    assert ok.json()["validation"]["estimated_sampling_rate_hz"] == 2000.0

    bad_ext = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"name": "Bad Ext"},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    bad_cols = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("bad.csv", b"a,b\n1,2\n", "text/csv")},
        data={"name": "Too Few Columns"},
    )
    assert bad_cols.status_code == 422
    assert bad_cols.json()["error"]["code"] == "INSUFFICIENT_NUMERIC_COLUMNS"


def test_troubleshooting_catalog_and_filter(client) -> None:
    all_resp = client.get("/api/v1/troubleshooting")
    assert all_resp.status_code == 200
    assert len(all_resp.json()["items"]) == 9

    one = client.get("/api/v1/troubleshooting?alarm_code=TOOL_CLAMP_NOT_CONFIRMED")
    assert one.status_code == 200
    items = one.json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "TOOL CLAMP NOT CONFIRMED"
    assert len(items[0]["inspection_suggestions"]) >= 3
    assert len(items[0]["safety_reminders"]) >= 2
    assert "CNC Machine Sensors" in items[0]["reference"]


def test_simulator_disabled_by_default(client) -> None:
    resp = client.get("/api/v1/simulator/status")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "SIMULATOR_DISABLED"


def test_normal_simulator_stays_safe_and_changes_readings(tmp_path: Path) -> None:
    with TestClient(_simulator_app(tmp_path, "CNC-SIM-NORMAL")) as sim_client:
        status = sim_client.get("/api/v1/simulator/status").json()
        assert status["active_scenario"] == "normal"

        first = sim_client.get("/api/v1/sensors/current").json()
        assert first["source"] == "simulated"
        assert all(item["status"] == "normal" for item in first["items"])
        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(active) == 1
        assert active[0]["code"] == "DEMO_HIGH_SPINDLE_VIBRATION"

        sim_client.app.state.simulator.step_once()
        second = sim_client.get("/api/v1/sensors/current").json()
        first_values = {item["sensor_id"]: item["value"] for item in first["items"]}
        assert any(
            item["value"] != first_values[item["sensor_id"]]
            for item in second["items"]
            if item["sensor_id"] in {
                "air_pressure",
                "hydraulic_oil_level",
                "hydraulic_pressure",
                "coolant_flow",
                "spindle_temp",
            }
        )
        machine = sim_client.get("/api/v1/machine/status").json()
        assert machine["overall"] == "alarm"
        assert machine["data_source"] == "simulated"


def test_warning_and_individual_fault_scenarios_are_scoped(tmp_path: Path) -> None:
    with TestClient(_simulator_app(tmp_path, "CNC-SIM-SCOPED")) as sim_client:
        _remove_simulator_delays(sim_client)
        warning = sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "warning_only"},
        )
        assert warning.status_code == 200
        assert warning.json()["active_scenario"] == "warning_only"

        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        demo_alarm = next(
            alarm
            for alarm in active
            if alarm["code"] == "DEMO_HIGH_SPINDLE_VIBRATION"
        )
        active_warnings = [
            alarm
            for alarm in active
            if alarm["code"] != "DEMO_HIGH_SPINDLE_VIBRATION"
        ]
        expected_warning_sensors = {
            "air_pressure",
            "hydraulic_oil_level",
            "hydraulic_pressure",
            "coolant_flow",
            "spindle_temp",
        }
        assert demo_alarm["condition_present"] is True
        assert {alarm["sensor_id"] for alarm in active_warnings} == expected_warning_sensors
        assert all(alarm["severity"] == "warning" for alarm in active_warnings)
        assert all(alarm["source"] == "simulated" for alarm in active_warnings)
        assert sim_client.get("/api/v1/machine/status").json()["overall"] == "alarm"

        sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "normal"},
        )
        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(active) == 1
        assert active[0]["code"] == "DEMO_HIGH_SPINDLE_VIBRATION"
        assert sim_client.get("/api/v1/machine/status").json()["overall"] == "alarm"
        history = sim_client.get(
            "/api/v1/alarms/history?reset=false&page_size=100"
        ).json()
        warning_history = [
            alarm
            for alarm in history["items"]
            if alarm["code"] != "DEMO_HIGH_SPINDLE_VIBRATION"
        ]
        assert len(warning_history) == len(expected_warning_sensors)
        assert all(not alarm["condition_present"] for alarm in warning_history)

        fault = sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "door_open"},
        )
        assert fault.status_code == 200
        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        door_alarm = next(
            alarm for alarm in active if alarm["code"] == "SAFETY_DOOR_OPEN"
        )
        assert door_alarm["sensor_id"] == "safety_door"
        assert door_alarm["severity"] == "alarm"
        assert door_alarm["source"] == "simulated"

        alarm_id = door_alarm["alarm_id"]
        sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "door_open"},
        )
        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(active) == 2
        repeated_door_alarm = next(
            alarm for alarm in active if alarm["code"] == "SAFETY_DOOR_OPEN"
        )
        assert repeated_door_alarm["alarm_id"] == alarm_id

        sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "normal"},
        )
        active = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(active) == 1
        assert active[0]["code"] == "DEMO_HIGH_SPINDLE_VIBRATION"


def test_simulator_when_explicitly_enabled(tmp_path: Path) -> None:
    with TestClient(_simulator_app(tmp_path)) as sim_client:
        health = sim_client.get("/api/v1/health").json()
        assert health["demo_mode"] is True
        assert health["simulator_running"] is True

        status = sim_client.get("/api/v1/simulator/status")
        assert status.status_code == 200
        assert status.json()["active_scenario"] == "normal"

        _remove_simulator_delays(sim_client)
        apply_resp = sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "multi_fault"},
        )
        assert apply_resp.status_code == 200
        assert apply_resp.json()["active_scenario"] == "multi_fault"

        current = sim_client.get("/api/v1/sensors/current").json()
        assert current["source"] == "simulated"
        assert all(item["value"] is not None for item in current["items"])

        machine = sim_client.get("/api/v1/machine/status").json()
        assert machine["data_source"] == "simulated"
        assert "synthetic simulated values" in machine["note"]

        history = sim_client.get(
            "/api/v1/sensors/air_pressure/history"
        ).json()
        assert history["source"] == "simulated"
        assert history["points"]

        events = sim_client.get("/api/v1/events?limit=10").json()["items"]
        assert any(
            event["source"] == "simulated"
            and "multi_fault" in event["message"]
            for event in events
        )

        alarms = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(alarms) == 10
        assert len({alarm["code"] for alarm in alarms}) == 10
        assert all(alarm["source"] == "simulated" for alarm in alarms)
        oil_alarm = next(
            alarm for alarm in alarms if alarm["sensor_id"] == "hydraulic_oil_level"
        )
        assert oil_alarm["severity"] == "alarm"

        alarm_ids = {alarm["code"]: alarm["alarm_id"] for alarm in alarms}
        sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "multi_fault"},
        )
        repeated = sim_client.get("/api/v1/alarms/active").json()["items"]
        assert len(repeated) == 10
        assert {alarm["code"]: alarm["alarm_id"] for alarm in repeated} == alarm_ids

