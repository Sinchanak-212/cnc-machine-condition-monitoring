from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import h5py
import numpy as np
from sklearn.model_selection import StratifiedShuffleSplit
import torch
from torch.utils.data import Dataset

from ml.features import normalize_window

LABEL_TO_IDX: dict[str, int] = {"good": 0, "bad": 1}
IDX_TO_LABEL: list[str] = ["good", "bad"]


@dataclass(frozen=True)
class RecordingMetadata:
    file_path: Path
    machine: str
    operation: str
    label_name: Literal["good", "bad"]
    label_idx: int
    n_samples: int


def discover_bosch_recordings(data_dir: Path) -> list[RecordingMetadata]:
    """Scan a Bosch CNC Machining dataset directory for valid (N, 3) .h5 recordings.

    Expected layout (from github.com/boschresearch/CNC_Machining):
        data/<machine>/<operation>/<good|bad>/*.h5
    """
    if not data_dir.exists():
        return []

    records: list[RecordingMetadata] = []
    for h5_path in sorted(data_dir.rglob("*.h5")):
        parts = [p.lower() for p in h5_path.parts]
        if "good" in parts:
            label_name: Literal["good", "bad"] = "good"
        elif "bad" in parts:
            label_name = "bad"
        else:
            continue

        # Infer machine and operation if present in path
        parent_parts = h5_path.parts
        label_pos = max(i for i, p in enumerate(parts) if p in {"good", "bad"})
        operation = parent_parts[label_pos - 1] if label_pos >= 1 else "unknown_op"
        machine = parent_parts[label_pos - 2] if label_pos >= 2 else "unknown_machine"

        with h5py.File(h5_path, "r") as hf:
            if "vibration_data" not in hf:
                continue
            ds = hf["vibration_data"]
            if ds.ndim != 2 or ds.shape[1] != 3 or ds.shape[0] <= 0:
                continue
            n_samples = int(ds.shape[0])

        records.append(
            RecordingMetadata(
                file_path=h5_path,
                machine=machine,
                operation=operation,
                label_name=label_name,
                label_idx=LABEL_TO_IDX[label_name],
                n_samples=n_samples,
            )
        )
    return records


def load_h5_vibration(file_path: Path) -> np.ndarray:
    """Load vibration_data as float32 ndarray of shape (N, 3)."""
    with h5py.File(file_path, "r") as hf:
        arr = np.asarray(hf["vibration_data"][:], dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError(f"Expected (N, 3) array in {file_path}, got {arr.shape}")
    return arr


def split_bosch_recordings(
    records: list[RecordingMetadata],
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[list[RecordingMetadata], list[RecordingMetadata], list[RecordingMetadata]]:
    """Leakage-free stratified split at the recording (.h5 file) level.

    Windows from the same recording file never appear in multiple splits.
    """
    if len(records) < 3:
        raise ValueError("Need at least 3 recordings to create train/val/test splits.")

    labels = np.array([r.label_idx for r in records])
    strat_keys = np.array([f"{r.machine}_{r.label_name}" for r in records])
    # Fallback to binary label stratification if any (machine, label) group has < 2 files
    _, counts = np.unique(strat_keys, return_counts=True)
    stratify_target = strat_keys if np.all(counts >= 3) else labels

    holdout_ratio = val_ratio + test_ratio
    splitter_1 = StratifiedShuffleSplit(
        n_splits=1, test_size=holdout_ratio, random_state=seed
    )
    train_idx, holdout_idx = next(splitter_1.split(records, stratify_target))

    train_recs = [records[i] for i in train_idx]
    holdout_recs = [records[i] for i in holdout_idx]

    holdout_labels = np.array([r.label_idx for r in holdout_recs])
    rel_test = test_ratio / holdout_ratio
    splitter_2 = StratifiedShuffleSplit(
        n_splits=1, test_size=rel_test, random_state=seed + 1
    )
    val_sub_idx, test_sub_idx = next(splitter_2.split(holdout_recs, holdout_labels))

    val_recs = [holdout_recs[i] for i in val_sub_idx]
    test_recs = [holdout_recs[i] for i in test_sub_idx]
    return train_recs, val_recs, test_recs


def compute_channel_stats(
    train_records: list[RecordingMetadata],
    detrend_dc: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute per-channel mean and std across training recordings only."""
    total_count = 0
    sum_c = np.zeros(3, dtype=np.float64)
    sum_sq_c = np.zeros(3, dtype=np.float64)

    for rec in train_records:
        arr = load_h5_vibration(rec.file_path).astype(np.float64)
        if not np.all(np.isfinite(arr)):
            arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
        if detrend_dc:
            arr = arr - np.mean(arr, axis=0, keepdims=True)
        total_count += arr.shape[0]
        sum_c += np.sum(arr, axis=0)
        sum_sq_c += np.sum(arr * arr, axis=0)

    if total_count == 0:
        return np.zeros(3, dtype=np.float32), np.ones(3, dtype=np.float32)

    mean = sum_c / total_count
    var = np.maximum(1e-8, (sum_sq_c / total_count) - (mean * mean))
    std = np.sqrt(var)
    return mean.astype(np.float32), std.astype(np.float32)


class BoschWindowDataset(Dataset):
    """PyTorch Dataset yielding normalized (3, window_size) vibration windows."""

    def __init__(
        self,
        records: list[RecordingMetadata],
        window_size: int = 2048,
        stride: int = 1024,
        channel_mean: np.ndarray | None = None,
        channel_std: np.ndarray | None = None,
        detrend_dc: bool = True,
    ) -> None:
        self.window_size = window_size
        self.stride = stride
        self.channel_mean = channel_mean
        self.channel_std = channel_std
        self.detrend_dc = detrend_dc

        self._arrays: list[np.ndarray] = []
        self._index: list[tuple[int, int, int]] = []  # (rec_idx, start_idx, label_idx)

        for rec in records:
            arr = load_h5_vibration(rec.file_path)
            if arr.shape[0] < window_size:
                continue
            rec_idx = len(self._arrays)
            self._arrays.append(arr)
            for start in range(0, arr.shape[0] - window_size + 1, stride):
                self._index.append((rec_idx, start, rec.label_idx))

    def __len__(self) -> int:
        return len(self._index)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        rec_idx, start, label_idx = self._index[idx]
        window = self._arrays[rec_idx][start : start + self.window_size]
        norm = normalize_window(
            window,
            channel_mean=self.channel_mean,
            channel_std=self.channel_std,
            detrend_dc=self.detrend_dc,
        )
        # Transpose (W, 3) -> (3, W) for PyTorch Conv1d
        tensor = torch.from_numpy(norm.T.copy())
        return tensor, label_idx

