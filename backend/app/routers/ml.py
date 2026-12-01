"""FastAPI router exposing ML model status, evaluation metrics, and inference."""

from __future__ import annotations

from datetime import timezone
import json
from pathlib import Path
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
    InferencePredictionOut,
    InferenceRunIn,
    InferenceRunResponse,
    MetricsAvailableResponse,
    MetricsUnavailableResponse,
    ModelStatusResponse,
    SignalsPreviewOut,
)
from app.services.dataset_service import load_vibration_array_from_dataset
from ml.features import normalize_window
from ml.model import load_checkpoint

router = APIRouter(tags=["ml"])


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

    payload = torch.load(ckpt_path, map_location="cpu", weights_only=True)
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

    model, payload = load_checkpoint(ckpt_path, device="cpu")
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
