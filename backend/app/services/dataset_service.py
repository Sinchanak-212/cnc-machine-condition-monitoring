from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

import h5py
import numpy as np
import pandas as pd
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import DatasetModel
from app.errors import ApiError
from app.schemas.ml import (
    DatasetItemOut,
    DatasetUploadResponse,
    DatasetValidationResultOut,
)

MAX_DATASET_BYTES = 100 * 1024 * 1024  # 100 MB
ALLOWED_EXTENSIONS = {".h5", ".csv"}


def _validate_h5_file(file_path: Path) -> DatasetValidationResultOut:
    warnings: list[str] = []
    try:
        with h5py.File(file_path, "r") as hf:
            # Prefer Bosch convention "vibration_data", else first dataset
            ds_key: str | None = "vibration_data" if "vibration_data" in hf else None
            if ds_key is None:
                for k in hf.keys():
                    if isinstance(hf[k], h5py.Dataset):
                        ds_key = k
                        break
            if ds_key is None:
                raise ApiError(
                    status_code=422,
                    code="INVALID_H5_STRUCTURE",
                    message="HDF5 file does not contain any readable dataset array.",
                )

            arr = np.asarray(hf[ds_key])
            if arr.ndim != 2:
                raise ApiError(
                    status_code=422,
                    code="INVALID_H5_DIMENSIONS",
                    message=f"Expected a 2D vibration array, got shape {arr.shape}.",
                )
            if not np.issubdtype(arr.dtype, np.number):
                raise ApiError(
                    status_code=422,
                    code="NON_NUMERIC_DATASET",
                    message="HDF5 vibration dataset must be numeric.",
                )

            # Handle (N, 3) or (3, N)
            if arr.shape[1] == 3:
                row_count = int(arr.shape[0])
                columns = ["X", "Y", "Z"]
            elif arr.shape[0] == 3:
                row_count = int(arr.shape[1])
                columns = ["X", "Y", "Z"]
                warnings.append("Transposed (3, N) array detected; interpreted as X, Y, Z.")
            else:
                row_count = int(arr.shape[0])
                columns = [f"ch_{i}" for i in range(arr.shape[1])]
                warnings.append(
                    f"Expected 3 channels (X, Y, Z), found {arr.shape[1]} channels."
                )

            if row_count == 0:
                raise ApiError(
                    status_code=422,
                    code="EMPTY_DATASET",
                    message="HDF5 dataset contains 0 samples.",
                )

            if not np.all(np.isfinite(arr)):
                warnings.append("Dataset contains NaN or Inf values.")

            fs_attr = hf[ds_key].attrs.get("sampling_rate_hz") or hf.attrs.get(
                "sampling_rate_hz"
            )
            est_fs = float(fs_attr) if fs_attr is not None else 2000.0
            if fs_attr is None:
                warnings.append(
                    "No sampling_rate_hz attribute found in .h5 metadata; assuming 2000 Hz Bosch benchmark convention."
                )

            return DatasetValidationResultOut(
                valid=True,
                columns=columns,
                row_count=row_count,
                estimated_sampling_rate_hz=est_fs,
                warnings=warnings,
            )
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError(
            status_code=422,
            code="UNREADABLE_H5_FILE",
            message=f"Could not parse HDF5 file: {exc}",
        ) from exc


def _validate_csv_file(file_path: Path) -> DatasetValidationResultOut:
    warnings: list[str] = []
    try:
        df = pd.read_csv(file_path)
    except Exception as exc:
        raise ApiError(
            status_code=422,
            code="UNREADABLE_CSV_FILE",
            message=f"Could not parse CSV file: {exc}",
        ) from exc

    if df.empty:
        raise ApiError(
            status_code=422,
            code="EMPTY_DATASET",
            message="Uploaded CSV file contains no rows.",
        )

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if len(numeric_cols) < 3:
        raise ApiError(
            status_code=422,
            code="INSUFFICIENT_NUMERIC_COLUMNS",
            message=(
                f"Expected at least 3 numeric vibration columns (X, Y, Z); found {numeric_cols}."
            ),
        )

    arr = df[numeric_cols].to_numpy(dtype=np.float64)
    if not np.all(np.isfinite(arr)):
        warnings.append("CSV contains NaN or Inf entries in numeric columns.")

    est_fs: float | None = None
    for ts_col in ("timestamp", "ts", "time", "time_s"):
        if ts_col in df.columns and len(df) > 1:
            if pd.api.types.is_numeric_dtype(df[ts_col]):
                diffs = np.diff(df[ts_col].to_numpy(dtype=np.float64))
                pos = diffs[diffs > 0]
                if len(pos) > 0:
                    est_fs = round(float(1.0 / np.median(pos)), 2)
            else:
                parsed = pd.to_datetime(df[ts_col], errors="coerce", utc=True)
                if parsed.notna().sum() > 1:
                    diffs_s = parsed.diff().dt.total_seconds().dropna()
                    pos = diffs_s[diffs_s > 0]
                    if len(pos) > 0:
                        est_fs = round(float(1.0 / np.median(pos)), 2)
            break

    if est_fs is None:
        warnings.append("No timestamp column detected; sampling rate could not be estimated from CSV.")

    return DatasetValidationResultOut(
        valid=True,
        columns=[str(c) for c in df.columns.tolist()],
        row_count=int(len(df)),
        estimated_sampling_rate_hz=est_fs,
        warnings=warnings,
    )


def save_and_validate_dataset(
    session: Session,
    datasets_dir: Path,
    filename: str,
    raw_bytes: bytes,
    name: str,
    description: str | None = None,
) -> DatasetUploadResponse:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ApiError(
            status_code=400,
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Unsupported dataset extension '{ext}'. Allowed: .h5, .csv.",
        )

    if len(raw_bytes) == 0:
        raise ApiError(
            status_code=400,
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
        )

    if len(raw_bytes) > MAX_DATASET_BYTES:
        raise ApiError(
            status_code=413,
            code="FILE_TOO_LARGE",
            message="Uploaded file exceeds 100 MB limit.",
        )

    datasets_dir.mkdir(parents=True, exist_ok=True)
    dataset_id = f"ds-{uuid.uuid4().hex[:12]}"
    safe_name = Path(filename).name
    stored_path = datasets_dir / f"{dataset_id}_{safe_name}"
    stored_path.write_bytes(raw_bytes)

    try:
        validation = (
            _validate_h5_file(stored_path)
            if ext == ".h5"
            else _validate_csv_file(stored_path)
        )
    except Exception:
        stored_path.unlink(missing_ok=True)
        raise

    now = datetime.now(timezone.utc)
    record = DatasetModel(
        dataset_id=dataset_id,
        name=name.strip() or safe_name,
        filename=safe_name,
        stored_path=str(stored_path),
        description=description,
        file_size_bytes=len(raw_bytes),
        uploaded_at=now,
        source="uploaded",
        validation_json=validation.model_dump_json(),
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    item = dataset_model_to_out(record)
    return DatasetUploadResponse(dataset=item, validation=validation)


def dataset_model_to_out(record: DatasetModel) -> DatasetItemOut:
    validation = (
        DatasetValidationResultOut(**json.loads(record.validation_json))
        if record.validation_json
        else None
    )
    ts = (
        record.uploaded_at.replace(tzinfo=timezone.utc)
        if record.uploaded_at.tzinfo is None
        else record.uploaded_at.astimezone(timezone.utc)
    )
    return DatasetItemOut(
        dataset_id=record.dataset_id,
        name=record.name,
        filename=record.filename,
        description=record.description,
        file_size_bytes=record.file_size_bytes,
        uploaded_at=ts.isoformat(),
        source=record.source,  # type: ignore[arg-type]
        validation=validation,
    )


def list_datasets(session: Session) -> list[DatasetItemOut]:
    rows = session.execute(
        select(DatasetModel).order_by(desc(DatasetModel.uploaded_at))
    ).scalars().all()
    return [dataset_model_to_out(r) for r in rows]


def load_vibration_array_from_dataset(record: DatasetModel) -> tuple[np.ndarray, list[str], float]:
    """Load 3-channel (N, C) vibration array from stored .h5 or .csv file."""
    path = Path(record.stored_path)
    if not path.exists():
        raise ApiError(
            status_code=404,
            code="DATASET_FILE_MISSING",
            message=f"Stored file for dataset '{record.dataset_id}' was not found.",
        )

    ext = path.suffix.lower()
    if ext == ".h5":
        with h5py.File(path, "r") as hf:
            ds_key = "vibration_data" if "vibration_data" in hf else next(
                (k for k in hf.keys() if isinstance(hf[k], h5py.Dataset)), None
            )
            if ds_key is None:
                raise ApiError(
                    status_code=422,
                    code="INVALID_H5_STRUCTURE",
                    message="No readable dataset array found in .h5 file.",
                )
            arr = np.asarray(hf[ds_key], dtype=np.float32)
            if arr.ndim == 2 and arr.shape[0] == 3 and arr.shape[1] != 3:
                arr = arr.T
            fs_attr = hf[ds_key].attrs.get("sampling_rate_hz") or hf.attrs.get(
                "sampling_rate_hz"
            )
            fs = float(fs_attr) if fs_attr is not None else 2000.0
            channels = ["X", "Y", "Z"][: arr.shape[1]]
            return arr, channels, fs

    df = pd.read_csv(path)
    columns_by_axis = {str(column).casefold(): column for column in df.columns}
    if all(axis in columns_by_axis for axis in ("x", "y", "z")):
        cols = [columns_by_axis[axis] for axis in ("x", "y", "z")]
        channels = ["X", "Y", "Z"]
    else:
        cols = df.select_dtypes(include=[np.number]).columns.tolist()[:3]
        channels = [str(column) for column in cols]
    arr = df[cols].to_numpy(dtype=np.float32)
    try:
        validation = json.loads(record.validation_json or "{}")
    except json.JSONDecodeError as exc:
        raise ApiError(
            status_code=500,
            code="INVALID_DATASET_METADATA",
            message="Stored dataset validation metadata is invalid.",
        ) from exc
    if not isinstance(validation, dict):
        raise ApiError(
            status_code=500,
            code="INVALID_DATASET_METADATA",
            message="Stored dataset validation metadata is invalid.",
        )
    sampling_rate = validation.get("estimated_sampling_rate_hz")
    if sampling_rate is None:
        sampling_rate = 2000.0
    return arr, channels, float(sampling_rate)

