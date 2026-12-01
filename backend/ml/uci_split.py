"""Leakage-aware cycle splits for the sequential UCI hydraulic dataset."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from ml.uci_dataset import ALLOWED_PROFILE_VALUES, PROFILE_TARGET_COLUMNS


@dataclass(frozen=True)
class UCIHydraulicSplit:
    """Cycle indices and audit metadata for one UCI train/validation/test split."""

    train: np.ndarray
    val: np.ndarray
    test: np.ndarray
    excluded: np.ndarray
    metadata: dict[str, object]


def _class_support(
    targets: Mapping[str, np.ndarray],
    indices: np.ndarray,
) -> dict[str, dict[str, int]]:
    return {
        target: {
            str(int(value)): int(np.count_nonzero(targets[target][indices] == value))
            for value in sorted(ALLOWED_PROFILE_VALUES[target])
        }
        for target in PROFILE_TARGET_COLUMNS
    }


def _has_minimum_support(
    support: dict[str, dict[str, int]],
    minimum: int,
) -> bool:
    return all(count >= minimum for classes in support.values() for count in classes.values())


def create_uci_split(
    targets: Mapping[str, np.ndarray],
    *,
    seed: int = 42,
    block_size: int = 50,
    purge_cycles: int = 2,
    min_class_support: int = 5,
    max_attempts: int = 30,
) -> UCIHydraulicSplit:
    """Create a grouped temporal split with all target classes in every partition.

    Cycles are first grouped into consecutive 50-cycle blocks so neighboring
    cycles are assigned together. Joint target labels are stratified across 20
    folds; 14 folds form training, 3 validation, and 3 final test data. A small
    exclusion band is applied wherever adjacent blocks go to different splits.
    """
    missing = set(PROFILE_TARGET_COLUMNS) - set(targets)
    if missing:
        raise ValueError(f"Missing UCI target arrays: {sorted(missing)}.")
    arrays = {name: np.asarray(targets[name]) for name in PROFILE_TARGET_COLUMNS}
    lengths = {array.shape[0] for array in arrays.values() if array.ndim == 1}
    if any(array.ndim != 1 for array in arrays.values()) or len(lengths) != 1:
        raise ValueError("UCI targets must be one-dimensional arrays of equal length.")
    n_cycles = next(iter(lengths))
    for target_name, array in arrays.items():
        missing_values = ALLOWED_PROFILE_VALUES[target_name] - set(
            np.asarray(array, dtype=np.int64).tolist()
        )
        if missing_values:
            raise ValueError(
                f"UCI target '{target_name}' is missing expected classes "
                f"{sorted(missing_values)}."
            )
    if n_cycles < block_size * 20:
        raise ValueError(
            f"At least {block_size * 20} cycles are required for grouped UCI splitting."
        )
    if block_size < 2 or purge_cycles < 0 or min_class_support < 1:
        raise ValueError("block_size, purge_cycles, or min_class_support is invalid.")

    # A joint label lets the group-aware splitter balance combinations of the
    # four outputs without ever splitting a contiguous cycle block.
    joint_labels = np.asarray(
        ["|".join(str(int(arrays[name][i])) for name in PROFILE_TARGET_COLUMNS)
         for i in range(n_cycles)]
    )
    groups = np.arange(n_cycles, dtype=np.int64) // block_size
    unique_groups = np.unique(groups)
    if unique_groups.size < 20:
        raise ValueError("The dataset has fewer than 20 contiguous cycle blocks.")

    for attempt in range(max_attempts):
        splitter = StratifiedGroupKFold(
            n_splits=20,
            shuffle=True,
            random_state=seed + attempt,
        )
        fold_ids = np.full(n_cycles, -1, dtype=np.int16)
        try:
            for fold_id, (_, fold_indices) in enumerate(
                splitter.split(np.zeros((n_cycles, 1)), joint_labels, groups)
            ):
                fold_ids[fold_indices] = fold_id
        except ValueError as exc:
            raise ValueError(f"Could not create grouped UCI folds: {exc}") from exc
        if np.any(fold_ids < 0):
            raise RuntimeError("Grouped UCI split left cycles unassigned.")

        # Try different fold-to-partition allocations without breaking groups.
        fold_rng = np.random.default_rng(seed + attempt)
        for _ in range(100):
            fold_order = fold_rng.permutation(20)
            validation_folds = set(fold_order[:3].tolist())
            test_folds = set(fold_order[3:6].tolist())
            partition_by_fold = np.full(20, "train", dtype="<U5")
            for fold_id in validation_folds:
                partition_by_fold[fold_id] = "val"
            for fold_id in test_folds:
                partition_by_fold[fold_id] = "test"

            cycle_partitions = partition_by_fold[fold_ids]
            excluded_mask = np.zeros(n_cycles, dtype=bool)
            # Fold IDs belong to groups; only boundaries between contiguous
            # groups need purging.
            group_boundaries = np.flatnonzero(
                np.r_[False, groups[1:] != groups[:-1]]
            )
            for boundary_start in group_boundaries:
                # The first group has no preceding split boundary.
                if boundary_start == 0:
                    continue
                if partition_by_fold[fold_ids[boundary_start - 1]] == partition_by_fold[
                    fold_ids[boundary_start]
                ]:
                    continue
                left = max(0, boundary_start - purge_cycles)
                right = min(n_cycles, boundary_start + purge_cycles)
                excluded_mask[left:right] = True

            train = np.flatnonzero((cycle_partitions == "train") & ~excluded_mask)
            val = np.flatnonzero((cycle_partitions == "val") & ~excluded_mask)
            test = np.flatnonzero((cycle_partitions == "test") & ~excluded_mask)
            excluded = np.flatnonzero(excluded_mask)
            supports = {
                "train": _class_support(arrays, train),
                "val": _class_support(arrays, val),
                "test": _class_support(arrays, test),
            }
            if all(
                _has_minimum_support(support, min_class_support)
                for support in supports.values()
            ):
                return UCIHydraulicSplit(
                    train=train,
                    val=val,
                    test=test,
                    excluded=excluded,
                    metadata={
                        "strategy": "stratified_contiguous_groups_with_purged_boundaries",
                        "seed": seed + attempt,
                        "block_size_cycles": block_size,
                        "purge_cycles_each_side": purge_cycles,
                        "folds": 20,
                        "fold_allocation": {"train": 14, "val": 3, "test": 3},
                        "n_cycles": n_cycles,
                        "n_train": int(train.size),
                        "n_val": int(val.size),
                        "n_test": int(test.size),
                        "n_excluded": int(excluded.size),
                        "class_support": supports,
                        "minimum_class_support": min_class_support,
                    },
                )

    raise ValueError(
        "Could not find a grouped temporal split with every class represented "
        f"at least {min_class_support} times in train, validation, and test "
        f"after {max_attempts} seeded attempts. A strict chronological split "
        "also omits target classes because the UCI profile changes in long blocks."
    )
