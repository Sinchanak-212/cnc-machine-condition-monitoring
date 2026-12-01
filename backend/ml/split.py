"""Deterministic, leakage-free split generator for Bosch CNC Machining recordings."""

from __future__ import annotations

import json
from pathlib import Path

from ml.dataset import discover_bosch_recordings, split_bosch_recordings

DATA_ROOT = Path(__file__).resolve().parents[1] / "data" / "bosch_cnc"
SPLIT_FILE = DATA_ROOT / "splits.json"


def create_splits(
    data_root: Path = DATA_ROOT,
    split_file: Path = SPLIT_FILE,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> dict[str, list[str]]:
    """Create leakage-free recording-level train/val/test splits in ``splits.json``."""
    records = discover_bosch_recordings(data_root)
    if not records:
        raise FileNotFoundError(f"No valid Bosch .h5 files found under {data_root}")

    train_recs, val_recs, test_recs = split_bosch_recordings(
        records, val_ratio=val_ratio, test_ratio=test_ratio, seed=seed
    )
    splits = {
        "train": [str(r.file_path.relative_to(data_root)) for r in train_recs],
        "val": [str(r.file_path.relative_to(data_root)) for r in val_recs],
        "test": [str(r.file_path.relative_to(data_root)) for r in test_recs],
    }

    split_file.parent.mkdir(parents=True, exist_ok=True)
    split_file.write_text(json.dumps(splits, indent=2, sort_keys=True), encoding="utf-8")
    return splits


if __name__ == "__main__":
    create_splits()
