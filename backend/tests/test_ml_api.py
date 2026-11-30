'''Unit tests for the ML API endpoints.

These tests spin up the FastAPI app with a temporary Settings configuration that
uses isolated ``datasets_dir`` and ``artifacts_dir`` directories.  They verify:

* ``GET /ml/status`` reports ``unavailable`` when no checkpoint exists and
  ``ready`` when a checkpoint file is present.
* ``GET /ml/metrics`` mirrors the same behaviour for ``metrics.json``.
* ``POST /ml/inference/run`` returns a valid prediction when the checkpoint and
  a synthetic H5 dataset are available, and raises the appropriate HTTP
  errors otherwise.
''' 

import json
import os
import tempfile
from pathlib import Path

import h5py
import pytest
import torch
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from ml.model import VibrationCNN1D, save_checkpoint

WINDOW_LEN = 2048
CHANNELS = ["X", "Y", "Z"]

@pytest.fixture
def temp_settings():
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir)
        settings = Settings(
            machine_id="test-machine",
            db_path=base / "test.db",
            datasets_dir=base / "datasets",
            artifacts_dir=base / "artifacts",
            enable_simulator=False,
            stale_after_seconds=15,
            cors_origins=["*"],
            api_prefix="/api/v1",
        )
        # ensure dirs exist
        settings.datasets_dir.mkdir(parents=True, exist_ok=True)
        settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
        yield settings

@pytest.fixture
def client(temp_settings):
    app = create_app(custom_settings=temp_settings)
    return TestClient(app)

def create_dummy_checkpoint(settings: Settings, model_id: str = "dummy-model"):
    model = VibrationCNN1D()
    payload = {
        "model_id": model_id,
        "version": "1.0.test",
        "trained_at": "2026-12-01T00:00:00Z",
        "classes": ["good", "bad"],
        "input_spec": {"window_len": WINDOW_LEN, "channels": CHANNELS},
        "channel_mean": [0.0, 0.0, 0.0],
        "channel_std": [1.0, 1.0, 1.0],
        "state_dict": model.state_dict(),
    }
    ckpt_path = settings.artifacts_dir / "model_checkpoint.pt"
    torch.save(payload, ckpt_path)
    return ckpt_path

def create_dummy_metrics(settings: Settings):
    metrics = {
        "available": True,
        "model_id": "dummy-model",
        "evaluated_on": "test split",
        "metrics": {"accuracy": 0.99},
        "confusion_matrix": {"labels": ["good", "bad"], "matrix": [[95, 5], [2, 98]]},
        "per_class": [],
        "history": [],
    }
    path = settings.artifacts_dir / "metrics.json"
    path.write_text(json.dumps(metrics))
    return path

def create_dummy_h5_dataset(settings: Settings, dataset_id: str = "dummy"):
    data = (torch.randn(WINDOW_LEN, 3) * 0.1).numpy().astype("float32")
    file_path = settings.datasets_dir / f"{dataset_id}.h5"
    with h5py.File(str(file_path), "w") as f:
        f.create_dataset("data", data=data)
        f.attrs["label"] = 0
        f.attrs["machine_id"] = "M01"
        f.attrs["process_id"] = 1
    return file_path

def test_status_unavailable(client):
    resp = client.get("/api/v1/ml/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unavailable"

def test_status_ready(temp_settings, client):
    create_dummy_checkpoint(temp_settings)
    resp = client.get("/api/v1/ml/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ready"
    assert data["model_id"] == "dummy-model"

def test_metrics_unavailable(client):
    resp = client.get("/api/v1/ml/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is False

def test_metrics_available(temp_settings, client):
    create_dummy_metrics(temp_settings)
    resp = client.get("/api/v1/ml/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is True
    assert data["model_id"] == "dummy-model"

def test_inference_success(temp_settings, client):
    # Prepare checkpoint, metrics, and a dummy dataset.
    create_dummy_checkpoint(temp_settings)
    create_dummy_h5_dataset(temp_settings, "dummy")
    payload = {"model_id": None, "input": {"dataset_id": "dummy", "window_start_index": 0}}
    resp = client.post("/api/v1/ml/inference/run", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["source"] == "model"
    pred = data["prediction"]
    assert pred["label"] in ["good", "bad"]
    assert set(pred["classes"]) == {"good", "bad"}
    assert isinstance(pred["probabilities"], dict)
    preview = data["signals_preview"]
    assert preview["channels"] == CHANNELS
    assert isinstance(preview["samples"], list)

def test_inference_no_checkpoint(temp_settings, client):
    # No checkpoint file – expect 503.
    create_dummy_h5_dataset(temp_settings, "dummy")
    payload = {"model_id": None, "input": {"dataset_id": "dummy", "window_start_index": 0}}
    resp = client.post("/api/v1/ml/inference/run", json=payload)
    assert resp.status_code == 503

def test_inference_missing_dataset(temp_settings, client):
    create_dummy_checkpoint(temp_settings)
    payload = {"model_id": None, "input": {"dataset_id": "nonexistent", "window_start_index": 0}}
    resp = client.post("/api/v1/ml/inference/run", json=payload)
    assert resp.status_code == 404

