"""Shared multi-output classifier for UCI hydraulic cycle features."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from ml.uci_dataset import PROFILE_TARGET_COLUMNS, UCI_FEATURE_NAMES

HYDRAULIC_CLASS_VALUES: dict[str, tuple[int, ...]] = {
    "cooler_condition": (3, 20, 100),
    "valve_condition": (73, 80, 90, 100),
    "internal_pump_leakage": (0, 1, 2),
    "accumulator_pressure": (90, 100, 115, 130),
}

HYDRAULIC_CLASS_LABELS: dict[str, dict[str, str]] = {
    "cooler_condition": {
        "3": "Near total failure (3% efficiency)",
        "20": "Reduced efficiency (20%)",
        "100": "Full efficiency (100%)",
    },
    "valve_condition": {
        "73": "Near total failure (73%)",
        "80": "Severe lag (80%)",
        "90": "Small lag (90%)",
        "100": "Optimal switching (100%)",
    },
    "internal_pump_leakage": {
        "0": "No leakage",
        "1": "Weak leakage",
        "2": "Severe leakage",
    },
    "accumulator_pressure": {
        "90": "Near total failure (90 bar)",
        "100": "Severely reduced pressure (100 bar)",
        "115": "Slightly reduced pressure (115 bar)",
        "130": "Optimal pressure (130 bar)",
    },
}


class HydraulicMultiOutputNet(nn.Module):
    """Small shared MLP trunk with one categorical head per component."""

    def __init__(
        self,
        input_dim: int = 136,
        hidden_dim: int = 128,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.input_dim = input_dim
        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 64),
            nn.GELU(),
        )
        self.heads = nn.ModuleDict(
            {
                name: nn.Linear(64, len(HYDRAULIC_CLASS_VALUES[name]))
                for name in PROFILE_TARGET_COLUMNS
            }
        )

    def forward(self, features: torch.Tensor) -> dict[str, torch.Tensor]:
        shared = self.shared(features)
        return {name: head(shared) for name, head in self.heads.items()}


def encode_hydraulic_targets(
    targets: dict[str, np.ndarray],
) -> np.ndarray:
    """Map original numeric profile values to stable contiguous class indices."""
    missing = set(PROFILE_TARGET_COLUMNS) - set(targets)
    if missing:
        raise ValueError(f"Missing UCI target arrays: {sorted(missing)}.")

    n_rows = len(targets[PROFILE_TARGET_COLUMNS[0]])
    encoded = np.empty((n_rows, len(PROFILE_TARGET_COLUMNS)), dtype=np.int64)
    for column, target_name in enumerate(PROFILE_TARGET_COLUMNS):
        values = np.asarray(targets[target_name])
        if values.ndim != 1 or values.shape[0] != n_rows:
            raise ValueError("UCI target arrays must be one-dimensional and aligned.")
        mapping = {
            value: index
            for index, value in enumerate(HYDRAULIC_CLASS_VALUES[target_name])
        }
        unexpected = sorted(set(values.tolist()) - set(mapping))
        if unexpected:
            raise ValueError(
                f"Unexpected values in UCI target '{target_name}': {unexpected}."
            )
        encoded[:, column] = np.asarray([mapping[value] for value in values], dtype=np.int64)
    return encoded


def save_hydraulic_checkpoint(path: Path, model: HydraulicMultiOutputNet) -> None:
    """Save only tensor weights; preprocessing and label metadata live in JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict()}, path)


def load_hydraulic_checkpoint(
    checkpoint_path: Path,
    metadata_path: Path,
    *,
    device: str = "cpu",
) -> tuple[HydraulicMultiOutputNet, dict[str, Any]]:
    """Load a trained UCI checkpoint and its preprocessing/label metadata."""
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Hydraulic model checkpoint not found: '{checkpoint_path}'.")
    if not metadata_path.is_file():
        raise FileNotFoundError(f"Hydraulic model metadata not found: '{metadata_path}'.")

    with metadata_path.open("r", encoding="utf-8") as file:
        metadata = json.load(file)
    if not isinstance(metadata, dict):
        raise ValueError("Hydraulic model metadata must contain a JSON object.")
    input_spec = metadata.get("input_spec")
    if not isinstance(input_spec, dict):
        raise ValueError("Hydraulic model input_spec metadata is missing.")
    input_dim = input_spec.get("feature_count")
    if not isinstance(input_dim, int) or isinstance(input_dim, bool):
        raise ValueError("Hydraulic model metadata has an invalid feature_count.")
    if input_dim < 1:
        raise ValueError("Hydraulic model metadata has an invalid feature_count.")
    feature_names = input_spec.get("feature_names")
    if not isinstance(feature_names, list) or tuple(feature_names) != UCI_FEATURE_NAMES:
        raise ValueError(
            "Hydraulic model feature names or order do not match the canonical UCI schema."
        )
    if len(feature_names) != input_dim:
        raise ValueError("Hydraulic model feature names do not match feature_count.")
    preprocessing = metadata.get("preprocessing")
    if not isinstance(preprocessing, dict):
        raise ValueError("Hydraulic model preprocessing metadata is missing.")
    try:
        mean = np.asarray(preprocessing.get("mean"), dtype=np.float32)
        scale = np.asarray(preprocessing.get("scale"), dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ValueError("Hydraulic model preprocessing arrays are invalid.") from exc
    if (
        mean.shape != (input_dim,)
        or scale.shape != (input_dim,)
        or not np.all(np.isfinite(mean))
        or not np.all(np.isfinite(scale))
        or np.any(scale <= 0)
    ):
        raise ValueError("Hydraulic model preprocessing arrays do not match feature_count.")
    for key in ("model_id", "version", "task", "dataset_name", "dataset_source", "trained_at"):
        if not isinstance(metadata.get(key), str) or not metadata[key]:
            raise ValueError(f"Hydraulic model metadata is missing '{key}'.")
    if not isinstance(metadata.get("targets"), dict):
        raise ValueError("Hydraulic model target class metadata is missing.")
    for key in ("training", "data"):
        if not isinstance(metadata.get(key), dict):
            raise ValueError(f"Hydraulic model metadata is missing '{key}'.")
    for target_name in PROFILE_TARGET_COLUMNS:
        target = metadata["targets"].get(target_name)
        if not isinstance(target, dict):
            raise ValueError(f"Hydraulic model metadata is missing '{target_name}'.")
        if tuple(target.get("class_values", ())) != HYDRAULIC_CLASS_VALUES[target_name]:
            raise ValueError(f"Hydraulic class mapping for '{target_name}' is invalid.")
        if target.get("class_labels") != HYDRAULIC_CLASS_LABELS[target_name]:
            raise ValueError(f"Hydraulic class labels for '{target_name}' are invalid.")

    model = HydraulicMultiOutputNet(input_dim=input_dim)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or "state_dict" not in checkpoint:
        raise ValueError("Hydraulic model checkpoint does not contain state_dict.")
    state_dict = checkpoint["state_dict"]
    if not isinstance(state_dict, dict) or any(
        not isinstance(name, str) or not isinstance(value, torch.Tensor)
        for name, value in state_dict.items()
    ):
        raise ValueError("Hydraulic model checkpoint state_dict is invalid.")
    model.load_state_dict(state_dict, strict=True)
    model.to(device)
    model.eval()
    return model, metadata
