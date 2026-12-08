"""Shared helpers for chronological UCI hydraulic evaluations."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

PROFILE_TARGET_COLUMNS = (
    "cooler_condition",
    "valve_condition",
    "internal_pump_leakage",
    "accumulator_pressure",
)
ALLOWED_PROFILE_VALUES = {
    "cooler_condition": frozenset({3, 20, 100}),
    "valve_condition": frozenset({73, 80, 90, 100}),
    "internal_pump_leakage": frozenset({0, 1, 2}),
    "accumulator_pressure": frozenset({90, 100, 115, 130}),
}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _create_chronological_split(
    n_cycles: int,
    targets: dict[str, np.ndarray],
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    if n_cycles != 2205:
        raise ValueError(f"Expected 2205 UCI cycles, got {n_cycles}.")

    first_boundary = int(round(n_cycles * 0.70))
    second_boundary = int(round(n_cycles * 0.85))
    split = {
        "train": np.arange(0, first_boundary - 2, dtype=np.int64),
        "validation": np.arange(first_boundary + 2, second_boundary - 2, dtype=np.int64),
        "test": np.arange(second_boundary + 2, n_cycles, dtype=np.int64),
        "excluded": np.concatenate(
            (
                np.arange(first_boundary - 2, first_boundary + 2, dtype=np.int64),
                np.arange(second_boundary - 2, second_boundary + 2, dtype=np.int64),
            )
        ),
    }

    partitions = [split[name] for name in ("train", "validation", "test", "excluded")]
    combined = np.concatenate(partitions)
    if (
        combined.size != n_cycles
        or np.unique(combined).size != n_cycles
        or not np.array_equal(np.sort(combined), np.arange(n_cycles, dtype=np.int64))
    ):
        raise ValueError("Chronological partitions overlap or fail to cover every cycle.")

    class_support: dict[str, dict[str, dict[str, int]]] = {}
    for partition_name, indices in split.items():
        if partition_name == "excluded":
            continue
        class_support[partition_name] = {}
        for target_name in PROFILE_TARGET_COLUMNS:
            class_support[partition_name][target_name] = {
                str(int(value)): int(
                    np.count_nonzero(targets[target_name][indices] == value)
                )
                for value in sorted(ALLOWED_PROFILE_VALUES[target_name])
            }

    metadata: dict[str, Any] = {
        "strategy": "chronological_70_15_15_with_purged_boundaries",
        "n_cycles": n_cycles,
        "boundaries": {
            "first_raw_cycle": first_boundary,
            "second_raw_cycle": second_boundary,
        },
        "purge_cycles_each_side": 2,
        "cycle_ranges_and_counts": {
            "train": {
                "start": int(split["train"][0]),
                "end": int(split["train"][-1]),
                "sample_count": int(split["train"].size),
            },
            "validation": {
                "start": int(split["validation"][0]),
                "end": int(split["validation"][-1]),
                "sample_count": int(split["validation"].size),
            },
            "test": {
                "start": int(split["test"][0]),
                "end": int(split["test"][-1]),
                "sample_count": int(split["test"].size),
            },
            "excluded": {
                "start": int(split["excluded"][0]),
                "end": int(split["excluded"][-1]),
                "sample_count": int(split["excluded"].size),
            },
        },
        "class_support": class_support,
    }
    return split, metadata


def _load_saved_inputs(
    processed_path: Path,
    profile_path: Path,
) -> tuple[np.ndarray, tuple[str, ...], dict[str, np.ndarray], str]:
    processed_path = Path(processed_path)
    profile_path = Path(profile_path)
    if not processed_path.is_file():
        raise FileNotFoundError(f"Processed UCI feature archive not found: {processed_path}")
    if not profile_path.is_file():
        raise FileNotFoundError(f"UCI source profile not found: {profile_path}")

    profile_matrix = np.loadtxt(profile_path, dtype=np.int64)
    if profile_matrix.shape != (2205, 5):
        raise ValueError(
            f"Expected profile.txt shape (2205, 5), got {profile_matrix.shape}."
        )
    profile_targets = {
        target_name: profile_matrix[:, column].copy()
        for column, target_name in enumerate(PROFILE_TARGET_COLUMNS)
    }
    for target_name, values in profile_targets.items():
        unexpected = sorted(set(values.tolist()) - ALLOWED_PROFILE_VALUES[target_name])
        if unexpected:
            raise ValueError(
                f"Unexpected values in profile target '{target_name}': {unexpected}"
            )

    with np.load(processed_path, allow_pickle=False) as archive:
        features = np.asarray(archive["features"], dtype=np.float32)
        feature_names = tuple(str(name) for name in archive["feature_names"].tolist())

    if features.shape != (2205, 136):
        raise ValueError(
            f"Expected processed features with shape (2205, 136), got {features.shape}."
        )
    if not np.all(np.isfinite(features)):
        raise ValueError("Processed UCI feature archive contains non-finite values.")
    return features, feature_names, profile_targets, _sha256_file(profile_path)
