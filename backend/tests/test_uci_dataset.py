"""Focused unit tests for ``backend/ml/uci_dataset.py`` using synthetic temporary files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from ml.uci_dataset import (
    EXPECTED_CYCLES,
    PROFILE_TARGET_COLUMNS,
    STAT_FEATURE_NAMES,
    UCI_SENSOR_SPECS,
    UCIDatasetError,
    UCISensorSpec,
    extract_sensor_cycle_features,
    load_uci_hydraulic_dataset,
)


def _write_synthetic_uci_dataset(
    base_dir: Path,
    n_cycles: int = 6,
    sensor_specs: tuple[UCISensorSpec, ...] = UCI_SENSOR_SPECS,
    include_unstable: bool = True,
    inject_non_finite: bool = False,
) -> Path:
    """Create a small, complete synthetic UCI dataset matching real profile & sensor contracts."""
    base_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    cooler_choices = np.array([3, 20, 100])
    valve_choices = np.array([73, 80, 90, 100])
    leakage_choices = np.array([0, 1, 2])
    accum_choices = np.array([90, 100, 115, 130])

    profile_rows = np.column_stack(
        [
            cooler_choices[np.arange(n_cycles) % len(cooler_choices)],
            valve_choices[np.arange(n_cycles) % len(valve_choices)],
            leakage_choices[np.arange(n_cycles) % len(leakage_choices)],
            accum_choices[np.arange(n_cycles) % len(accum_choices)],
            np.array([1 if (include_unstable and i % 2 == 1) else 0 for i in range(n_cycles)]),
        ]
    )
    np.savetxt(base_dir / "profile.txt", profile_rows, fmt="%d", delimiter="\t")

    for s_idx, spec in enumerate(sensor_specs):
        data = rng.normal(
            loc=10.0 + s_idx,
            scale=0.5 + 0.05 * s_idx,
            size=(n_cycles, spec.samples_per_cycle),
        )
        # Keep cycle 0 of first sensor constant to test zero-variance skewness handling
        if s_idx == 0:
            data[0, :] = 5.0
        if inject_non_finite and s_idx == 1:
            data[0, 0] = np.nan
            data[0, 1] = np.inf
            data[1, :] = np.nan  # Entire cycle non-finite
        np.savetxt(base_dir / spec.filename, data, fmt="%.6f", delimiter="\t")

    return base_dir


def test_load_synthetic_uci_dataset_native_rates_and_targets(tmp_path: Path) -> None:
    ds_dir = _write_synthetic_uci_dataset(tmp_path, n_cycles=6, include_unstable=True)
    dataset = load_uci_hydraulic_dataset(ds_dir, expected_cycles=6)

    assert len(UCI_SENSOR_SPECS) == 17
    assert dataset.n_cycles == 6
    assert dataset.n_features == 17 * len(STAT_FEATURE_NAMES)
    assert dataset.features.shape == (6, 17 * len(STAT_FEATURE_NAMES))
    assert dataset.features.dtype == np.float32
    assert np.all(np.isfinite(dataset.features))

    # Stable feature naming & deterministic ordering across native-rate sensors
    assert len(dataset.feature_names) == dataset.n_features
    assert dataset.feature_names[: len(STAT_FEATURE_NAMES)] == tuple(
        f"PS1_{stat}" for stat in STAT_FEATURE_NAMES
    )
    assert dataset.feature_names[-len(STAT_FEATURE_NAMES) :] == tuple(
        f"SE_{stat}" for stat in STAT_FEATURE_NAMES
    )

    # Constant cycle PS1[0] should produce mean=5.0, std=0.0, ptp=0.0, skew=0.0
    ps1_idx = {name: i for i, name in enumerate(dataset.feature_names)}
    assert dataset.features[0, ps1_idx["PS1_mean"]] == pytest.approx(5.0, abs=1e-5)
    assert dataset.features[0, ps1_idx["PS1_std"]] == pytest.approx(0.0, abs=1e-6)
    assert dataset.features[0, ps1_idx["PS1_ptp"]] == pytest.approx(0.0, abs=1e-6)
    assert dataset.features[0, ps1_idx["PS1_skew"]] == pytest.approx(0.0, abs=1e-6)

    # Component targets preserve original UCI values and unstable cycles are NOT dropped
    assert set(dataset.targets.keys()) == set(PROFILE_TARGET_COLUMNS)
    assert dataset.targets["cooler_condition"].tolist() == [3, 20, 100, 3, 20, 100]
    assert dataset.targets["valve_condition"].tolist() == [73, 80, 90, 100, 73, 80]
    assert dataset.targets["internal_pump_leakage"].tolist() == [0, 1, 2, 0, 1, 2]
    assert dataset.targets["accumulator_pressure"].tolist() == [90, 100, 115, 130, 90, 100]
    assert dataset.stability_flag.tolist() == [0, 1, 0, 1, 0, 1]
    assert dataset.cycle_indices.tolist() == [0, 1, 2, 3, 4, 5]


def test_non_finite_samples_are_handled_safely_and_tracked(tmp_path: Path) -> None:
    ds_dir = _write_synthetic_uci_dataset(
        tmp_path,
        n_cycles=4,
        inject_non_finite=True,
    )
    dataset = load_uci_hydraulic_dataset(ds_dir, expected_cycles=4)

    assert np.all(np.isfinite(dataset.features))
    assert dataset.non_finite_counts["PS2"] == 2 + 6000
    assert dataset.non_finite_counts["PS1"] == 0

    # All-NaN cycle (row 1 of PS2) falls back safely to zeros
    ps2_cols = [i for i, n in enumerate(dataset.feature_names) if n.startswith("PS2_")]
    assert np.allclose(dataset.features[1, ps2_cols], 0.0)


def test_missing_and_malformed_files_raise_clear_errors(tmp_path: Path) -> None:
    # Missing file error
    ds_missing = _write_synthetic_uci_dataset(tmp_path / "missing_case", n_cycles=4)
    (ds_missing / "FS2.txt").unlink()
    with pytest.raises(UCIDatasetError, match="Missing 1 required UCI dataset file"):
        load_uci_hydraulic_dataset(ds_missing, expected_cycles=4)

    # Wrong cycle row count against default 2,205 requirement
    ds_rows = _write_synthetic_uci_dataset(tmp_path / "row_mismatch", n_cycles=4)
    with pytest.raises(UCIDatasetError, match=f"expected {EXPECTED_CYCLES} cycles, found 4"):
        load_uci_hydraulic_dataset(ds_rows)

    # Wrong sample count per cycle in a sensor file
    ds_cols = _write_synthetic_uci_dataset(tmp_path / "col_mismatch", n_cycles=4)
    bad_fs1 = np.ones((4, 599), dtype=np.float64)
    np.savetxt(ds_cols / "FS1.txt", bad_fs1, fmt="%.3f", delimiter="\t")
    with pytest.raises(UCIDatasetError, match="expected 600, found 599"):
        load_uci_hydraulic_dataset(ds_cols, expected_cycles=4)

    # Missing directory error
    with pytest.raises(UCIDatasetError, match="directory does not exist"):
        load_uci_hydraulic_dataset(tmp_path / "does_not_exist")

    # Malformed non-numeric text token
    ds_text = _write_synthetic_uci_dataset(tmp_path / "non_numeric", n_cycles=4)
    (ds_text / "CE.txt").write_text("bad_token\t1.0\n", encoding="utf-8")
    with pytest.raises(UCIDatasetError, match="failed to parse numeric table"):
        load_uci_hydraulic_dataset(ds_text, expected_cycles=4)

    # Invalid profile label value
    ds_label = _write_synthetic_uci_dataset(tmp_path / "bad_profile", n_cycles=4)
    bad_prof = np.array([[999, 100, 0, 130, 1]] * 4)
    np.savetxt(ds_label / "profile.txt", bad_prof, fmt="%d", delimiter="\t")
    with pytest.raises(UCIDatasetError, match="Invalid values in profile column 'cooler_condition'"):
        load_uci_hydraulic_dataset(ds_label, expected_cycles=4)


def test_extract_sensor_cycle_features_rejects_wrong_rate_width() -> None:
    spec_1hz = UCISensorSpec("TS1", sampling_rate_hz=1, samples_per_cycle=60)
    wrong_width = np.zeros((3, 600), dtype=np.float64)
    with pytest.raises(UCIDatasetError, match="expected shape \\(n_cycles, 60\\)"):
        extract_sensor_cycle_features(wrong_width, spec_1hz)
