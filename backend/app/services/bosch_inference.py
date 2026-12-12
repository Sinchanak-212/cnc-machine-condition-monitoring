"""Recording-level Bosch vibration inference service.

Slides 2048-sample windows (stride 1024) over a single HDF5 recording,
runs batched inference, aggregates mean bad-probability, and applies a
threshold to produce a recording-level class prediction.

All heavy ML primitives (load_checkpoint, normalize_window,
BoschWindowDataset, load_h5_vibration) are reused unchanged from ml/.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader

from app.errors import ApiError
from ml.dataset import BoschWindowDataset, RecordingMetadata, load_h5_vibration
from ml.model import VibrationCNN1D

logger = logging.getLogger(__name__)

# Validation-selected threshold (do not change without retraining evaluation)
DEFAULT_THRESHOLD: float = 0.20

_BATCH_SIZE = 64  # windows per forward pass; keeps GPU/CPU memory bounded


def _resolve_safe_path(recording_path: str, data_dir: Path) -> Path:
    """Resolve *recording_path* relative to *data_dir* and reject traversal.

    *recording_path* must be a relative POSIX-style path (no leading slash,
    no ``..`` components).  Absolute paths are rejected outright so that
    local filesystem structure is never exposed through the API.

    Returns the resolved absolute Path if it sits inside *data_dir*.
    Raises ApiError(400) on bad input, ApiError(403) on traversal.
    """
    if not recording_path or not recording_path.strip():
        raise ApiError(
            status_code=400,
            code="INVALID_RECORDING_PATH",
            message="recording_path must not be empty.",
        )

    # Reject anything that looks absolute on either OS convention
    rp = recording_path.strip()
    if rp.startswith("/") or rp.startswith("\\") or (len(rp) >= 2 and rp[1] == ":"):
        raise ApiError(
            status_code=400,
            code="ABSOLUTE_PATH_REJECTED",
            message=(
                "recording_path must be a relative path within the configured "
                "Bosch data directory; absolute paths are not accepted."
            ),
        )

    # Path.resolve() on (data_dir / rp) normalises ".." traversal
    try:
        candidate = (data_dir / rp).resolve()
    except (ValueError, OSError) as exc:
        raise ApiError(
            status_code=400,
            code="INVALID_RECORDING_PATH",
            message="recording_path contains characters that cannot form a valid path.",
        ) from exc

    resolved_root = data_dir.resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError:
        raise ApiError(
            status_code=403,
            code="PATH_TRAVERSAL_REJECTED",
            message=(
                "recording_path resolves outside the configured Bosch data "
                "directory and cannot be accessed."
            ),
        )

    return candidate


def _check_recording_accessible(path: Path) -> None:
    """Raise ApiError if the file does not exist or is not a regular file."""
    if not path.exists():
        raise ApiError(
            status_code=404,
            code="RECORDING_NOT_FOUND",
            message="The requested recording file was not found.",
        )
    if not path.is_file():
        raise ApiError(
            status_code=400,
            code="RECORDING_NOT_A_FILE",
            message="The supplied path does not point to a file.",
        )


def run_recording_inference(
    recording_path: str,
    model: VibrationCNN1D,
    payload: dict[str, Any],
    data_dir: Path,
    threshold: float = DEFAULT_THRESHOLD,
    device: str = "cpu",
) -> dict[str, Any]:
    """Run recording-level inference on a Bosch HDF5 file.

    Parameters
    ----------
    recording_path:
        Relative path of the .h5 file inside *data_dir*.
    model:
        Already-loaded VibrationCNN1D in eval mode.
    payload:
        Raw checkpoint dict returned by load_checkpoint.
    data_dir:
        Configured BOSCH_DATA_DIR; used as the trust boundary.
    threshold:
        Bad-probability threshold for the binary decision.
    device:
        Torch device string.

    Returns
    -------
    dict with keys: predicted_label, bad_probability, threshold,
    window_count, machine, operation, label_hint, n_samples,
    inference_time_ms.
    """
    # --- path safety --------------------------------------------------------
    abs_path = _resolve_safe_path(recording_path, data_dir)
    _check_recording_accessible(abs_path)

    if abs_path.suffix.lower() != ".h5":
        raise ApiError(
            status_code=400,
            code="UNSUPPORTED_FILE_TYPE",
            message="Only .h5 HDF5 recordings are supported.",
        )

    # --- load recording (validates shape) ------------------------------------
    try:
        arr = load_h5_vibration(abs_path)  # (N, 3) float32
    except (OSError, ValueError, KeyError) as exc:
        raise ApiError(
            status_code=422,
            code="INVALID_RECORDING_DATA",
            message=f"Could not read vibration data from recording: {exc}",
        ) from exc

    n_samples = arr.shape[0]

    # --- extract normalization from checkpoint --------------------------------
    input_spec: dict[str, Any] = payload.get("input_spec") or {}
    window_size: int = int(input_spec.get("window_size") or 2048)
    stride: int = int(input_spec.get("stride") or 1024)
    detrend_dc: bool = bool(input_spec.get("detrend_dc", True))
    channel_mean = np.asarray(payload["channel_mean"], dtype=np.float32)
    channel_std = np.asarray(payload["channel_std"], dtype=np.float32)

    if n_samples < window_size:
        raise ApiError(
            status_code=422,
            code="RECORDING_TOO_SHORT",
            message=(
                f"Recording has {n_samples} samples but the model requires "
                f"at least {window_size} samples per window."
            ),
        )

    # --- build a lightweight RecordingMetadata stub --------------------------
    # label_name / label_idx are unused during inference; we use "good" as a
    # neutral placeholder so BoschWindowDataset is fully satisfied.
    parts = abs_path.parts
    label_pos = next(
        (i for i, p in enumerate(parts) if p.lower() in {"good", "bad"}), None
    )
    if label_pos is not None:
        label_hint: str | None = parts[label_pos].lower()
        operation = parts[label_pos - 1] if label_pos >= 1 else None
        machine = parts[label_pos - 2] if label_pos >= 2 else None
    else:
        label_hint = None
        # Infer machine/operation from path relative to data_dir
        rel_parts = abs_path.relative_to(data_dir.resolve()).parts
        machine = rel_parts[0] if len(rel_parts) >= 2 else None
        operation = rel_parts[1] if len(rel_parts) >= 3 else None

    rec = RecordingMetadata(
        file_path=abs_path,
        machine=machine or "unknown",
        operation=operation or "unknown",
        label_name="good",   # placeholder; not used in inference
        label_idx=0,
        n_samples=n_samples,
    )

    # --- windowed dataset → batched inference --------------------------------
    dataset = BoschWindowDataset(
        [rec],
        window_size=window_size,
        stride=stride,
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=detrend_dc,
    )
    window_count = len(dataset)

    if window_count == 0:
        raise ApiError(
            status_code=422,
            code="NO_WINDOWS_EXTRACTED",
            message=(
                f"No complete windows could be extracted from the recording "
                f"(n_samples={n_samples}, window_size={window_size}, stride={stride})."
            ),
        )

    loader = DataLoader(
        dataset,
        batch_size=_BATCH_SIZE,
        shuffle=False,
        num_workers=0,   # avoid multiprocessing inside a web worker
        pin_memory=False,
    )

    bad_probs: list[float] = []

    t0 = time.perf_counter()
    model.eval()
    with torch.no_grad():
        for x_batch, _ in loader:
            x_batch = x_batch.to(device)
            probs = torch.softmax(model(x_batch), dim=1)[:, 1]  # bad-class prob
            bad_probs.extend(probs.cpu().numpy().tolist())
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    dataset.close()

    if len(bad_probs) != window_count:
        raise RuntimeError(
            f"Window count mismatch after inference: expected {window_count}, "
            f"got {len(bad_probs)}."
        )

    mean_bad = float(np.mean(bad_probs))
    predicted_label = "bad" if mean_bad >= threshold else "good"

    return {
        "predicted_label": predicted_label,
        "bad_probability": round(mean_bad, 6),
        "threshold": threshold,
        "window_count": window_count,
        "n_samples": n_samples,
        "machine": machine,
        "operation": operation,
        "label_hint": label_hint,
        "inference_time_ms": elapsed_ms,
    }
