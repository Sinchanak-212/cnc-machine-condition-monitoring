from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np

from ml.dataset import (
    BoschWindowDataset,
    RecordingMetadata,
    discover_bosch_recordings,
    split_bosch_recordings,
)


def _write_recording(path: Path, values: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as handle:
        handle.create_dataset("vibration_data", data=values)


def test_discovery_uses_bosch_hdf5_layout_and_path_labels(tmp_path: Path) -> None:
    data = np.arange(24, dtype=np.float32).reshape(8, 3)
    good_path = tmp_path / "M01" / "OP00" / "good" / "record.h5"
    bad_path = tmp_path / "M02" / "OP01" / "bad" / "record.h5"
    _write_recording(good_path, data)
    _write_recording(bad_path, data)

    records = discover_bosch_recordings(tmp_path)

    assert [(record.machine, record.operation, record.label_name) for record in records] == [
        ("M01", "OP00", "good"),
        ("M02", "OP01", "bad"),
    ]
    assert all(record.n_samples == 8 for record in records)


def test_window_dataset_reads_lazily_and_counts_training_windows(
    tmp_path: Path,
) -> None:
    path = tmp_path / "M01" / "OP00" / "good" / "record.h5"
    values = np.arange(30, dtype=np.float32).reshape(10, 3)
    _write_recording(path, values)
    record = RecordingMetadata(
        file_path=path,
        machine="M01",
        operation="OP00",
        label_name="good",
        label_idx=0,
        n_samples=len(values),
    )

    dataset = BoschWindowDataset(
        [record],
        window_size=4,
        stride=2,
        channel_mean=np.zeros(3, dtype=np.float32),
        channel_std=np.ones(3, dtype=np.float32),
    )
    try:
        assert len(dataset) == 4
        assert dataset.class_counts(2).tolist() == [4, 0]
        assert not dataset._open_files

        window, label = dataset[1]

        assert tuple(window.shape) == (3, 4)
        assert label == 0
        assert np.isfinite(window.numpy()).all()
    finally:
        dataset.close()


def test_recording_split_is_deterministic_and_disjoint(tmp_path: Path) -> None:
    records: list[RecordingMetadata] = []
    for machine in ("M01", "M02", "M03"):
        for label_idx, label in enumerate(("good", "bad")):
            for record_idx in range(10):
                records.append(
                    RecordingMetadata(
                        file_path=(
                            tmp_path
                            / machine
                            / "OP00"
                            / label
                            / f"{record_idx}.h5"
                        ),
                        machine=machine,
                        operation="OP00",
                        label_name=label,
                        label_idx=label_idx,
                        n_samples=4096,
                    )
                )

    first = split_bosch_recordings(records, seed=19)
    second = split_bosch_recordings(records, seed=19)

    first_paths = [{record.file_path for record in split} for split in first]
    second_paths = [{record.file_path for record in split} for split in second]
    assert first_paths == second_paths
    assert not (first_paths[0] & first_paths[1])
    assert not (first_paths[0] & first_paths[2])
    assert not (first_paths[1] & first_paths[2])
