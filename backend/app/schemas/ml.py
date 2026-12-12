from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.common import DataSource


class DatasetValidationResultOut(BaseModel):
    valid: bool | None = None
    columns: list[str] | None = None
    row_count: int | None = None
    estimated_sampling_rate_hz: float | None = None
    warnings: list[str] | None = None


class DatasetItemOut(BaseModel):
    dataset_id: str
    name: str
    filename: str
    description: str | None = None
    file_size_bytes: int | None = None
    uploaded_at: str
    source: DataSource
    validation: DatasetValidationResultOut | None = None


class DatasetsResponse(BaseModel):
    items: list[DatasetItemOut]


class DatasetUploadResponse(BaseModel):
    dataset: DatasetItemOut
    validation: DatasetValidationResultOut


class ModelStatusResponse(BaseModel):
    status: Literal["unavailable", "ready"]
    source: DataSource
    reason: str | None = None
    model_id: str | None = None
    version: str | None = None
    task: str | None = None
    dataset_name: str | None = None
    classes: list[str] | None = None
    input_spec: dict[str, Any] | None = None
    trained_at: str | None = None


class InferenceInputIn(BaseModel):
    dataset_id: str
    window_start_index: int = 0


class InferenceRunIn(BaseModel):
    model_id: str | None = None
    input: InferenceInputIn


class InferencePredictionOut(BaseModel):
    label: str
    classes: list[str]
    probabilities: dict[str, float]


class SignalsPreviewOut(BaseModel):
    channels: list[str]
    sampling_rate_hz: float | None = None
    samples: list[dict[str, float]]


class InferenceRunResponse(BaseModel):
    status: Literal["ok"]
    source: Literal["model"]
    model_id: str
    model_version: str
    inference_time_ms: float
    prediction: InferencePredictionOut
    signals_preview: SignalsPreviewOut


class MetricsUnavailableResponse(BaseModel):
    available: Literal[False]
    reason: str


class ConfusionMatrixOut(BaseModel):
    labels: list[str]
    matrix: list[list[int]]


class PerClassMetricOut(BaseModel):
    class_name: str
    precision: float | None = None
    recall: float | None = None
    f1: float | None = None
    support: int | None = None


class TrainingEpochOut(BaseModel):
    epoch: int
    train_loss: float | None = None
    val_loss: float | None = None
    train_acc: float | None = None
    val_acc: float | None = None


class MetricsAvailableResponse(BaseModel):
    available: Literal[True]
    model_id: str
    evaluated_on: str
    metrics: dict[str, float]
    confusion_matrix: ConfusionMatrixOut
    per_class: list[PerClassMetricOut]
    history: list[TrainingEpochOut] | None = None


class HydraulicModelStatusResponse(BaseModel):
    status: Literal["unavailable", "ready"]
    source: Literal["model", "none"]
    reason: str | None = None
    model_id: str | None = None
    version: str | None = None
    task: str | None = None
    dataset_name: str | None = None
    dataset_source: str | None = None
    trained_at: str | None = None
    input_spec: dict[str, Any] | None = None
    targets: dict[str, Any] | None = None
    training: dict[str, Any] | None = None
    data: dict[str, Any] | None = None


class HydraulicMetricsResponse(BaseModel):
    available: bool
    reason: str | None = None
    model_id: str | None = None
    version: str | None = None
    evaluated_on: str | None = None
    overall: dict[str, Any] | None = None
    targets: dict[str, Any] | None = None
    training: dict[str, Any] | None = None
    history: list[dict[str, Any]] | None = None


class HydraulicInferenceIn(BaseModel):
    features: list[float] | None = None
    cycle_index: int | None = None


class HydraulicClassProbabilityOut(BaseModel):
    value: int
    label: str
    probability: float


class HydraulicComponentPredictionOut(BaseModel):
    value: int
    label: str
    confidence: float
    probabilities: list[HydraulicClassProbabilityOut]


class HydraulicInferenceResponse(BaseModel):
    status: Literal["ok"]
    source: Literal["model"]
    model_id: str
    model_version: str
    inference_time_ms: float
    cycle_index: int | None = None
    predictions: dict[str, HydraulicComponentPredictionOut]


class SimulatorStatusResponse(BaseModel):
    enabled: bool
    running: bool
    active_scenario: str
    available_scenarios: list[str]
    source: DataSource


class SimulatorScenarioIn(BaseModel):
    scenario: str


# ---------------------------------------------------------------------------
# Bosch recording-level inference
# ---------------------------------------------------------------------------


class BoschRecordingInferenceIn(BaseModel):
    """Request body for POST /bosch/recording/infer.

    recording_path must be a relative path within the configured
    BOSCH_DATA_DIR (e.g. "M01/OP00/good/rec_001.h5").
    Absolute paths and path-traversal sequences are rejected.
    """

    recording_path: str
    threshold: float = 0.20


class BoschRecordingPredictionOut(BaseModel):
    label: str
    bad_probability: float
    threshold: float


class BoschRecordingMetadataOut(BaseModel):
    n_samples: int
    window_count: int
    machine: str | None = None
    operation: str | None = None
    label_hint: str | None = None


class BoschRecordingInferenceResponse(BaseModel):
    status: Literal["ok"]
    source: Literal["model"]
    model_id: str
    model_version: str
    inference_time_ms: float
    prediction: BoschRecordingPredictionOut
    recording: BoschRecordingMetadataOut

