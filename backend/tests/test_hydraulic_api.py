"""API tests for actual hydraulic artifacts and their unavailable states."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

from fastapi.testclient import TestClient
import numpy as np

from app.routers import hydraulic as hydraulic_router
from app.config import Settings
from ml.hydraulic_model import (
    HYDRAULIC_CLASS_LABELS,
    HYDRAULIC_CLASS_VALUES,
    HydraulicMultiOutputNet,
    save_hydraulic_checkpoint,
)
from ml.uci_dataset import PROFILE_TARGET_COLUMNS, UCI_FEATURE_NAMES


def _configure_hydraulic_artifacts(
    client: TestClient,
    settings: Settings,
    tmp_path: Path,
) -> tuple[Path, Path]:
    artifacts_dir = tmp_path / "hydraulic-artifacts"
    processed_dir = tmp_path / "hydraulic-processed"
    artifacts_dir.mkdir(parents=True)
    processed_dir.mkdir(parents=True)
    client.app.state.settings = replace(
        settings,
        hydraulic_artifacts_dir=artifacts_dir,
        hydraulic_processed_dir=processed_dir,
    )
    model = HydraulicMultiOutputNet(input_dim=136)
    checkpoint_path = artifacts_dir / "hydraulic_multitask.pt"
    save_hydraulic_checkpoint(checkpoint_path, model)
    metadata = {
        "model_id": "uci-hydraulic-multitask-mlp",
        "version": "1.0.test",
        "task": "Four-output hydraulic component condition classification",
        "dataset_name": "UCI Condition Monitoring of Hydraulic Systems",
        "dataset_source": "UCI Machine Learning Repository",
        "trained_at": "2026-01-01T00:00:00+00:00",
        "input_spec": {
            "feature_count": 136,
            "feature_names": list(UCI_FEATURE_NAMES),
        },
        "targets": {
            name: {
                "class_values": list(HYDRAULIC_CLASS_VALUES[name]),
                "class_labels": HYDRAULIC_CLASS_LABELS[name],
            }
            for name in PROFILE_TARGET_COLUMNS
        },
        "preprocessing": {"mean": [0.0] * 136, "scale": [1.0] * 136},
        "training": {"seed": 42, "best_epoch": 1},
        "data": {"cycle_count": 5},
    }
    (artifacts_dir / "hydraulic_metadata.json").write_text(
        json.dumps(metadata), encoding="utf-8"
    )
    np.savez_compressed(
        processed_dir / "uci_hydraulic_features.npz",
        features=np.ones((5, 136), dtype=np.float32),
        feature_names=np.asarray(UCI_FEATURE_NAMES, dtype=np.str_),
        test_indices=np.array([3, 4], dtype=np.int64),
    )
    return artifacts_dir, processed_dir


def test_hydraulic_endpoints_are_unavailable_without_artifacts(
    client: TestClient,
    test_settings: Settings,
) -> None:
    client.app.state.settings = replace(
        test_settings,
        hydraulic_artifacts_dir=test_settings.artifacts_dir / "no-hydraulic-model",
        hydraulic_processed_dir=test_settings.datasets_dir / "no-hydraulic-data",
    )

    status = client.get("/api/v1/hydraulic/model/status")
    assert status.status_code == 200
    assert status.json()["status"] == "unavailable"
    assert status.json()["source"] == "none"

    metrics = client.get("/api/v1/hydraulic/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["available"] is False

    inference = client.post("/api/v1/hydraulic/inference", json={})
    assert inference.status_code == 503
    assert inference.json()["error"]["code"] == "HYDRAULIC_MODEL_UNAVAILABLE"


def test_hydraulic_inference_returns_four_real_model_heads(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(
        client,
        test_settings,
        tmp_path,
    )

    status = client.get("/api/v1/hydraulic/model/status")
    assert status.status_code == 200
    assert status.json()["status"] == "ready"
    assert status.json()["dataset_source"] == "UCI Machine Learning Repository"

    result = client.post(
        "/api/v1/hydraulic/inference",
        json={"cycle_index": 3},
    )
    assert result.status_code == 200
    response = result.json()
    assert response["source"] == "model"
    assert response["cycle_index"] == 3
    assert set(response["predictions"]) == set(PROFILE_TARGET_COLUMNS)
    for prediction in response["predictions"].values():
        assert isinstance(prediction["value"], int)
        assert prediction["label"]
        assert 0.0 <= prediction["confidence"] <= 1.0
        assert abs(sum(item["probability"] for item in prediction["probabilities"]) - 1) < 1e-5


def test_hydraulic_model_cache_is_reused_and_invalidated(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
    monkeypatch,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(client, test_settings, tmp_path)
    original_loader = hydraulic_router.load_hydraulic_checkpoint
    load_count = 0

    def counted_loader(*args, **kwargs):
        nonlocal load_count
        load_count += 1
        return original_loader(*args, **kwargs)

    monkeypatch.setattr(hydraulic_router, "load_hydraulic_checkpoint", counted_loader)

    assert client.get("/api/v1/hydraulic/model/status").json()["status"] == "ready"
    assert client.get("/api/v1/hydraulic/model/status").json()["status"] == "ready"
    assert client.post("/api/v1/hydraulic/inference", json={}).status_code == 200
    assert load_count == 1

    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["version"] = "1.0.updated"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    updated_status = client.get("/api/v1/hydraulic/model/status")
    assert updated_status.json()["version"] == "1.0.updated"
    assert load_count == 2

    save_hydraulic_checkpoint(
        artifacts_dir / "hydraulic_multitask.pt",
        HydraulicMultiOutputNet(input_dim=136),
    )
    assert client.get("/api/v1/hydraulic/model/status").json()["status"] == "ready"
    assert load_count == 3


def test_hydraulic_model_cache_does_not_retain_invalid_artifacts(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(
        client,
        test_settings,
        tmp_path,
    )
    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metadata = metadata_path.read_text(encoding="utf-8")
    metadata_path.write_text("{invalid json", encoding="utf-8")

    invalid_status = client.get("/api/v1/hydraulic/model/status")
    assert invalid_status.status_code == 200
    assert invalid_status.json()["status"] == "unavailable"

    metadata_path.write_text(metadata, encoding="utf-8")
    repaired_status = client.get("/api/v1/hydraulic/model/status")
    assert repaired_status.status_code == 200
    assert repaired_status.json()["status"] == "ready"


def test_hydraulic_model_cache_tracks_artifact_path_changes(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    first_artifacts, _ = _configure_hydraulic_artifacts(
        client,
        test_settings,
        tmp_path / "first",
    )
    first_status = client.get("/api/v1/hydraulic/model/status")
    assert first_status.json()["version"] == "1.0.test"

    second_artifacts, _ = _configure_hydraulic_artifacts(
        client,
        test_settings,
        tmp_path / "second",
    )
    metadata_path = second_artifacts / "hydraulic_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["version"] = "2.0.second-path"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    second_status = client.get("/api/v1/hydraulic/model/status")
    assert second_status.json()["version"] == "2.0.second-path"
    assert first_artifacts != second_artifacts


def test_hydraulic_model_rejects_feature_order_mismatch(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(client, test_settings, tmp_path)
    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["input_spec"]["feature_names"].reverse()
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    status = client.get("/api/v1/hydraulic/model/status")
    assert status.status_code == 200
    assert status.json()["status"] == "unavailable"
    inference = client.post("/api/v1/hydraulic/inference", json={})
    assert inference.status_code == 503
    assert inference.json()["error"]["code"] == "HYDRAULIC_MODEL_INVALID"


def test_hydraulic_model_rejects_malformed_feature_count(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(client, test_settings, tmp_path)
    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["input_spec"]["feature_count"] = None
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    status = client.get("/api/v1/hydraulic/model/status")
    assert status.status_code == 200
    assert status.json()["status"] == "unavailable"
    inference = client.post("/api/v1/hydraulic/inference", json={})
    assert inference.status_code == 503
    assert inference.json()["error"]["code"] == "HYDRAULIC_MODEL_INVALID"


def test_hydraulic_inference_rejects_processed_feature_order_mismatch(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    _, processed_dir = _configure_hydraulic_artifacts(client, test_settings, tmp_path)
    names = list(UCI_FEATURE_NAMES)
    names.reverse()
    np.savez_compressed(
        processed_dir / "uci_hydraulic_features.npz",
        features=np.ones((5, 136), dtype=np.float32),
        feature_names=np.asarray(names, dtype=np.str_),
        test_indices=np.array([3, 4], dtype=np.int64),
    )

    inference = client.post("/api/v1/hydraulic/inference", json={"cycle_index": 3})
    assert inference.status_code == 503
    assert inference.json()["error"]["code"] == "HYDRAULIC_DATA_INVALID"


def test_hydraulic_inference_rejects_invalid_test_indices(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    _, processed_dir = _configure_hydraulic_artifacts(client, test_settings, tmp_path)
    np.savez_compressed(
        processed_dir / "uci_hydraulic_features.npz",
        features=np.ones((5, 136), dtype=np.float32),
        feature_names=np.asarray(UCI_FEATURE_NAMES, dtype=np.str_),
        test_indices=np.array([[3, 4]], dtype=np.int64),
    )

    inference = client.post("/api/v1/hydraulic/inference", json={"cycle_index": 3})
    assert inference.status_code == 503
    assert inference.json()["error"]["code"] == "HYDRAULIC_DATA_INVALID"


def test_hydraulic_inference_validates_dimension_and_test_split(
    client: TestClient,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    artifacts_dir, _ = _configure_hydraulic_artifacts(
        client,
        test_settings,
        tmp_path,
    )

    bad_dimension = client.post(
        "/api/v1/hydraulic/inference",
        json={"features": [0.0, 1.0]},
    )
    assert bad_dimension.status_code == 422
    assert bad_dimension.json()["error"]["code"] == "INVALID_HYDRAULIC_FEATURE_DIMENSION"

    non_finite = client.post(
        "/api/v1/hydraulic/inference",
        content='{"features": [NaN' + ", 0.0" * 135 + "]}",
        headers={"Content-Type": "application/json"},
    )
    assert non_finite.status_code == 422
    assert non_finite.json()["error"]["code"] == "NON_FINITE_HYDRAULIC_FEATURE"

    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["preprocessing"]["mean"][0] = -3.0e38
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    overflow_after_scaling = client.post(
        "/api/v1/hydraulic/inference",
        json={"features": [3.0e38] + [0.0] * 135},
    )
    assert overflow_after_scaling.status_code == 422
    assert (
        overflow_after_scaling.json()["error"]["code"]
        == "NON_FINITE_HYDRAULIC_FEATURE"
    )

    train_cycle = client.post(
        "/api/v1/hydraulic/inference",
        json={"cycle_index": 0},
    )
    assert train_cycle.status_code == 422
    assert train_cycle.json()["error"]["code"] == "CYCLE_NOT_IN_TEST_SPLIT"

    both_inputs = client.post(
        "/api/v1/hydraulic/inference",
        json={"features": [0.0] * 136, "cycle_index": 3},
    )
    assert both_inputs.status_code == 422
    assert both_inputs.json()["error"]["code"] == "AMBIGUOUS_HYDRAULIC_INPUT"
