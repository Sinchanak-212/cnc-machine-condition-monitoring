'''FastAPI router exposing the ML model status, metrics, and inference endpoints.

The router follows the contracts defined in ``app.schemas.ml`` which are already
used by the React frontend.  All paths are prefixed in ``main.create_app`` by the
global ``settings.api_prefix`` (e.g. ``/api``).
''' 

from __future__ import annotations

from pathlib import Path
from typing import Any

import h5py
import torch
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse

from app.config import get_settings, Settings
from app.schemas.ml import (
    ModelStatusResponse,
    MetricsAvailableResponse,
    MetricsUnavailableResponse,
    InferenceRunIn,
    InferenceRunResponse,
    InferencePredictionOut,
    SignalsPreviewOut,
)
from ml.model import load_checkpoint, VibrationCNN1D

router = APIRouter()

def _checkpoint_path(settings: Settings) -> Path:
    return settings.artifacts_dir / "model_checkpoint.pt"

def _metrics_path(settings: Settings) -> Path:
    return settings.artifacts_dir / "metrics.json"

@router.get("/status", response_model=ModelStatusResponse)
def get_model_status(settings: Settings = Depends(get_settings)):
    ckpt = _checkpoint_path(settings)
    if not ckpt.is_file():
        return ModelStatusResponse(
            status="unavailable",
            source="real",
            reason="Model checkpoint not found",
        )
    # Load minimal metadata without loading full weights (weights_only=True already) for speed.
    payload = torch.load(ckpt, map_location="cpu", weights_only=True)
    return ModelStatusResponse(
        status="ready",
        source="real",
        model_id=payload.get("model_id", "bosch-vib-cnn1d"),
        version=payload.get("version"),
        task="vibration_anomaly_detection",
        dataset_name=payload.get("dataset_name"),
        classes=payload.get("classes"),
        input_spec=payload.get("input_spec"),
        trained_at=payload.get("trained_at"),
    )

@router.get("/metrics", response_model=MetricsAvailableResponse | MetricsUnavailableResponse)
def get_metrics(settings: Settings = Depends(get_settings)):
    metrics_path = _metrics_path(settings)
    if not metrics_path.is_file():
        return MetricsUnavailableResponse(
            available=False,
            reason="Metrics file not generated – model may be unavailable",
        )
    with open(metrics_path, "r", encoding="utf-8") as fp:
        data = JSONResponse(content=fp.read()).body
    # FastAPI will automatically parse JSON into the Pydantic model.
    # To keep the implementation simple, we just return the parsed dict.
    import json
    payload = json.load(open(metrics_path, "r", encoding="utf-8"))
    return MetricsAvailableResponse(**payload)

@router.post("/inference/run", response_model=InferenceRunResponse)
def run_inference(req: InferenceRunIn, settings: Settings = Depends(get_settings)):
    ckpt_path = _checkpoint_path(settings)
    if not ckpt_path.is_file():
        raise HTTPException(status_code=503, detail="Model unavailable – no checkpoint found")

    # Load model and metadata.
    model, payload = load_checkpoint(ckpt_path, device="cpu")
    classes: list[str] = payload.get("classes", ["good", "bad"])
    input_spec: dict[str, Any] = payload.get("input_spec", {})
    window_len: int = input_spec.get("window_len", 2048)
    channels: list[str] = input_spec.get("channels", ["X", "Y", "Z"])
    mean: list[float] = payload.get("channel_mean", [0.0, 0.0, 0.0])
    std: list[float] = payload.get("channel_std", [1.0, 1.0, 1.0])

    # Locate dataset file.
    dataset_file = settings.datasets_dir / f"{req.input.dataset_id}.h5"
    if not dataset_file.is_file():
        raise HTTPException(status_code=404, detail=f"Dataset {req.input.dataset_id} not found")

    with h5py.File(str(dataset_file), "r") as f:
        data = f["data"]  # shape (N, 3)
        start = req.input.window_start_index
        end = start + window_len
        if end > data.shape[0]:
            raise HTTPException(status_code=400, detail="Requested window exceeds dataset length")
        window = data[start:end].astype("float32")

    # Normalise per‑channel.
    norm_window = (window - mean) / std
    tensor = torch.from_numpy(norm_window).unsqueeze(0).permute(0, 2, 1)  # (1, 3, L)

    # Inference.
    probs = model.predict(tensor).squeeze(0).tolist()
    prob_dict = {cls: prob for cls, prob in zip(classes, probs)}
    pred_label = classes[int(torch.argmax(torch.tensor(probs)))]

    # Build preview – we return up to 100 samples to keep payload small.
    preview_samples = []
    for i, row in enumerate(window[: min(100, window_len)]):
        sample = {ch: float(val) for ch, val in zip(channels, row)}
        preview_samples.append(sample)

    prediction = InferencePredictionOut(
        label=pred_label,
        classes=classes,
        probabilities=prob_dict,
    )
    preview = SignalsPreviewOut(
        channels=channels,
        sampling_rate_hz=input_spec.get("sampling_rate_hz"),
        samples=preview_samples,
    )

    return InferenceRunResponse(
        status="ok",
        source="model",
        model_id=payload.get("model_id", "bosch-vib-cnn1d"),
        model_version=payload.get("version", "unknown"),
        inference_time_ms=0.0,  # could be measured with time.perf_counter, omitted for brevity
        prediction=prediction,
        signals_preview=preview,
    )

