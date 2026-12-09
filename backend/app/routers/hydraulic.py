"""UCI hydraulic multi-output model endpoints, isolated from CNC vibration APIs."""

from __future__ import annotations

import json
from pathlib import Path
import pickle
import threading
import time
from typing import Any
import zipfile

import numpy as np
from fastapi import APIRouter, Request
import torch

from app.config import Settings
from app.errors import ApiError
from app.schemas.ml import (
    HydraulicInferenceIn,
    HydraulicInferenceResponse,
    HydraulicMetricsResponse,
    HydraulicModelStatusResponse,
)
from ml.hydraulic_evaluate import decode_hydraulic_outputs
from ml.hydraulic_model import load_hydraulic_checkpoint
from ml.uci_dataset import PROFILE_TARGET_COLUMNS, UCI_FEATURE_NAMES

router = APIRouter(prefix="/hydraulic", tags=["hydraulic-ml"])

_ArtifactFingerprint = tuple[str, int, int, int, int]
_HydraulicFingerprint = tuple[_ArtifactFingerprint | None, _ArtifactFingerprint | None]
_hydraulic_model_cache_lock = threading.Lock()
_hydraulic_model_cache_fingerprint: _HydraulicFingerprint | None = None
_hydraulic_model_cache: tuple[torch.nn.Module, dict[str, Any]] | None = None


def _artifact_paths(settings: Settings) -> tuple[Path, Path, Path, Path]:
    artifacts_dir = settings.hydraulic_artifacts_dir
    return (
        artifacts_dir / "hydraulic_multitask.pt",
        artifacts_dir / "hydraulic_metadata.json",
        artifacts_dir / "hydraulic_metrics.json",
        settings.hydraulic_processed_dir / "uci_hydraulic_features.npz",
    )


def _file_fingerprint(path: Path) -> _ArtifactFingerprint | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    if not path.is_file():
        return None
    return (
        str(path.resolve()),
        stat.st_size,
        stat.st_mtime_ns,
        stat.st_ctime_ns,
        stat.st_ino,
    )


def _hydraulic_fingerprint(
    checkpoint_path: Path,
    metadata_path: Path,
) -> _HydraulicFingerprint:
    return (
        _file_fingerprint(checkpoint_path),
        _file_fingerprint(metadata_path),
    )


def _load_hydraulic_model_cached(
    settings: Settings,
) -> tuple[torch.nn.Module, dict[str, Any]]:
    global _hydraulic_model_cache_fingerprint, _hydraulic_model_cache

    checkpoint_path, metadata_path, _, _ = _artifact_paths(settings)
    with _hydraulic_model_cache_lock:
        fingerprint = _hydraulic_fingerprint(checkpoint_path, metadata_path)
        if (
            all(item is not None for item in fingerprint)
            and fingerprint == _hydraulic_model_cache_fingerprint
            and _hydraulic_model_cache is not None
        ):
            return _hydraulic_model_cache

        _hydraulic_model_cache_fingerprint = None
        _hydraulic_model_cache = None
        model, metadata = load_hydraulic_checkpoint(checkpoint_path, metadata_path)
        if (
            all(item is not None for item in fingerprint)
            and fingerprint == _hydraulic_fingerprint(checkpoint_path, metadata_path)
        ):
            _hydraulic_model_cache_fingerprint = fingerprint
            _hydraulic_model_cache = (model, metadata)
        return model, metadata


def _load_model_or_error(
    settings: Settings,
) -> tuple[torch.nn.Module, dict[str, Any]]:
    try:
        return _load_hydraulic_model_cached(settings)
    except FileNotFoundError as exc:
        raise ApiError(
            status_code=503,
            code="HYDRAULIC_MODEL_UNAVAILABLE",
            message="The trained UCI hydraulic model is not available on this backend.",
            details=str(exc),
        ) from exc
    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        pickle.UnpicklingError,
        RuntimeError,
        ValueError,
        OverflowError,
        EOFError,
    ) as exc:
        raise ApiError(
            status_code=503,
            code="HYDRAULIC_MODEL_INVALID",
            message="The stored UCI hydraulic model artifact or metadata is invalid.",
            details=str(exc),
        ) from exc


@router.get("/model/status", response_model=HydraulicModelStatusResponse)
def get_hydraulic_model_status(request: Request) -> HydraulicModelStatusResponse:
    settings: Settings = request.app.state.settings
    try:
        _, metadata = _load_hydraulic_model_cached(settings)
    except FileNotFoundError as exc:
        return HydraulicModelStatusResponse(
            status="unavailable",
            source="none",
            reason=str(exc),
        )
    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        pickle.UnpicklingError,
        RuntimeError,
        ValueError,
        OverflowError,
        EOFError,
    ) as exc:
        return HydraulicModelStatusResponse(
            status="unavailable",
            source="none",
            reason=f"Hydraulic model artifact is invalid: {exc}",
        )

    return HydraulicModelStatusResponse(
        status="ready",
        source="model",
        model_id=metadata["model_id"],
        version=metadata["version"],
        task=metadata["task"],
        dataset_name=metadata["dataset_name"],
        dataset_source=metadata["dataset_source"],
        trained_at=metadata["trained_at"],
        input_spec=metadata["input_spec"],
        targets=metadata["targets"],
        training=metadata["training"],
        data=metadata["data"],
    )


@router.get("/metrics", response_model=HydraulicMetricsResponse)
def get_hydraulic_metrics(request: Request) -> HydraulicMetricsResponse:
    settings: Settings = request.app.state.settings
    _, _, metrics_path, _ = _artifact_paths(settings)
    if not metrics_path.is_file():
        return HydraulicMetricsResponse(
            available=False,
            reason="No held-out UCI hydraulic evaluation has been saved yet.",
        )
    try:
        with metrics_path.open("r", encoding="utf-8") as file:
            metrics = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        return HydraulicMetricsResponse(
            available=False,
            reason=f"Stored UCI hydraulic evaluation could not be read: {exc}",
        )
    if not isinstance(metrics, dict):
        return HydraulicMetricsResponse(
            available=False,
            reason="Stored UCI hydraulic evaluation must contain a JSON object.",
        )
    if metrics.get("available") is not True:
        return HydraulicMetricsResponse(
            available=False,
            reason=str(metrics.get("reason", "UCI hydraulic evaluation is unavailable.")),
        )
    return HydraulicMetricsResponse(**metrics)


@router.post("/inference", response_model=HydraulicInferenceResponse)
def run_hydraulic_inference(
    req: HydraulicInferenceIn,
    request: Request,
) -> HydraulicInferenceResponse:
    settings: Settings = request.app.state.settings
    model, metadata = _load_model_or_error(settings)
    feature_count = int(metadata["input_spec"]["feature_count"])

    if req.features is not None and req.cycle_index is not None:
        raise ApiError(
            status_code=422,
            code="AMBIGUOUS_HYDRAULIC_INPUT",
            message="Provide either a feature vector or a held-out cycle index, not both.",
        )

    cycle_index: int | None = None
    if req.features is not None:
        feature_vector = np.asarray(req.features, dtype=np.float32)
        if feature_vector.ndim != 1 or feature_vector.size != feature_count:
            raise ApiError(
                status_code=422,
                code="INVALID_HYDRAULIC_FEATURE_DIMENSION",
                message=f"Expected {feature_count} hydraulic features, got {feature_vector.size}.",
                details={"expected": feature_count, "received": int(feature_vector.size)},
            )
    else:
        _, _, _, processed_path = _artifact_paths(settings)
        if not processed_path.is_file():
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_UNAVAILABLE",
                message="Processed UCI hydraulic features are not available on this backend.",
            )
        try:
            with np.load(processed_path, allow_pickle=False) as processed:
                matrix = np.asarray(processed["features"], dtype=np.float32)
                test_indices = np.asarray(processed["test_indices"], dtype=np.int64)
                feature_names = np.asarray(processed["feature_names"])
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_INVALID",
                message="Stored UCI hydraulic feature data could not be read.",
                details=str(exc),
            ) from exc
        if (
            feature_names.ndim != 1
            or tuple(str(name) for name in feature_names.tolist()) != UCI_FEATURE_NAMES
        ):
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_INVALID",
                message="Stored UCI hydraulic feature names or order do not match the model schema.",
            )
        if matrix.ndim != 2 or matrix.shape[1] != feature_count:
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_INVALID",
                message=(
                    f"Expected processed feature matrix with {feature_count} columns, "
                    f"got shape {list(matrix.shape)}."
                ),
            )
        if not np.all(np.isfinite(matrix)):
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_INVALID",
                message="Stored UCI hydraulic features contain non-finite values.",
            )
        if (
            test_indices.ndim != 1
            or test_indices.size == 0
            or np.any(test_indices < 0)
            or np.any(test_indices >= matrix.shape[0])
        ):
            raise ApiError(
                status_code=503,
                code="HYDRAULIC_DATA_INVALID",
                message="The stored UCI hydraulic test split indices are invalid.",
            )
        cycle_index = int(test_indices[0]) if req.cycle_index is None else req.cycle_index
        if cycle_index < 0 or cycle_index >= matrix.shape[0]:
            raise ApiError(
                status_code=422,
                code="INVALID_CYCLE_INDEX",
                message=f"Cycle index {cycle_index} is outside the processed dataset.",
            )
        if cycle_index not in set(test_indices.tolist()):
            raise ApiError(
                status_code=422,
                code="CYCLE_NOT_IN_TEST_SPLIT",
                message="Dashboard inference is restricted to cycles in the held-out test split.",
            )
        feature_vector = matrix[cycle_index]

    if not np.all(np.isfinite(feature_vector)):
        raise ApiError(
            status_code=422,
            code="NON_FINITE_HYDRAULIC_FEATURE",
            message="Hydraulic features must contain only finite numbers.",
        )
    preprocessing = metadata["preprocessing"]
    mean = np.asarray(preprocessing["mean"], dtype=np.float32)
    scale = np.asarray(preprocessing["scale"], dtype=np.float32)
    if mean.shape != (feature_count,) or scale.shape != (feature_count,):
        raise ApiError(
            status_code=503,
            code="HYDRAULIC_MODEL_INVALID",
            message="Hydraulic preprocessing metadata does not match the model feature count.",
        )

    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        scaled_features = (feature_vector - mean) / scale
    if not np.all(np.isfinite(scaled_features)):
        raise ApiError(
            status_code=422,
            code="NON_FINITE_HYDRAULIC_FEATURE",
            message="Hydraulic features must remain finite after preprocessing.",
        )
    tensor = torch.from_numpy(scaled_features.copy()).unsqueeze(0)
    start = time.perf_counter()
    model.eval()
    with torch.no_grad():
        outputs = model(tensor)
    predictions = decode_hydraulic_outputs(outputs)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

    if set(predictions) != set(PROFILE_TARGET_COLUMNS):
        raise RuntimeError("Hydraulic model did not return all four target heads.")
    return HydraulicInferenceResponse(
        status="ok",
        source="model",
        model_id=metadata["model_id"],
        model_version=metadata["version"],
        inference_time_ms=elapsed_ms,
        cycle_index=cycle_index,
        predictions=predictions,
    )
