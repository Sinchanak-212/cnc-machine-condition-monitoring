"""FastAPI router exposing ML model status, evaluation metrics, and inference."""

from __future__ import annotations

from datetime import timezone
import json
import logging
import pickle
from pathlib import Path
import threading
import time
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
import torch

from app.config import Settings
from app.db.models import DatasetModel, ModelRegistryModel
from app.errors import ApiError
from app.routers.health import get_db_session
from app.schemas.ml import (
    BoschRecordingInferenceIn,
    BoschRecordingInferenceResponse,
    BoschRecordingMetadataOut,
    BoschRecordingPredictionOut,
    InferencePredictionOut,
    InferenceRunIn,
    InferenceRunResponse,
    MetricsAvailableResponse,
    MetricsUnavailableResponse,
    ModelStatusResponse,
    SignalsPreviewOut,
)
from app.services.dataset_service import load_vibration_array_from_dataset
from app.services.bosch_inference import (
    DEFAULT_THRESHOLD,
    run_recording_inference,
)
from ml.features import normalize_window
from ml.model import VibrationCNN1D, load_checkpoint

router = APIRouter(tags=["ml"])
logger = logging.getLogger(__name__)

_BoschFingerprint = tuple[str, int, int, int, int]
_bosch_model_cache_lock = threading.Lock()
_bosch_model_cache_fingerprint: _BoschFingerprint | None = None
_bosch_model_cache: tuple[VibrationCNN1D, dict[str, Any]] | None = None
_MODEL_LOAD_ERRORS = (
    EOFError,
    KeyError,
    OSError,
    pickle.UnpicklingError,
    RuntimeError,
    TypeError,
    ValueError,
)


def _file_fingerprint(path: Path) -> _BoschFingerprint | None:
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


def _load_model_cached(
    checkpoint_path: Path,
) -> tuple[VibrationCNN1D, dict[str, Any]]:
    global _bosch_model_cache_fingerprint, _bosch_model_cache

    with _bosch_model_cache_lock:
        fingerprint = _file_fingerprint(checkpoint_path)
        if fingerprint is None:
            raise FileNotFoundError("Bosch checkpoint does not exist.")
        if (
            fingerprint == _bosch_model_cache_fingerprint
            and _bosch_model_cache is not None
        ):
            return _bosch_model_cache

        _bosch_model_cache_fingerprint = None
        _bosch_model_cache = None
        model, payload = load_checkpoint(checkpoint_path, device="cpu")
        if _file_fingerprint(checkpoint_path) != fingerprint:
            raise RuntimeError("Bosch checkpoint changed while it was being loaded.")
        _bosch_model_cache_fingerprint = fingerprint
        _bosch_model_cache = (model, payload)
        return _bosch_model_cache


def _validate_registry_metadata(
    reg: ModelRegistryModel | None,
    payload: dict[str, Any],
) -> None:
    if reg is None:
        return
    if (
        json.loads(reg.classes_json) != payload.get("classes")
        or json.loads(reg.input_spec_json) != payload.get("input_spec")
    ):
        raise ValueError("Bosch registry metadata does not match the checkpoint.")


def _find_checkpoint(
    settings: Settings,
    db: Session,
) -> tuple[ModelRegistryModel | None, Path | None]:
    """Return active ModelRegistryModel (if any) and existing checkpoint Path."""
    reg = db.execute(
        select(ModelRegistryModel).where(ModelRegistryModel.is_active.is_(True))
    ).scalar_one_or_none()
    if reg is not None:
        reg_path = Path(reg.artifact_path)
        if reg_path.is_file():
            return reg, reg_path
        reg = None

    # Try the dedicated Bosch checkpoint path from settings first
    bosch_ckpt = settings.bosch_checkpoint_path
    if bosch_ckpt.is_file():
        return reg, bosch_ckpt

    for name in ("vibration_cnn1d.pt", "model_checkpoint.pt"):
        candidate = settings.artifacts_dir / name
        if candidate.is_file():
            return reg, candidate

    return reg, None


@router.get("/model/status", response_model=ModelStatusResponse)
def get_model_status(
    request: Request,
    db: Session = Depends(get_db_session),
) -> ModelStatusResponse:
    settings: Settings = request.app.state.settings
    reg, ckpt_path = _find_checkpoint(settings, db)
    if ckpt_path is None:
        return ModelStatusResponse(
            status="unavailable",
            source="none",
            reason="No trained model is registered on the backend. Predictions are unavailable.",
        )

    try:
        _, payload = _load_model_cached(ckpt_path)
        _validate_registry_metadata(reg, payload)
    except _MODEL_LOAD_ERRORS as exc:
        logger.error(
            "Bosch model artifact is unavailable or invalid (%s).",
            type(exc).__name__,
        )
        return ModelStatusResponse(
            status="unavailable",
            source="none",
            reason="No valid Bosch model artifact is available. Check backend logs for details.",
        )

    if reg is not None:
        trained_at = (
            reg.trained_at.replace(tzinfo=timezone.utc)
            if reg.trained_at.tzinfo is None
            else reg.trained_at.astimezone(timezone.utc)
        ).isoformat()
        classes = json.loads(reg.classes_json)
        input_spec = json.loads(reg.input_spec_json)
        return ModelStatusResponse(
            status="ready",
            source="model",
            model_id=reg.model_id,
            version=reg.version,
            task=reg.task,
            dataset_name=reg.dataset_name,
            classes=classes,
            input_spec=input_spec,
            trained_at=trained_at,
        )

    return ModelStatusResponse(
        status="ready",
        source="model",
        model_id=payload.get("model_id", "bosch-vib-cnn1d"),
        version=payload.get("version", "1.0.0"),
        task=payload.get("task", "Binary Vibration Anomaly Classification (good vs bad)"),
        dataset_name=payload.get("dataset_name", "Bosch CNC Machining Dataset"),
        classes=payload.get("classes", ["good", "bad"]),
        input_spec=payload.get("input_spec"),
        trained_at=payload.get("trained_at"),
    )


@router.get(
    "/metrics",
    response_model=MetricsAvailableResponse | MetricsUnavailableResponse,
)
def get_metrics(
    request: Request,
    db: Session = Depends(get_db_session),
) -> MetricsAvailableResponse | MetricsUnavailableResponse:
    settings: Settings = request.app.state.settings
    reg = db.execute(
        select(ModelRegistryModel).where(ModelRegistryModel.is_active.is_(True))
    ).scalar_one_or_none()

    raw_payload: dict[str, Any] | None = None
    if reg is not None and reg.metrics_json:
        raw_payload = json.loads(reg.metrics_json)
    else:
        metrics_path = settings.artifacts_dir / "metrics.json"
        if metrics_path.is_file():
            with metrics_path.open("r", encoding="utf-8") as fp:
                raw_payload = json.load(fp)

    if not raw_payload or raw_payload.get("available") is False:
        reason = (
            raw_payload.get("reason")
            if isinstance(raw_payload, dict) and raw_payload.get("reason")
            else "No real model evaluation results have been generated yet."
        )
        return MetricsUnavailableResponse(available=False, reason=str(reason))

    return MetricsAvailableResponse(**raw_payload)


def _load_model_or_error(
    checkpoint_path: Path,
    reg: ModelRegistryModel | None,
) -> tuple[VibrationCNN1D, dict[str, Any]]:
    try:
        model, payload = _load_model_cached(checkpoint_path)
        _validate_registry_metadata(reg, payload)
        return model, payload
    except FileNotFoundError as exc:
        raise ApiError(
            status_code=503,
            code="MODEL_UNAVAILABLE",
            message="No trained Bosch model is available for inference.",
        ) from exc
    except _MODEL_LOAD_ERRORS as exc:
        logger.error(
            "Bosch model artifact is unavailable or invalid (%s).",
            type(exc).__name__,
        )
        raise ApiError(
            status_code=503,
            code="MODEL_INVALID",
            message="The stored Bosch model artifact or registry metadata is invalid.",
        ) from exc


@router.post("/inference/run", response_model=InferenceRunResponse)
def run_inference(
    req: InferenceRunIn,
    request: Request,
    db: Session = Depends(get_db_session),
) -> InferenceRunResponse:
    settings: Settings = request.app.state.settings
    reg, ckpt_path = _find_checkpoint(settings, db)
    if ckpt_path is None:
        raise ApiError(
            status_code=503,
            code="MODEL_UNAVAILABLE",
            message="No trained model is registered on the backend. Predictions are unavailable.",
        )

    model, payload = _load_model_or_error(ckpt_path, reg)
    model_id = reg.model_id if reg is not None else str(payload.get("model_id", "bosch-vib-cnn1d"))
    model_version = reg.version if reg is not None else str(payload.get("version", "1.0.0"))

    if req.model_id and req.model_id != model_id:
        raise ApiError(
            status_code=404,
            code="MODEL_NOT_FOUND",
            message=f"Requested model_id '{req.model_id}' is not currently loaded.",
        )

    dataset_record = db.get(DatasetModel, req.input.dataset_id)
    if dataset_record is None:
        raise ApiError(
            status_code=404,
            code="DATASET_NOT_FOUND",
            message=f"Uploaded dataset '{req.input.dataset_id}' was not found.",
        )

    arr, channels, fs = load_vibration_array_from_dataset(dataset_record)
    input_spec: dict[str, Any] = payload.get("input_spec") or {}
    window_size = int(input_spec.get("window_size") or input_spec.get("window_len") or 2048)
    expected_channels = input_spec.get("channels") or ["X", "Y", "Z"]

    if arr.ndim != 2 or arr.shape[1] != len(expected_channels):
        raise ApiError(
            status_code=422,
            code="INVALID_SIGNAL_SHAPE",
            message=f"Expected {len(expected_channels)} vibration channels, got shape {list(arr.shape)}.",
        )
    if channels != expected_channels:
        raise ApiError(
            status_code=422,
            code="INVALID_SIGNAL_CHANNELS",
            message=(
                f"Expected vibration channels in order {expected_channels}, "
                f"got {channels}."
            ),
        )

    expected_sampling_rate = float(input_spec.get("sampling_rate_hz", 2000))
    if not np.isfinite(fs) or fs <= 0 or not np.isclose(
        fs, expected_sampling_rate, rtol=1e-3, atol=0.01
    ):
        raise ApiError(
            status_code=422,
            code="INVALID_SAMPLING_RATE",
            message=(
                f"Expected a sampling rate of {expected_sampling_rate:g} Hz, "
                f"got {fs:g} Hz."
            ),
        )

    start = req.input.window_start_index
    end = start + window_size
    if start < 0 or end > arr.shape[0]:
        raise ApiError(
            status_code=400,
            code="INVALID_WINDOW_RANGE",
            message=(
                f"Window [{start}, {end}) exceeds dataset length ({arr.shape[0]} samples)."
            ),
        )

    raw_window = arr[start:end].astype(np.float32)
    if not np.all(np.isfinite(raw_window)):
        raise ApiError(
            status_code=422,
            code="NON_FINITE_SIGNAL",
            message="The selected vibration window contains NaN or infinite values.",
        )
    channel_mean = np.asarray(payload.get("channel_mean", [0.0, 0.0, 0.0]), dtype=np.float32)
    channel_std = np.asarray(payload.get("channel_std", [1.0, 1.0, 1.0]), dtype=np.float32)
    detrend_dc = bool(input_spec.get("detrend_dc", True))

    norm_window = normalize_window(
        raw_window,
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=detrend_dc,
    )
    tensor = torch.from_numpy(norm_window.T.copy()).unsqueeze(0)  # (1, C, W)

    t0 = time.perf_counter()
    model.eval()
    with torch.no_grad():
        logits = model(tensor)
        probs_arr = torch.softmax(logits, dim=-1).squeeze(0).cpu().tolist()
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    classes: list[str] = list(payload.get("classes", ["good", "bad"]))
    prob_dict = {cls: round(float(p), 6) for cls, p in zip(classes, probs_arr)}
    pred_idx = int(np.argmax(probs_arr))
    pred_label = classes[pred_idx]

    preview_count = min(128, window_size)
    preview_channels = list(expected_channels)
    preview_samples = [
        {ch: round(float(val), 6) for ch, val in zip(preview_channels, row)}
        for row in raw_window[:preview_count]
    ]

    return InferenceRunResponse(
        status="ok",
        source="model",
        model_id=model_id,
        model_version=model_version,
        inference_time_ms=elapsed_ms,
        prediction=InferencePredictionOut(
            label=pred_label,
            classes=classes,
            probabilities=prob_dict,
        ),
        signals_preview=SignalsPreviewOut(
            channels=preview_channels,
            sampling_rate_hz=float(fs),
            samples=preview_samples,
        ),
    )


@router.post("/bosch/recording/infer", response_model=BoschRecordingInferenceResponse)
def run_bosch_recording_inference(
    req: BoschRecordingInferenceIn,
    request: Request,
    db: Session = Depends(get_db_session),
) -> BoschRecordingInferenceResponse:
    """Run recording-level inference on a Bosch HDF5 file.

    Slides 2048-sample windows (stride 1024) over the recording, averages
    the bad-class probability across all windows, and applies the threshold
    to produce a single predicted label for the recording.

    ``recording_path`` must be a **relative** path within the server-side
    ``BOSCH_DATA_DIR``; absolute paths and path-traversal sequences are
    rejected with 400 / 403.  Filesystem paths are never included in the
    response.
    """
    settings: Settings = request.app.state.settings
    reg, ckpt_path = _find_checkpoint(settings, db)
    if ckpt_path is None:
        raise ApiError(
            status_code=503,
            code="MODEL_UNAVAILABLE",
            message="No trained Bosch model is available for recording inference.",
        )

    model, payload = _load_model_or_error(ckpt_path, reg)
    model_id = reg.model_id if reg is not None else str(payload.get("model_id", "bosch-vib-cnn1d"))
    model_version = reg.version if reg is not None else str(payload.get("version", "1.0.0"))

    threshold = req.threshold if req.threshold is not None else DEFAULT_THRESHOLD

    result = run_recording_inference(
        recording_path=req.recording_path,
        model=model,
        payload=payload,
        data_dir=settings.bosch_data_dir,
        threshold=threshold,
        device="cpu",
    )

    return BoschRecordingInferenceResponse(
        status="ok",
        source="model",
        model_id=model_id,
        model_version=model_version,
        inference_time_ms=result["inference_time_ms"],
        prediction=BoschRecordingPredictionOut(
            label=result["predicted_label"],
            bad_probability=result["bad_probability"],
            threshold=result["threshold"],
        ),
        recording=BoschRecordingMetadataOut(
            n_samples=result["n_samples"],
            window_count=result["window_count"],
            machine=result["machine"],
            operation=result["operation"],
            label_hint=result["label_hint"],
        ),
    )
