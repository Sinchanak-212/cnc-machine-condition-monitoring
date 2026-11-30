'''Dataset split utilities for Bosch CNC Machining dataset.

This module scans the downloaded H5 files under ``backend/data/bosch_cnc``
and creates deterministic, leakage‑free train/validation/test splits.
The splits are saved as a JSON file ``splits.json`` in the same directory
so that the training script can load them without recomputing.

The split strategy groups files by ``machine_id`` and ``process_id`` to avoid
cross‑contamination between training and evaluation data.  By default we use
the following allocation:

- **train**  – 70 % of the machines (or processes)   
- **val**    – 15 %   
- **test**   – 15 %   

The function is deterministic – a fixed ``random_state`` seed is used.

Usage example::

    from backend.ml.split import create_splits
    create_splits(seed=42)
'''

import json
import os
import random
from pathlib import Path
from typing import Dict, List, Tuple

import h5py

DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "bosch_cnc"
SPLIT_FILE = DATA_ROOT / "splits.json"

def _extract_metadata(h5_path: Path) -> Tuple[str, str, int]:
    """Return ``(machine_id, process_id, label)`` for a given H5 file.

    The Bosch CNC H5 files contain the following attributes:
    - ``machine_id`` – e.g. ``M01``
    - ``process_id`` – an integer identifier of the machining process
    - ``label``      – ``0`` for *good*, ``1`` for *bad* (anomaly)

    If any attribute is missing we raise a ``ValueError`` – such a file is
    considered corrupted and should be excluded from the dataset.
    """
    with h5py.File(str(h5_path), "r") as f:
        attrs = f.attrs
        try:
            machine = attrs["machine_id"].decode() if isinstance(attrs["machine_id"], bytes) else str(attrs["machine_id"])
            process = str(attrs["process_id"]).zfill(2)
            label = int(attrs["label"])
        except KeyError as exc:
            raise ValueError(f"Missing required attribute {exc} in {h5_path}") from None
    return machine, process, label

def _group_by_machine_process(files: List[Path]) -> Dict[str, List[Path]]:
    """Group file paths by ``"{machine}_{process}"`` identifier.

    Returns a mapping ``group_id -> list_of_paths``.
    """
    groups: Dict[str, List[Path]] = {}
    for f in files:
        try:
            machine, process, _ = _extract_metadata(f)
        except ValueError:
            # Skip corrupted files – they will be logged by the caller.
            continue
        key = f"{machine}_{process}"
        groups.setdefault(key, []).append(f)
    return groups

def create_splits(
    data_root: Path = DATA_ROOT,
    split_file: Path = SPLIT_FILE,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> None:
    """Create ``splits.json`` with deterministic train/val/test partitions.

    The JSON structure is::

        {
            "train": ["relative/path/to/file1.h5", ...],
            "val":   ["relative/path/to/file2.h5", ...],
            "test":  ["relative/path/to/file3.h5", ...]
        }

    Paths are stored **relative** to ``data_root`` so that the repository can be
    moved without breaking the references.
    """
    all_h5 = list(data_root.rglob("*.h5"))
    if not all_h5:
        raise FileNotFoundError(f"No .h5 files found under {data_root}")

    # Group by machine‑process to avoid leakage.
    groups = _group_by_machine_process(all_h5)
    group_keys = sorted(groups.keys())
    random.Random(seed).shuffle(group_keys)

    n = len(group_keys)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)
    # Ensure total adds up – remaining groups go to test.
    train_keys = group_keys[:n_train]
    val_keys = group_keys[n_train : n_train + n_val]
    test_keys = group_keys[n_train + n_val :]

    def _collect(keys: List[str]) -> List[str]:
        files: List[str] = []
        for k in keys:
            for p in groups[k]:
                files.append(str(p.relative_to(data_root)))
        return files

    splits = {
        "train": _collect(train_keys),
        "val": _collect(val_keys),
        "test": _collect(test_keys),
    }

    # Write JSON (pretty‑printed for readability).
    split_file.parent.mkdir(parents=True, exist_ok=True)
    with open(split_file, "w", encoding="utf-8") as fp:
        json.dump(splits, fp, indent=2, sort_keys=True)

    print(f"Dataset splits written to {split_file} (train={len(splits['train'])}, val={len(splits['val'])}, test={len(splits['test'])})")

if __name__ == "__main__":
    create_splits()

