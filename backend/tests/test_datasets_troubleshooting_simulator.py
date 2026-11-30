from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import h5py
import numpy as np

from app.config import Settings
from app.db.models import SensorReadingModel
from app.main import create_app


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


def test_simulator_when_explicitly_enabled(tmp_path: Path) -> None:
    sim_settings = Settings(
        machine_id="CNC-SIM-TEST",
        db_path=tmp_path / "sim_test.db",
        datasets_dir=tmp_path / "datasets",
        artifacts_dir=tmp_path / "artifacts",
        enable_simulator=True,
        stale_after_seconds=15,
        cors_origins=["http://localhost:5173"],
    )
    app = create_app(sim_settings)
    with TestClient(app) as sim_client:
        health = sim_client.get("/api/v1/health").json()
        assert health["demo_mode"] is True
        assert health["simulator_running"] is True

        status = sim_client.get("/api/v1/simulator/status")
        assert status.status_code == 200
        assert status.json()["active_scenario"] == "normal"

        # Apply multi_fault twice (or step) and inspect simulated source
        apply_resp = sim_client.post(
            "/api/v1/simulator/scenario",
            json={"scenario": "multi_fault"},
        )
        assert apply_resp.status_code == 200
        assert apply_resp.json()["active_scenario"] == "multi_fault"

        current = sim_client.get("/api/v1/sensors/current").json()
        assert current["source"] == "simulated"

