"""Dataset loader and native-rate cycle feature extractor for the UCI
Condition Monitoring of Hydraulic Systems dataset.

Reference dataset layout (2,205 cycles):
- ``profile.txt``: 2,205 rows x 5 columns
    1. Cooler condition: {3, 20, 100}
    2. Valve condition: {73, 80, 90, 100}
    3. Internal pump leakage: {0, 1, 2}
    4. Accumulator pressure: {90, 100, 115, 130}
    5. Stability flag: {0, 1}
- 17 sensor files:
    - 100 Hz (6,000 samples/cycle): PS1..PS6, EPS1
    - 10 Hz (600 samples/cycle): FS1, FS2
    - 1 Hz (60 samples/cycle): TS1..TS4, VS1, CE, CP, SE

This module is completely independent of the Bosch CNC dataset pipeline.
Each sensor is validated and summarized at its own native sampling rate without
resampling or concatenating raw samples across different rates, and unstable
cycles (``stability_flag == 1``) are preserved verbatim.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd
from scipy import stats

DEFAULT_UCI_DATA_DIR: Final[Path] = Path(
    os.getenv(
        "UCI_HYDRAULIC_DATA_DIR",
        r"D:\hydraulic-condition-monitoring\data\raw\condition+monitoring+of+hydraulic+systems",
    )
)
EXPECTED_CYCLES: Final[int] = 2205
PROFILE_FILENAME: Final[str] = "profile.txt"

PROFILE_TARGET_COLUMNS: Final[tuple[str, ...]] = (
    "cooler_condition",
    "valve_condition",
    "internal_pump_leakage",
    "accumulator_pressure",
)
STABILITY_COLUMN: Final[str] = "stability_flag"

ALLOWED_PROFILE_VALUES: Final[dict[str, frozenset[int]]] = {
    "cooler_condition": frozenset({3, 20, 100}),
    "valve_condition": frozenset({73, 80, 90, 100}),
    "internal_pump_leakage": frozenset({0, 1, 2}),
    "accumulator_pressure": frozenset({90, 100, 115, 130}),
    "stability_flag": frozenset({0, 1}),
}

STAT_FEATURE_NAMES: Final[tuple[str, ...]] = (
    "mean",
    "std",
    "min",
    "max",
    "median",
    "rms",
    "ptp",
    "skew",
)


class UCIDatasetError(ValueError):
    """Raised when the UCI hydraulic dataset directory or files are missing or malformed."""


@dataclass(frozen=True)
class UCISensorSpec:
    """Metadata describing one raw sensor file and its native sampling rate."""

    name: str
    sampling_rate_hz: int
    samples_per_cycle: int

    @property
    def filename(self) -> str:
        return f"{self.name}.txt"


UCI_SENSOR_SPECS: Final[tuple[UCISensorSpec, ...]] = (
    # 100 Hz sensors (6,000 samples / 60 s cycle)
    UCISensorSpec("PS1", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("PS2", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("PS3", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("PS4", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("PS5", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("PS6", sampling_rate_hz=100, samples_per_cycle=6000),
    UCISensorSpec("EPS1", sampling_rate_hz=100, samples_per_cycle=6000),
    # 10 Hz sensors (600 samples / 60 s cycle)
    UCISensorSpec("FS1", sampling_rate_hz=10, samples_per_cycle=600),
    UCISensorSpec("FS2", sampling_rate_hz=10, samples_per_cycle=600),
    # 1 Hz sensors (60 samples / 60 s cycle)
    UCISensorSpec("TS1", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("TS2", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("TS3", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("TS4", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("VS1", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("CE", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("CP", sampling_rate_hz=1, samples_per_cycle=60),
    UCISensorSpec("SE", sampling_rate_hz=1, samples_per_cycle=60),
)

UCI_FEATURE_NAMES: Final[tuple[str, ...]] = tuple(
    f"{spec.name}_{stat_name}"
    for spec in UCI_SENSOR_SPECS
    for stat_name in STAT_FEATURE_NAMES
)


@dataclass(frozen=True)
class UCIProfileTargets:
    """Parsed profile targets and separate cycle stability flag."""

    targets: dict[str, np.ndarray]
    stability_flag: np.ndarray
    n_cycles: int


@dataclass(frozen=True)
class UCIHydraulicDataset:
    """Loaded UCI Hydraulic Systems cycle-level feature dataset."""

    features: np.ndarray
    feature_names: tuple[str, ...]
    targets: dict[str, np.ndarray]
    stability_flag: np.ndarray
    cycle_indices: np.ndarray
    sensor_specs: tuple[UCISensorSpec, ...]
    non_finite_counts: dict[str, int]
    data_dir: Path

    @property
    def n_cycles(self) -> int:
        return int(self.features.shape[0])

    @property
    def n_features(self) -> int:
        return int(self.features.shape[1])


def _read_numeric_matrix(
    file_path: Path,
    expected_rows: int | None,
    expected_cols: int,
    label: str,
) -> np.ndarray:
    """Read a whitespace/tab-delimited numeric matrix and validate exact dimensions."""
    if not file_path.is_file():
        raise UCIDatasetError(f"Missing required {label} file: '{file_path}'.")
    if file_path.stat().st_size == 0:
        raise UCIDatasetError(f"Required {label} file is empty: '{file_path}'.")

    try:
        df = pd.read_csv(
            file_path,
            sep=r"\s+",
            header=None,
            dtype=np.float64,
            na_filter=True,
        )
    except Exception as exc:
        raise UCIDatasetError(
            f"Malformed {label} file '{file_path}': failed to parse numeric table ({exc})."
        ) from exc

    if df.empty:
        raise UCIDatasetError(f"Malformed {label} file '{file_path}': contains 0 rows.")

    arr = df.to_numpy(dtype=np.float64)
    if arr.ndim != 2:
        raise UCIDatasetError(
            f"Malformed {label} file '{file_path}': expected 2D matrix, got shape {arr.shape}."
        )

    n_rows, n_cols = arr.shape
    if expected_rows is not None and n_rows != expected_rows:
        raise UCIDatasetError(
            f"Unexpected row count in {label} file '{file_path}': "
            f"expected {expected_rows} cycles, found {n_rows}."
        )
    if n_cols != expected_cols:
        raise UCIDatasetError(
            f"Unexpected sample/column count in {label} file '{file_path}': "
            f"expected {expected_cols}, found {n_cols}."
        )
    return arr


def load_uci_profile(
    profile_path: Path,
    expected_cycles: int | None = EXPECTED_CYCLES,
) -> UCIProfileTargets:
    """Load and validate ``profile.txt`` (4 component targets + separate stability flag)."""
    arr = _read_numeric_matrix(
        profile_path,
        expected_rows=expected_cycles,
        expected_cols=5,
        label="profile",
    )

    if not np.all(np.isfinite(arr)):
        bad_count = int(np.size(arr) - np.count_nonzero(np.isfinite(arr)))
        raise UCIDatasetError(
            f"Malformed profile file '{profile_path}': contains {bad_count} non-finite values."
        )

    rounded = np.rint(arr)
    if not np.all(np.isclose(arr, rounded, atol=1e-9, rtol=0.0)):
        raise UCIDatasetError(
            f"Malformed profile file '{profile_path}': profile labels must be integers."
        )

    int_arr = rounded.astype(np.int64)
    ordered_cols = (*PROFILE_TARGET_COLUMNS, STABILITY_COLUMN)
    for col_idx, col_name in enumerate(ordered_cols):
        allowed = ALLOWED_PROFILE_VALUES[col_name]
        unique_vals = {int(v) for v in np.unique(int_arr[:, col_idx])}
        invalid = sorted(unique_vals - allowed)
        if invalid:
            raise UCIDatasetError(
                f"Invalid values in profile column '{col_name}' of '{profile_path}': "
                f"unexpected {invalid}; allowed {sorted(allowed)}."
            )

    targets = {
        col_name: int_arr[:, idx].copy()
        for idx, col_name in enumerate(PROFILE_TARGET_COLUMNS)
    }
    stability_flag = int_arr[:, 4].copy()
    return UCIProfileTargets(
        targets=targets,
        stability_flag=stability_flag,
        n_cycles=int(int_arr.shape[0]),
    )


def _compute_row_stats(finite_vals: np.ndarray) -> tuple[float, float, float, float, float, float, float, float]:
    """Compute the 8 cycle statistics on a 1D array of finite samples."""
    if finite_vals.size == 0:
        return (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    mean = float(np.mean(finite_vals))
    std = float(np.std(finite_vals, ddof=0))
    vmin = float(np.min(finite_vals))
    vmax = float(np.max(finite_vals))
    median = float(np.median(finite_vals))
    rms = float(np.sqrt(np.mean(finite_vals * finite_vals)))
    ptp = vmax - vmin

    if finite_vals.size >= 3 and std > 1e-12:
        skew_val = float(stats.skew(finite_vals, bias=False))
        if not np.isfinite(skew_val):
            skew_val = 0.0
    else:
        skew_val = 0.0

    return (mean, std, vmin, vmax, median, rms, ptp, skew_val)


def extract_sensor_cycle_features(
    sensor_matrix: np.ndarray,
    spec: UCISensorSpec,
) -> tuple[np.ndarray, list[str], int]:
    """Extract per-cycle statistical features for one sensor at its native sampling rate.

    Parameters
    ----------
    sensor_matrix:
        2D array of shape ``(n_cycles, spec.samples_per_cycle)``.
    spec:
        Sensor specification defining the native sample count.

    Returns
    -------
    features:
        Float32 array of shape ``(n_cycles, len(STAT_FEATURE_NAMES))``.
    feature_names:
        Ordered list of feature names ``["<SENSOR>_mean", ...]``.
    non_finite_count:
        Number of NaN/Inf samples encountered in ``sensor_matrix``.
    """
    arr = np.asarray(sensor_matrix, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != spec.samples_per_cycle:
        raise UCIDatasetError(
            f"Sensor '{spec.name}' expected shape (n_cycles, {spec.samples_per_cycle}), "
            f"got {arr.shape}."
        )

    n_cycles, n_samples = arr.shape
    n_stats = len(STAT_FEATURE_NAMES)
    out = np.zeros((n_cycles, n_stats), dtype=np.float64)

    finite_mask = np.isfinite(arr)
    non_finite_count = int(arr.size - np.count_nonzero(finite_mask))
    clean_rows = np.all(finite_mask, axis=1)

    if np.any(clean_rows):
        clean = arr[clean_rows]
        mean = np.mean(clean, axis=1)
        std = np.std(clean, axis=1, ddof=0)
        vmin = np.min(clean, axis=1)
        vmax = np.max(clean, axis=1)
        median = np.median(clean, axis=1)
        rms = np.sqrt(np.mean(clean * clean, axis=1))
        ptp = vmax - vmin

        skew = np.zeros(clean.shape[0], dtype=np.float64)
        if n_samples >= 3:
            valid_skew = std > 1e-12
            if np.any(valid_skew):
                skew_vals = stats.skew(clean[valid_skew], axis=1, bias=False)
                skew_vals = np.where(np.isfinite(skew_vals), skew_vals, 0.0)
                skew[valid_skew] = skew_vals

        out[clean_rows] = np.column_stack([mean, std, vmin, vmax, median, rms, ptp, skew])

    if not np.all(clean_rows):
        for idx in np.flatnonzero(~clean_rows):
            row_finite = arr[idx][finite_mask[idx]]
            out[idx] = _compute_row_stats(row_finite)

    # Guarantee no non-finite outputs leak into downstream pipelines
    out = np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)
    feature_names = [f"{spec.name}_{stat}" for stat in STAT_FEATURE_NAMES]
    return out.astype(np.float32), feature_names, non_finite_count


def validate_uci_files_present(
    data_dir: Path = DEFAULT_UCI_DATA_DIR,
    sensor_specs: tuple[UCISensorSpec, ...] = UCI_SENSOR_SPECS,
) -> list[Path]:
    """Verify the dataset directory, ``profile.txt``, and all expected sensor files exist."""
    if not data_dir.exists() or not data_dir.is_dir():
        raise UCIDatasetError(f"UCI dataset directory does not exist: '{data_dir}'.")

    expected = [data_dir / PROFILE_FILENAME, *(data_dir / spec.filename for spec in sensor_specs)]
    missing = [str(p) for p in expected if not p.is_file()]
    if missing:
        raise UCIDatasetError(
            f"Missing {len(missing)} required UCI dataset file(s) under '{data_dir}': "
            + ", ".join(missing)
        )
    return expected


def load_uci_hydraulic_dataset(
    data_dir: Path = DEFAULT_UCI_DATA_DIR,
    expected_cycles: int | None = EXPECTED_CYCLES,
    sensor_specs: tuple[UCISensorSpec, ...] = UCI_SENSOR_SPECS,
) -> UCIHydraulicDataset:
    """Load, validate, and summarize all 17 UCI hydraulic sensors per cycle.

    Each sensor file is loaded and summarized at its native sampling rate
    (100 Hz / 6,000 samples, 10 Hz / 600 samples, or 1 Hz / 60 samples) without
    mixing raw samples across rates. Unstable cycles (``stability_flag == 1``)
    are preserved in their original cycle order.
    """
    data_dir = Path(data_dir)
    validate_uci_files_present(data_dir, sensor_specs=sensor_specs)

    profile = load_uci_profile(
        data_dir / PROFILE_FILENAME,
        expected_cycles=expected_cycles,
    )
    n_cycles = profile.n_cycles

    sensor_blocks: list[np.ndarray] = []
    feature_names: list[str] = []
    non_finite_counts: dict[str, int] = {}

    for spec in sensor_specs:
        raw_matrix = _read_numeric_matrix(
            data_dir / spec.filename,
            expected_rows=n_cycles,
            expected_cols=spec.samples_per_cycle,
            label=f"sensor '{spec.name}'",
        )
        block, names, nf_count = extract_sensor_cycle_features(raw_matrix, spec)
        sensor_blocks.append(block)
        feature_names.extend(names)
        non_finite_counts[spec.name] = nf_count

    features = np.hstack(sensor_blocks).astype(np.float32)
    if not np.all(np.isfinite(features)):
        raise UCIDatasetError("Extracted feature matrix unexpectedly contains non-finite values.")

    return UCIHydraulicDataset(
        features=features,
        feature_names=tuple(feature_names),
        targets=profile.targets,
        stability_flag=profile.stability_flag,
        cycle_indices=np.arange(n_cycles, dtype=np.int64),
        sensor_specs=tuple(sensor_specs),
        non_finite_counts=non_finite_counts,
        data_dir=data_dir,
    )

