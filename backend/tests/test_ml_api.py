"""Integration tests for ML model status, evaluation metrics, and inference endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient
import h5py
import numpy as np

from app.config import Settings
from app.db.models import ModelRegistryModel
from ml.model import VibrationCNN1D, save_checkpoint

WINDOW_SIZE = 2048
CHANNELS = ["X", "Y", "Z"]


def _register_dummy_model(
    client: TestClient,
    settings: Settings,
    model_id: str = "bosch-vib-cnn1d",
    metrics_payload: dict | None = None,
) -> Path:
    ckpt_path = settings.artifacts_dir / "vibration_cnn1d.pt"
    model = VibrationCNN1D(in_channels=3, num_classes=2)
    input_spec = {
        "channels": CHANNELS,
        "sampling_rate_hz": 2000,
        "window_size": WINDOW_SIZE,
        "stride": 1024,
        "detrend_dc": True,
    }
    save_checkpoint(
        path=ckpt_path,
        model=model,
        classes=["good", "bad"],
        input_spec=input_spec,
        channel_mean=[0.0, 0.0, 0.0],
        channel_std=[1.0, 1.0, 1.0],
    )
    with client.app.state.session_factory() as session:
        session.add(
            ModelRegistryModel(
                model_id=model_id,
                version="1.0.test",
                task="Binary Vibration Anomaly Classification (good vs bad)",
                dataset_name="Bosch CNC Machining Dataset",
                classes_json=json.dumps(["good", "bad"]),
                input_spec_json=json.dumps(input_spec),
                artifact_path=str(ckpt_path),
                metrics_json=json.dumps(metrics_payload) if metrics_payload else None,
                trained_at=datetime.now(timezone.utc),
                is_active=True,
            )
        )
        session.commit()
    return ckpt_path


def _upload_dummy_h5_dataset(
    client: TestClient,
    tmp_path: Path,
    rows: int = 4096,
    values: np.ndarray | None = None,
    sampling_rate_hz: float = 2000.0,
) -> str:
    h5_path = tmp_path / "vib_sample.h5"
    arr = (
        values
        if values is not None
        else np.random.default_rng(7)
        .normal(0.0, 0.25, size=(rows, 3))
        .astype(np.float32)
    )
    with h5py.File(h5_path, "w") as hf:
        ds = hf.create_dataset("vibration_data", data=arr)
        ds.attrs["sampling_rate_hz"] = sampling_rate_hz

    with h5_path.open("rb") as fh:
        resp = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("vib_sample.h5", fh, "application/octet-stream")},
            data={"name": "Sample Vibration", "description": "Test H5 upload"},
        )
    assert resp.status_code == 200
    return str(resp.json()["dataset"]["dataset_id"])


def test_model_status_unavailable_by_default(client: TestClient) -> None:
    resp = client.get("/api/v1/model/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unavailable"
    assert data["source"] == "none"


def test_model_status_ready_when_registered(client: TestClient, test_settings: Settings) -> None:
    _register_dummy_model(client, test_settings)
    resp = client.get("/api/v1/model/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ready"
    assert data["source"] == "model"
    assert data["model_id"] == "bosch-vib-cnn1d"
    assert data["classes"] == ["good", "bad"]

    health = client.get("/api/v1/health").json()
    assert health["model_loaded"] is True
    assert health["model_version"] == "1.0.test"


def test_model_status_reuses_loaded_checkpoint(
    client: TestClient,
    test_settings: Settings,
    monkeypatch,
) -> None:
    _register_dummy_model(client, test_settings)
    import app.routers.ml as ml_router

    original_load = ml_router.load_checkpoint
    load_count = 0

    def count_loads(*args, **kwargs):
        nonlocal load_count
        load_count += 1
        return original_load(*args, **kwargs)

    monkeypatch.setattr(ml_router, "load_checkpoint", count_loads)

    first = client.get("/api/v1/model/status")
    second = client.get("/api/v1/model/status")

    assert first.status_code == 200
    assert second.status_code == 200
    assert load_count == 1


def test_model_status_reports_invalid_checkpoint_unavailable(
    client: TestClient,
    test_settings: Settings,
) -> None:
    test_settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    (test_settings.artifacts_dir / "vibration_cnn1d.pt").write_bytes(b"invalid")

    response = client.get("/api/v1/model/status")

    assert response.status_code == 200
    assert response.json()["status"] == "unavailable"
    assert response.json()["source"] == "none"


def test_metrics_unavailable_and_available(client: TestClient, test_settings: Settings) -> None:
    unavail = client.get("/api/v1/metrics")
    assert unavail.status_code == 200
    assert unavail.json()["available"] is False

    metrics_payload = {
        "available": True,
        "model_id": "bosch-vib-cnn1d",
        "evaluated_on": "Held-out test split",
        "metrics": {"accuracy": 0.95, "f1_macro": 0.91},
        "confusion_matrix": {"labels": ["good", "bad"], "matrix": [[90, 5], [5, 100]]},
        "per_class": [
            {"class_name": "good", "precision": 0.9474, "recall": 0.9474, "f1": 0.9474, "support": 95},
            {"class_name": "bad", "precision": 0.9524, "recall": 0.9524, "f1": 0.9524, "support": 105},
        ],
        "history": [{"epoch": 1, "train_loss": 0.4, "val_loss": 0.35, "train_acc": 0.85, "val_acc": 0.88}],
    }
    _register_dummy_model(client, test_settings, metrics_payload=metrics_payload)

    avail = client.get("/api/v1/metrics")
    assert avail.status_code == 200
    body = avail.json()
    assert body["available"] is True
    assert body["model_id"] == "bosch-vib-cnn1d"
    assert body["confusion_matrix"]["labels"] == ["good", "bad"]


def test_inference_requires_model_and_valid_dataset_window(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    ds_id = _upload_dummy_h5_dataset(client, tmp_path)

    # Without model -> 503 MODEL_UNAVAILABLE
    no_model = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": ds_id, "window_start_index": 0}},
    )
    assert no_model.status_code == 503
    assert no_model.json()["error"]["code"] == "MODEL_UNAVAILABLE"

    _register_dummy_model(client, test_settings)

    # Missing dataset -> 404 DATASET_NOT_FOUND
    missing_ds = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": "ds-nonexistent", "window_start_index": 0}},
    )
    assert missing_ds.status_code == 404
    assert missing_ds.json()["error"]["code"] == "DATASET_NOT_FOUND"

    # Out-of-range window -> 400 INVALID_WINDOW_RANGE
    bad_win = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": ds_id, "window_start_index": 3500}},
    )
    assert bad_win.status_code == 400
    assert bad_win.json()["error"]["code"] == "INVALID_WINDOW_RANGE"

    # Valid inference
    ok = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": ds_id, "window_start_index": 0}},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["status"] == "ok"
    assert data["source"] == "model"
    assert data["prediction"]["label"] in ["good", "bad"]
    assert data["prediction"]["classes"] == ["good", "bad"]
    assert isinstance(data["signals_preview"]["sampling_rate_hz"], float)
    assert len(data["signals_preview"]["samples"]) == 128


def test_inference_rejects_non_finite_window(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    values = np.ones((4096, 3), dtype=np.float32)
    values[0, 0] = np.nan
    ds_id = _upload_dummy_h5_dataset(client, tmp_path, values=values)
    _register_dummy_model(client, test_settings)

    response = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": ds_id, "window_start_index": 0}},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "NON_FINITE_SIGNAL"


def test_inference_rejects_wrong_sampling_rate(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    ds_id = _upload_dummy_h5_dataset(
        client, tmp_path, sampling_rate_hz=1000.0
    )
    _register_dummy_model(client, test_settings)

    response = client.post(
        "/api/v1/inference/run",
        json={"input": {"dataset_id": ds_id, "window_start_index": 0}},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_SAMPLING_RATE"
