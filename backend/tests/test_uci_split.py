"""Tests for leakage-aware UCI hydraulic cycle splitting."""

from __future__ import annotations

import numpy as np
import pytest

from ml.uci_dataset import (
    DEFAULT_UCI_DATA_DIR,
    PROFILE_TARGET_COLUMNS,
    load_uci_profile,
)
from ml.uci_split import create_uci_split


def _balanced_targets(n_cycles: int = 1000) -> dict[str, np.ndarray]:
    return {
        "cooler_condition": np.resize(np.array([3, 20, 100]), n_cycles),
        "valve_condition": np.resize(np.array([73, 80, 90, 100]), n_cycles),
        "internal_pump_leakage": np.resize(np.array([0, 1, 2]), n_cycles),
        "accumulator_pressure": np.resize(np.array([90, 100, 115, 130]), n_cycles),
    }


def test_grouped_split_is_disjoint_reproducible_and_class_complete() -> None:
    targets = _balanced_targets()
    first = create_uci_split(targets, seed=17, block_size=10, purge_cycles=2)
    second = create_uci_split(targets, seed=17, block_size=10, purge_cycles=2)

    assert np.array_equal(first.train, second.train)
    assert np.array_equal(first.val, second.val)
    assert np.array_equal(first.test, second.test)
    assert not set(first.train) & set(first.val)
    assert not set(first.train) & set(first.test)
    assert not set(first.val) & set(first.test)
    assert set(first.excluded).isdisjoint(first.train)
    assert set(first.excluded).isdisjoint(first.val)
    assert set(first.excluded).isdisjoint(first.test)

    for split_indices in (first.train, first.val, first.test):
        assert np.all(np.diff(split_indices) > 0)
        for target_name in PROFILE_TARGET_COLUMNS:
            assert set(np.unique(targets[target_name][split_indices])) == set(
                np.unique(targets[target_name])
            )

    assert first.metadata["strategy"] == "stratified_contiguous_groups_with_purged_boundaries"
    assert first.metadata["n_excluded"] > 0


def test_split_rejects_missing_or_misaligned_targets() -> None:
    with pytest.raises(ValueError, match="Missing UCI target arrays"):
        create_uci_split({"cooler_condition": np.arange(1000)})

    targets = _balanced_targets()
    targets["valve_condition"] = targets["valve_condition"][:-1]
    with pytest.raises(ValueError, match="one-dimensional arrays of equal length"):
        create_uci_split(targets)


def test_split_reports_when_minimum_support_cannot_be_met() -> None:
    targets = _balanced_targets()
    targets["accumulator_pressure"][:] = 90
    with pytest.raises(ValueError, match="is missing expected classes"):
        create_uci_split(targets, min_class_support=5)


def test_real_uci_profile_produces_class_complete_partitions() -> None:
    if not DEFAULT_UCI_DATA_DIR.is_dir():
        pytest.skip("External UCI dataset is not present on this machine.")

    profile = load_uci_profile(DEFAULT_UCI_DATA_DIR / "profile.txt")
    split = create_uci_split(profile.targets, seed=42)

    assert split.metadata["n_cycles"] == 2205
    for partition in ("train", "val", "test"):
        counts = split.metadata["class_support"][partition]
        assert all(count >= 5 for target_counts in counts.values() for count in target_counts.values())
