"""Tests for recording-level Bosch vibration inference.

All tests use temporary HDF5 files and in-memory VibrationCNN1D weights;
no real Bosch dataset or checkpoint file is required.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

import h5py
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import ModelRegistryModel
from app.services.bosch_inference import (
    DEFAULT_THRESHOLD,
    _resolve_safe_path,
    run_recording_inference,
)
from ml.model import VibrationCNN1D, save_checkpoint


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

WINDOW_SIZE = 2048
STRIDE = 1024
CHANNELS = ["X", "Y", "Z"]
INPUT_SPEC = {
    "channels": CHANNELS,
    "sampling_rate_hz": 2000,
    "window_size": WINDOW_SIZE,
    "stride": STRIDE,
    "detrend_dc": True,
}


def _make_checkpoint(path: Path) -> Path:
    """Write a randomly initialised (but structurally valid) checkpoint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    model = VibrationCNN1D(in_channels=3, num_classes=2)
    save_checkpoint(
        path=path,
        model=model,
        classes=["good", "bad"],
        input_spec=INPUT_SPEC,
        channel_mean=[0.0, 0.0, 0.0],
        channel_std=[1.0, 1.0, 1.0],
    )
    return path


def _write_h5(path: Path, n_samples: int = 4096, corrupt: bool = False) -> None:
    """Write a minimal Bosch-layout HDF5 file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    arr = rng.normal(0.0, 0.5, size=(n_samples, 3)).astype(np.float32)
    with h5py.File(path, "w") as hf:
        if corrupt:
            hf.create_dataset("other_key", data=arr)   # missing vibration_data
        else:
            ds = hf.create_dataset("vibration_data", data=arr)
            ds.attrs["sampling_rate_hz"] = 2000.0


def _register_model(client: TestClient, settings: Settings) -> None:
    ckpt_path = _make_checkpoint(settings.artifacts_dir / "vibration_cnn1d.pt")
    with client.app.state.session_factory() as session:
        session.add(
            ModelRegistryModel(
                model_id="bosch-vib-cnn1d",
                version="1.0.test",
                task="Binary Vibration Anomaly Classification (good vs bad)",
                dataset_name="Bosch CNC Machining Dataset",
                classes_json=json.dumps(["good", "bad"]),
                input_spec_json=json.dumps(INPUT_SPEC),
                artifact_path=str(ckpt_path),
                metrics_json=None,
                trained_at=datetime.now(timezone.utc),
                is_active=True,
            )
        )
        session.commit()


# ---------------------------------------------------------------------------
# Unit tests: _resolve_safe_path
# ---------------------------------------------------------------------------


class TestResolveSafePath:
    def test_valid_relative_path_resolves_inside_root(self, tmp_path: Path) -> None:
        result = _resolve_safe_path("M01/OP00/good/rec.h5", tmp_path)
        assert result == (tmp_path / "M01" / "OP00" / "good" / "rec.h5").resolve()

    def test_rejects_absolute_unix_path(self, tmp_path: Path) -> None:
        from app.errors import ApiError
        with pytest.raises(ApiError) as exc_info:
            _resolve_safe_path("/etc/passwd", tmp_path)
        assert exc_info.value.code == "ABSOLUTE_PATH_REJECTED"

    def test_rejects_absolute_windows_path(self, tmp_path: Path) -> None:
        from app.errors import ApiError
        with pytest.raises(ApiError) as exc_info:
            _resolve_safe_path("C:\\Windows\\System32\\drivers\\etc\\hosts", tmp_path)
        assert exc_info.value.code == "ABSOLUTE_PATH_REJECTED"

    def test_rejects_path_traversal(self, tmp_path: Path) -> None:
        from app.errors import ApiError
        with pytest.raises(ApiError) as exc_info:
            _resolve_safe_path("../../secret.h5", tmp_path)
        assert exc_info.value.code == "PATH_TRAVERSAL_REJECTED"

    def test_rejects_empty_path(self, tmp_path: Path) -> None:
        from app.errors import ApiError
        with pytest.raises(ApiError) as exc_info:
            _resolve_safe_path("", tmp_path)
        assert exc_info.value.code == "INVALID_RECORDING_PATH"

    def test_rejects_whitespace_only_path(self, tmp_path: Path) -> None:
        from app.errors import ApiError
        with pytest.raises(ApiError) as exc_info:
            _resolve_safe_path("   ", tmp_path)
        assert exc_info.value.code == "INVALID_RECORDING_PATH"


# ---------------------------------------------------------------------------
# Unit tests: run_recording_inference (service function, no HTTP layer)
# ---------------------------------------------------------------------------


class TestRunRecordingInferenceService:
    @pytest.fixture()
    def data_dir(self, tmp_path: Path) -> Path:
        d = tmp_path / "bosch_data"
        d.mkdir()
        return d

    @pytest.fixture()
    def ckpt(self, tmp_path: Path):
        from ml.model import load_checkpoint
        path = _make_checkpoint(tmp_path / "ckpt" / "vibration_cnn1d.pt")
        model, payload = load_checkpoint(path, device="cpu")
        return model, payload

    def test_valid_recording_returns_expected_shape(
        self, data_dir: Path, ckpt
    ) -> None:
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "good" / "rec_001.h5"
        _write_h5(rec_path, n_samples=4096)

        result = run_recording_inference(
            recording_path="M01/OP00/good/rec_001.h5",
            model=model,
            payload=payload,
            data_dir=data_dir,
            threshold=DEFAULT_THRESHOLD,
        )

        assert result["predicted_label"] in ("good", "bad")
        assert 0.0 <= result["bad_probability"] <= 1.0
        assert result["threshold"] == DEFAULT_THRESHOLD
        # (4096 - 2048) // 1024 + 1 == 3
        assert result["window_count"] == 3
        assert result["n_samples"] == 4096
        assert result["machine"] == "M01"
        assert result["operation"] == "OP00"
        assert result["label_hint"] == "good"
        assert result["inference_time_ms"] >= 0.0

    def test_window_count_exact_calculation(self, data_dir: Path, ckpt) -> None:
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "bad" / "rec_002.h5"
        # 5 windows: (7168 - 2048) // 1024 + 1 == 6
        _write_h5(rec_path, n_samples=7168)
        result = run_recording_inference(
            recording_path="M01/OP00/bad/rec_002.h5",
            model=model,
            payload=payload,
            data_dir=data_dir,
        )
        assert result["window_count"] == 6

    def test_recording_shorter_than_window_raises(
        self, data_dir: Path, ckpt
    ) -> None:
        from app.errors import ApiError
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "good" / "short.h5"
        _write_h5(rec_path, n_samples=512)   # less than 2048
        with pytest.raises(ApiError) as exc_info:
            run_recording_inference(
                recording_path="M01/OP00/good/short.h5",
                model=model,
                payload=payload,
                data_dir=data_dir,
            )
        assert exc_info.value.code == "RECORDING_TOO_SHORT"

    def test_missing_file_raises_404(self, data_dir: Path, ckpt) -> None:
        from app.errors import ApiError
        model, payload = ckpt
        with pytest.raises(ApiError) as exc_info:
            run_recording_inference(
                recording_path="M01/OP00/good/does_not_exist.h5",
                model=model,
                payload=payload,
                data_dir=data_dir,
            )
        assert exc_info.value.code == "RECORDING_NOT_FOUND"
        assert exc_info.value.status_code == 404

    def test_corrupt_h5_raises_422(self, data_dir: Path, ckpt) -> None:
        from app.errors import ApiError
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "good" / "corrupt.h5"
        _write_h5(rec_path, corrupt=True)
        with pytest.raises(ApiError) as exc_info:
            run_recording_inference(
                recording_path="M01/OP00/good/corrupt.h5",
                model=model,
                payload=payload,
                data_dir=data_dir,
            )
        assert exc_info.value.code == "INVALID_RECORDING_DATA"

    def test_non_h5_file_raises_400(self, data_dir: Path, ckpt) -> None:
        from app.errors import ApiError
        model, payload = ckpt
        csv_path = data_dir / "M01" / "OP00" / "good" / "data.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text("X,Y,Z\n0.1,0.2,0.3\n")
        with pytest.raises(ApiError) as exc_info:
            run_recording_inference(
                recording_path="M01/OP00/good/data.csv",
                model=model,
                payload=payload,
                data_dir=data_dir,
            )
        assert exc_info.value.code == "UNSUPPORTED_FILE_TYPE"

    def test_path_traversal_rejected(self, data_dir: Path, ckpt) -> None:
        from app.errors import ApiError
        model, payload = ckpt
        with pytest.raises(ApiError) as exc_info:
            run_recording_inference(
                recording_path="../../outside.h5",
                model=model,
                payload=payload,
                data_dir=data_dir,
            )
        assert exc_info.value.code == "PATH_TRAVERSAL_REJECTED"

    def test_custom_threshold_is_reflected_in_result(
        self, data_dir: Path, ckpt
    ) -> None:
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "good" / "rec.h5"
        _write_h5(rec_path, n_samples=4096)
        result = run_recording_inference(
            recording_path="M01/OP00/good/rec.h5",
            model=model,
            payload=payload,
            data_dir=data_dir,
            threshold=0.50,
        )
        assert result["threshold"] == 0.50

    def test_predicted_label_matches_threshold(
        self, data_dir: Path, ckpt
    ) -> None:
        """Force threshold to 0 (always bad) or 1 (always good) and verify label."""
        model, payload = ckpt
        rec_path = data_dir / "M01" / "OP00" / "good" / "rec.h5"
        _write_h5(rec_path, n_samples=4096)

        always_bad = run_recording_inference(
            recording_path="M01/OP00/good/rec.h5",
            model=model,
            payload=payload,
            data_dir=data_dir,
            threshold=0.0,
        )
        assert always_bad["predicted_label"] == "bad"

        always_good = run_recording_inference(
            recording_path="M01/OP00/good/rec.h5",
            model=model,
            payload=payload,
            data_dir=data_dir,
            threshold=1.0,
        )
        assert always_good["predicted_label"] == "good"


# ---------------------------------------------------------------------------
# Integration tests: POST /api/v1/bosch/recording/infer  (HTTP layer)
# ---------------------------------------------------------------------------


class TestBoschRecordingInferenceEndpoint:
    @pytest.fixture(autouse=True)
    def _setup_data_dir(self, test_settings: Settings) -> None:
        test_settings.bosch_data_dir.mkdir(parents=True, exist_ok=True)

    def _write_recording(
        self,
        settings: Settings,
        relative: str,
        n_samples: int = 4096,
        corrupt: bool = False,
    ) -> str:
        path = settings.bosch_data_dir / relative
        _write_h5(path, n_samples=n_samples, corrupt=corrupt)
        return relative

    def test_model_unavailable_returns_503(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/good/rec.h5"},
        )
        assert resp.status_code == 503
        assert resp.json()["error"]["code"] == "MODEL_UNAVAILABLE"

    def test_valid_recording_returns_200_with_correct_schema(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        rel = self._write_recording(test_settings, "M01/OP00/good/rec.h5")

        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": rel},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["status"] == "ok"
        assert body["source"] == "model"
        assert body["prediction"]["label"] in ("good", "bad")
        assert 0.0 <= body["prediction"]["bad_probability"] <= 1.0
        assert body["prediction"]["threshold"] == DEFAULT_THRESHOLD
        assert body["recording"]["window_count"] == 3   # (4096-2048)//1024+1
        assert body["recording"]["n_samples"] == 4096
        assert body["recording"]["machine"] == "M01"
        assert body["recording"]["operation"] == "OP00"
        assert body["recording"]["label_hint"] == "good"
        # filesystem path must NOT appear anywhere in the response
        assert str(test_settings.bosch_data_dir) not in resp.text

    def test_custom_threshold_returned_in_response(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        self._write_recording(test_settings, "M01/OP00/bad/rec.h5")
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/bad/rec.h5", "threshold": 0.35},
        )
        assert resp.status_code == 200
        assert resp.json()["prediction"]["threshold"] == 0.35

    def test_missing_recording_returns_404(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/good/does_not_exist.h5"},
        )
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "RECORDING_NOT_FOUND"

    def test_corrupt_h5_returns_422(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        self._write_recording(test_settings, "M01/OP00/good/bad_data.h5", corrupt=True)
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/good/bad_data.h5"},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "INVALID_RECORDING_DATA"

    def test_recording_too_short_returns_422(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        self._write_recording(test_settings, "M01/OP00/good/tiny.h5", n_samples=512)
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/good/tiny.h5"},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "RECORDING_TOO_SHORT"

    def test_path_traversal_rejected_with_403(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "../../secret.h5"},
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "PATH_TRAVERSAL_REJECTED"

    def test_absolute_path_rejected_with_400(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "/etc/passwd"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "ABSOLUTE_PATH_REJECTED"

    def test_inference_output_does_not_leak_filesystem_path(
        self, client: TestClient, test_settings: Settings
    ) -> None:
        _register_model(client, test_settings)
        self._write_recording(test_settings, "M01/OP00/good/rec.h5")
        resp = client.post(
            "/api/v1/bosch/recording/infer",
            json={"recording_path": "M01/OP00/good/rec.h5"},
        )
        assert resp.status_code == 200
        # Neither the data dir nor any Windows drive letter path should leak
        body_text = resp.text
        assert str(test_settings.bosch_data_dir).replace("\\", "/") not in body_text
        assert str(test_settings.bosch_data_dir) not in body_text
